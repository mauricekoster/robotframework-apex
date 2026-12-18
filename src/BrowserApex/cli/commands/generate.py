import typer
import re
from rich import print
from typing import Annotated
from rich import print
import sys
from pathlib import Path

from BrowserApex.cli.main import app
from BrowserApex.cli.utils import get_config_path, get_config, get_template, get_page_file, get_breadcrumb_file
from python_oracle_apex import *

current_page = None


def _get_region_ref(ref):
    pos = ref.find('@')
    if pos > 0:  # APEX < 26
        return ref[pos:]
    return ref


def _get_region(region_ref: str) -> Region:
    ref = _get_region_ref(region_ref)

    r = current_page.get_region(ref)
    if type(r) is list:
        for reg in r:
            if reg.type in ['Static Content', 'staticContent']:
                region = reg
    else:
        region = r            
    return region
            

def dump_regions_map(regions, *fields_to_dump, show_only_visible=False):
    for component_id, region in regions.items():
        if show_only_visible and not region['is_visible']:
            continue

        print(f"id: {component_id} : {region['name']}")
        for field in fields_to_dump:
            if field in region:
                print(f"\t{field}: {region[field]}")

def region_is_visible(region: Region) -> bool:
    region_type = region.type
    region_template = region.appearance.template
    parent = region.layout.parentRegion

    match region_type:
        case 'Static Content':
            match region_template:
                case 'Standard':
                    return True

                case _:
                    return False
                
        case 'Form':
            match region_template:
                case 'Standard':
                    return True

                case _:
                    return False
                
        case 'Classic Report':
            match region_template:
                case 'Standard':
                    return True

                case _:
                    return False
                
        case _:
            return False


def build_structure(verbose: bool = False):
    regions = {}

    # Gather initial information

    for region in current_page.regions:
        name = region.name
        name = name.replace("  ", " ")

        region_type = region.type
        region_template = region.appearance.template
        has_classic_report = region_type in ['Classic Report']

        # proces column if any
        if region.columns:
            columns = [((col.heading and col.heading.heading) or col.columnName, col.columnName, col.type) for col in region.columns]
        else:
            columns = []

        name_rf = name.upper()
        name_rf = name_rf.replace(" ", "_")
        name_rf = name_rf.replace("-", "_")

        regions[str(region.component_id)] = dict(
            region=region,
            slot=region.layout.slot,
            name=name,
            fullname=name,
            name_rf=name_rf,
            type=region_type,
            template=region_template,
            is_visible=region_is_visible(region),
            fields=[],
            columns=columns,
            buttons=[],
            visible_parent=None,
            locator_path=[],
            has_classic_report=has_classic_report,
        )

    if verbose:
        print("\nRegions visibility, type and template\n")
        dump_regions_map(regions, 'is_visible', 'template', 'type', show_only_visible=True)


    # Construct path to top of hiearchy via visible regions for every region

    for region in current_page.regions:
        parent_ref = _get_region_ref(region.layout.parentRegion)
        while parent_ref not in [None, '', 'No Parent']:
            parent = _get_region(parent_ref)
            if regions[parent.component_id]['is_visible']:
                parent_name = parent.name
                parent_name = parent_name.replace("  ", " ")
                p = (parent.component_id, parent_name, parent.type, parent.appearance.template)
                regions[region.component_id]['visible_parent'] = p

            parent_ref = _get_region_ref(parent.layout.parentRegion)

    if verbose:
        print("\nVisible parent\n")
        dump_regions_map(regions, 'visible_parent')

    # Add page items to region

    for pageitem in current_page.page_items:
        region_ref = pageitem.layout.region
        region = _get_region(region_ref)
        region_id = str(region.component_id)

        if region_id not in regions:
            raise "Unknown region"
        
        regions[region_id]['fields'].append(pageitem)

    # Add buttons to region

    for button in current_page.buttons:
        region_ref = button.layout.region
        region = _get_region(region_ref)
        region_id = str(region.component_id)
        
        if region_id not in regions:
            raise "Unknown region"
        
        regions[region_id]['buttons'].append(button)

    if verbose:
        print("\nFields and buttons\n")
        dump_regions_map(regions, 'fields', 'buttons')

    # Move field from not visble regions to visible parent

    for component_id, region in regions.items():
        visible = region['is_visible']
        parent = region['visible_parent']

        if visible:
            continue

        if parent:
            parent_id, parent_name, parent_type, parent_template = parent
            parent_region = regions[parent_id]

            # Move pageitems
            newlist = sorted(region['fields'], key=lambda d: d.layout.sequence)
            parent_region['fields'].extend(newlist)
            region['fields'] = []

            # Move buttons
            newlist = sorted(region['buttons'], key=lambda d: d.layout.sequence)
            parent_region['buttons'].extend(newlist)
            region['buttons'] = []

            # Move classic report
            has_classic_report = region['has_classic_report']
            if has_classic_report:
                parent_region['has_classic_report'] = has_classic_report
            columns = region['columns']
            parent_region['columns'].extend(columns)
            region['has_classic_report'] = False
            region['columns'] = []

    if verbose:
        print("\nMoved fields and buttons\n")
        dump_regions_map(regions, 'fields', 'buttons', 'columns')

    # Get names of visible regions and handle regions with same name (but different parent)
    region_names = {}

    for r in regions.values():
        if r['is_visible']:
            name = r['name']
            if name in region_names:
                region_names[name].append(r)
            else:
                region_names[name] = [r]

    for k, v in region_names.items():
        if len(v) > 1:
            # fix double names
            for r in v:
                name_rf = r['name_rf']
                visible_parent = r['visible_parent']
                if visible_parent is None:
                    
                    parent_ref = r['region'].layout.parentRegion
                    parent = _get_region(parent_ref)
                    parent_name = parent.name
                    parent_name = parent_name.replace("  ", " ")
                    if parent.appearance.template == 'Tabs Container':
                        name = name_rf + '_' + parent_name.upper()
                        name = name.replace(" ", "_")
                        name = name.replace("-", "_")
                        r['name_rf'] = name
                        r['fullname'] = r['name'] + ' ' + parent_name
                    else:
                        print(f"Region '{k}' not unique, and no visible parents?")
                else:
                    parent_id, parent_name, parent_type, parent_template = visible_parent
                    name = name_rf + '_' + parent_name.upper()
                    name = name.replace(" ", "_")
                    name = name.replace("-", "_")
                    r['name_rf'] = name
                    r['fullname'] = r['name'] + ' ' + parent_name
        else:
            r['fullname'] = r['name']

    if verbose:
        print("\nFix double names\n")
        dump_regions_map(regions, 'name_rf', 'fullname', show_only_visible=True)

    # Transform fields and determine hiddenonly and readonly

    for r in regions.values():
        # For fields we only need a label, id and type, example:
        # ...    Label=P1_NAME:TextField

        newlist = [((x.label and x.label.label) or x.name, x.name, x.type[0].upper() + x.type[1:]) for x in r['fields']]
        hiddenonly = True
        readonly = True
        for f in newlist:
            if f[2] not in ['Hidden']:
                hiddenonly = False
            if f[2] not in ['Hidden', 'DisplayOnly']:
                readonly = False
        r['fields'] = newlist
        r['hiddenonly'] = hiddenonly
        r['readonly'] = readonly

    if verbose:
        print("\nTransform fields and determine hiddenonly and readonly\n")
        dump_regions_map(regions, 'fields', 'hiddenonly', 'readonly', show_only_visible=True)

    # Determine locator path

    for r in regions.values():
        # determine locator path
        if r['template'] in ['Standard', 'standard']:

            current_r = r['region']
            location_path = []
            while True:
                region_ref = current_r.layout.parentRegion
                if region_ref in ['', None, 'No Parent']:
                    if current_r.appearance.template in ['Standard', 'standard']:
                        location_path.append(('Region', current_r.name))
                    break

                parent = _get_region(region_ref)

                if parent.appearance.template in ['Tabs Container']:
                    location_path.append(('Tab', current_r.name))
                else:
                    if current_r.appearance.template in ['Standard', 'standard']:
                        location_path.append(('Region', current_r.name))

                current_r = parent

            location_path.reverse()
            r['locator_path'] = location_path

    if verbose:
        print("\nLocator path\n")    
        dump_regions_map(regions, 'locator_path', show_only_visible=True)

    return regions


def generate_pageobjects_resource(folder: Path, resource_fn: Path):
    with open(resource_fn, 'r') as f:
        lines = f.readlines()

    result = []
    inside_block = False
    for line in lines:
        l = line.rstrip()

        if l.startswith('### PAGEGEN:BEGIN:RESOURCES'):
            inside_block = True

        elif l.startswith('### PAGEGEN:END:RESOURCES'):
            result.append('# TODO: RESOURCES')

            files = folder.glob('*.resource')
            for fn in files:
                if resource_fn.name != fn.name:
                    if re.search(r'^\d+_.*\.resource$', fn.name):
                        result.append(f"Resource    ./{fn.name}")

            inside_block = False

        elif inside_block:
            continue

        result.append(l)
    
    print(f":floppy_disk: Writing updated pageobjects resource {resource_fn}")
    with open(resource_fn, 'w') as f:
        f.write("\n".join(result))


def read_page_file(fn: Path):
    global current_page
    
    match fn.suffix:
        case '.apx':
            current_page = parse_apex_file(fn)
        case '.yaml' | '.yml':
            current_page = parse_page_file(fn)
        case _:
            raise RuntimeWarning("Unsupported file")




def read_page(cnf, page_id):
    p = get_page_file(cnf, page_id)
    read_page_file(p)


def read_breadcrumbs(cnf):
    p: Path = get_breadcrumb_file(cnf)

    match p.suffix:
        case ".apx":
            return parse_apex_file(p)
        case ".yaml":
            return parse_breadcrumb_file(p)

@app.command(name='generate')
def page_generate(
    pagefile: Annotated[str, typer.Argument(help="The filename of exported page (yaml or apx)")] = None,
    page_id: Annotated[int, typer.Option("--page", "-p", help="Page ID.")] = None,
    verbose: Annotated[bool, typer.Option("--verbose", "-v", help="Verbose output")] = False
    ):
    """
    Generate page object.

    Existing page will be modified. Please do not remove the special comment lines!
    Outside the special blocks existing code will be preserved.
    Inside the special blocks existing code will be replaced.

    """
    global current_page

    p = get_config_path()
    print(f":beer: Reading config from: {p}")
    cnf = get_config(p)
    
    if p is None:
        print(f"No configuration found. Exitting...")
        sys.exit(1)

    if page_id:
        print(f"Page: {page_id}")
        read_page(cnf, page_id=page_id)

    elif pagefile is not None:
        fn = Path(pagefile)
        read_page_file(fn)
        page_id = current_page.page
    else:
        print("No page id or page file found.")
        sys.exit(1)
    
    
    breadcrumbs: list[Breadcrumb] = read_breadcrumbs(cnf)
    
    if breadcrumbs:
        active_breadcrumb = []
        for b in breadcrumbs:
            crumb = b.get_by('pageNumber', page_id)
            if crumb:
                active_breadcrumb.append(crumb.name)
        active_breadcrumb = list(set(active_breadcrumb))
    else:
        active_breadcrumb = ['CHANGEME']

    if verbose:
        print(f"active breadcrumb: {active_breadcrumb}")

    
    template_path = p
    main_template = get_template("pageobject", template_path)
    resource_template = get_template("pageobjects-resource", template_path)

    pageobject_resource = f"{current_page.component_id}_{current_page.name.replace(' ','_').replace('-','_')}.resource"
    folder: Path = p / cnf['output']['folder']
    if not folder.exists():
        folder.mkdir(parents=True, exist_ok=True)
    fn = folder / pageobject_resource
    if not fn.exists():
        print(f":floppy_disk: Scaffolding resource {fn}")
        with open(fn, 'w') as f:
            f.write(main_template.render())

        # Update main resource to include new pageobject resource
        res_fn : Path = folder / cnf['output'].get('mainresource', 'pageobjects.resource')
        if not res_fn.exists():
            print(f":floppy_disk: Scaffolding page objects main resource {res_fn}")
            with res_fn.open('w') as f:
                f.write(resource_template.render())

        generate_pageobjects_resource(folder, res_fn)


    print(f":lab_coat: Processing page {current_page.component_id} - {current_page.name}")
    breadcrumb_region = None
    wizard = {
        'has_buttons': False,
        'region': None

    }
    wizard_id = None
    breadcrumb_id = None
    regions = build_structure(verbose)

    if verbose:
        dump_regions_map(regions, 'fields', 'columns', 'has_classic_report', show_only_visible=True)

    # determine wizard and breadcrumb region
    for component_id, region in regions.items():
        if region['type'] in ['Breadcrumb']:
            breadcrumb_region = region
            breadcrumb_id = component_id

        if current_page.appearance.pageMode == 'Modal Dialog' and region['template'] == 'Buttons Container':
            wizard['has_buttons'] = True
            wizard['region'] = region
            wizard_id = component_id
    

    if breadcrumb_region:
        del regions[breadcrumb_id]

    if wizard_id:
        del regions[wizard_id]

    keywords = {
        'page_is_shown': "Page Is Shown",
        'press_button': "Page Press Button",
        'select_row': 'Select Row',
        'check_row': "Check Row",
        'row_action': "Row Action",
        'no_data_found': 'No Data Found',
        'row_count': 'Row Count',
        'fill': "Fill",
        'check': 'Check'
    }
    keywords.update(cnf['keywords'])
    if verbose:
        print(keywords)

    print(f":floppy_disk: Reading resource {fn}")
    with open(fn, 'r') as f:
        lines = f.readlines()

    result = []
    inside_block = False
    for line in lines:
        l = line.rstrip()

        if l.startswith('### PAGEGEN:BEGIN:SETTINGS'):
            inside_block = True

        elif l.startswith('### PAGEGEN:END:SETTINGS'):
            inside_block = False

        elif l.startswith('### PAGEGEN:BEGIN:VARIABLES'):
            inside_block = True

        elif l.startswith('### PAGEGEN:END:VARIABLES'):
            variables_template = get_template('variables', template_path)
            variables_lines = variables_template.render(page=current_page, regions=regions)
            result.extend(variables_lines.split("\n"))
            inside_block = False

        elif l.startswith('### PAGEGEN:BEGIN:KEYWORDS'):
            inside_block = True
            
        elif l.startswith('### PAGEGEN:END:KEYWORDS'):
            keywords_template = get_template('keywords', template_path)
            keywords_lines = keywords_template.render(
                page=current_page, 
                regions=regions, 
                breadcrumb=breadcrumb_region, 
                keywords=keywords, 
                active_breadcrumb=active_breadcrumb,
                wizard=wizard
                )
            result.extend(keywords_lines.split("\n"))
            inside_block = False

        elif inside_block:
            continue

        result.append(l)

    print(f":floppy_disk: Writing updated resource {fn}")
    with open(fn, 'w') as f:
        f.write("\n".join(result))



if __name__ == '__main__':    # pragma: no cover

    # page_generate('examples/test.apx')
    # page_generate('examples/f300_page_9999.yaml')
    # page_generate('examples/f300_page_9999.yaml')
    # page_generate('P:/Downloads/f300_page_1100.yaml')
    page_generate(page_id=1300, verbose=True)
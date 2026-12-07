import typer
from rich import print
from rich.pretty import pprint
from rich.table import Table
import sys

from rfapex.cli.main import app
from rfapex.cli.utils import get_config_path, get_config, get_project_root_path, get_template


@app.command(name='init')
def project_init(
    ):
    """
    Create project configuration.

    Search `rfapex.toml` in the current project.
    Root of project contains `robot.toml` or `pyproject.toml`
    Create new `rfapex.toml` in the project root folder if it does not exists.
    """

    path = get_config_path()
    if path:
        print("rfapex.toml already in project")
        sys.exit(1)

    path = get_project_root_path()
    if path is None:
        print("No robot.toml or pyproject.toml found. No rfapex.toml created.")
        sys.exit(1)

    print(f":beer: Creating config in: {path}")
    t = get_template('rfapex.toml', path)

    with (path / 'rfapex.toml').open('w') as f:
        f.write(t.render())
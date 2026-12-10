from Browser import AssertionOperator
from robot.libraries.BuiltIn import BuiltIn
from Browser.utils import PageLoadStates, logger, ElementState
from robot.api.deco import keyword, not_keyword
from ..librarycomponent import LibraryComponent


class Wizard(LibraryComponent):
    """
    Handling of Wizard (Modal Dialog with steps).
    """
    def __init__(self, library):
        super().__init__(library)

        self.library.locators.update({
            'wizard_iframe': "xpath=//iframe[@title='##TITLE##']",
            #'dialog_container': "css=.ui-dialog--apex",
            'wizard_button': "xpath=//button/span[contains(text(),'##TEXT##')]",
            'wizard_close_button': "xpath=//button[contains(@class, 'ui-dialog-titlebar-close')]",
        })

    @keyword(tags=('Apex', 'Wizard'))
    def wizard_step(self, title):
        container = self.library.get_locator('wizard_iframe', {'##TITLE##': title}) 
        self.library.set_selector_prefix(None)
        self.library.wait_for_elements_state(container, ElementState.visible)
        self.library.set_selector_prefix(f"{container} >>>")

    @keyword(tags=('Apex', 'Wizard'))
    def wizard_end(self):
        self.library.set_selector_prefix(None)

    @keyword(tags=('Apex', 'Wizard'))
    def wizard_button(self, button):
        """
        Click the button within the dialog button region.
        """
        logger.info(f"Pressing button with text '{button}' in dialog")

        container = self.library.get_locator('dialog_container') 
        btn_locator = self.library.get_locator('dialog_button', {'##TEXT##': button}) 

        btn = f"{container} >> {btn_locator}"
        self.library.wait_for_elements_state(btn, ElementState.visible)

        self.library.click(btn)
        self.library.wait_for_load()

    @keyword(tags=('Apex', 'Wizard'))
    def wizard_close(self):
        """
        Click the top-right close button of the dialog.
        """
        logger.info(f"Pressing the dialog close button.")


        container = self.library.get_locator('dialog_container') 
        btn_locator = self.library.get_locator('dialog_close_button') 

        old_prefix = self.library.set_selector_prefix(None)
        btn = f"{container} >> {btn_locator}"
        # self.library.wait_for_elements_state(btn, ElementState.visible)

        self.library.click(btn)
        self.library.wait_for_load()
        self.library.set_selector_prefix(old_prefix)
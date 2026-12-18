from Browser import AssertionOperator
from robot.libraries.BuiltIn import BuiltIn
from Browser.utils import PageLoadStates, logger
from robot.api.deco import keyword, not_keyword
from ..librarycomponent import LibraryComponent


class Substitution(LibraryComponent):
    """
    Handling of substitutions.
    """
    def __init__(self, library):
        super().__init__(library)
        self.substitutions = {}

    @keyword(tags=('Apex', 'Substitutions'))
    def set_substitution(self, name, value):
        self.substitutions[name] = value

    @keyword(tags=('Apex', 'Substitutions'))
    def set_substitutions(self, **substitutions):
        self.substitutions.update(substitutions)

    @keyword(tags=('Apex', 'Substitutions'))
    def list_substitutions(self):
        for k, v in self.substitutions.items():
            print(f"Substitution {k} -> {v}")

    @keyword(tags=('Apex', 'Substitutions'))
    def get_substitution(self, name, default=''):
        if name in self.substitutions:
            self.substitutions[name]
        return default

    @keyword(tags=('Apex', 'Substitutions'))
    def substitute(self, string):
        retval = string
        for k, v in self.substitutions.items():
            retval = retval.replace(k, v)
        return retval
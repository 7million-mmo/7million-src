# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\SupportedLanguagesMixin.pyo
# Compiled at: 2009-12-01 03:22:27
from client.libs.gui.dialogs.OptionsMenu import OptionsMenu

class SupportedLanguagesMixin:

    def __init__(self):
        self.languages = [
         'eng', 'ger']
        return

    def getLanguageIndex(self, language):
        if language in self.languages:
            return self.languages.index(language)
        return 0

    def getLanguageFromIndex(self, index):
        if index < len(self.languages):
            return self.languages[index]
        return self.languages[0]

    def getActiveLanguageIndex(self):
        return self.getLanguageIndex(self.gameOptions.localSettings['activeLanguage'])

    def getDefaultConstants(self):
        ret = OptionsMenu.getDefaultConstants(self)
        ret['$languageIndex'] = self.getActiveLanguageIndex()
        return ret


# return  # was bare module-level return

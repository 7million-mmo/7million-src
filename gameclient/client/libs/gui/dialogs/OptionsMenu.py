# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\OptionsMenu.pyo
# Compiled at: 2009-12-01 03:22:27
from client.libs.gui.GuiBuilder import GuiBuilder

class OptionsMenu(GuiBuilder):

    def __init__(self, gameOptions, closeCallback):
        self.gameOptions = gameOptions
        self.closeCallback = closeCallback
        self.oldValues = {}
        for val in self.getOptionValues():
            oldValue = self.gameOptions.localSettings.get(val, None)
            if oldValue is not None:
                self.oldValues[val] = oldValue

        GuiBuilder.__init__(self)
        defaultConstants = self.getDefaultConstants()
        self.buildGuiElements(self.getLayoutFileName(), defaultConstants)
        return

    def getLayoutFileName(self):
        return ''

    def destroy(self):
        self.gameOptions = None
        self.closeCallback = None
        GuiBuilder.destroy(self)
        self.oldValues = {}
        return

    def getOptionValues(self):
        return []

    def getDefaultConstants(self):
        ret = {}
        for val in self.getOptionValues():
            defaultConst = self.gameOptions.localSettings.get(val, None)
            if defaultConst is not None:
                ret['$' + val] = defaultConst

        return ret

    def doClose(self):
        closeCallback = self.closeCallback
        self.destroy()
        if closeCallback:
            closeCallback()
        return

    def wasValueChanged(self):
        ret = False
        optionVals = self.getOptionValues()
        i = 0
        while not ret and i < len(optionVals):
            val = optionVals[i]
            ret = self.oldValues.get(val, None) != self.gameOptions.localSettings.get(val, None)
            i += 1

        return ret

    def revertChanges(self):
        for val in list(self.oldValues.keys()):
            oldValue = self.oldValues.get(val, None)
            if oldValue is not None:
                self.gameOptions.localSettings[val] = oldValue

        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\VideoOptionsMenu.pyo
# Compiled at: 2009-12-01 03:22:27
from proto.framework.TextCatalog import TextCatalog
from client.libs.gui.dialogs.OptionsMenu import OptionsMenu
from client.libs.gui.MsgBoxMixin import MsgBoxMixin

class VideoOptionsMenu(OptionsMenu, MsgBoxMixin):

    def __init__(self, gameOptions, closeCallback):
        self.displayNames = [
         'dx8', 'dx9', 'gl']
        self.resolutions = self.getResolutions()
        OptionsMenu.__init__(self, gameOptions, closeCallback)
        MsgBoxMixin.__init__(self)
        self.fillResolutionsDropDown()
        return

    def getLayoutFileName(self):
        return 'data/config/dialogs/videoOptionsMenu_Layout.ini'

    def getOptionValues(self):
        return [
         'fullscreen', 'display', 'displaySize']

    def getDefaultConstants(self):
        ret = OptionsMenu.getDefaultConstants(self)
        defaultDisplay = self.gameOptions.localSettings.get('display', None)
        if defaultDisplay is not None and defaultDisplay in self.displayNames:
            ret['$displayIndex'] = self.displayNames.index(defaultDisplay)
        return ret

    def destroy(self):
        if self.msgBoxDialog:
            self.closeMsgBox(-1)
        OptionsMenu.destroy(self)
        return

    def closeMsgBox(self, buttonId):
        MsgBoxMixin.closeMsgBox(self, buttonId)
        self.doClose()
        return

    def getResolutions(self):
        resolutions = []
        info = base.pipe.getDisplayInformation()
        for idx in range(info.getTotalDisplayModes()):
            width = info.getDisplayModeWidth(idx)
            height = info.getDisplayModeHeight(idx)
            resolution = (width * height, (width, height))
            if resolution not in resolutions and width >= 1024 and height >= 768:
                resolutions.append(resolution)

        resolutions.sort(reverse=True)
        return [resolution for resolution in resolutions]

    def fillResolutionsDropDown(self):
        displaySizeDropDown = self.getElementByName('displaySizeDropDown')
        if displaySizeDropDown:
            default = self.gameOptions.localSettings.get('displaySize')
            defaultIdx = 0
            if default in self.resolutions:
                defaultIdx = self.resolutions.index(default)
            options = [resolution for resolution in self.resolutions]
            displaySizeDropDown.setOptions(options, doCallback=False, selectIndex=defaultIdx)
        return

    def displayDropDownClickHandler(self):
        displaySizeDropDown = self.getElementByName('displaySizeDropDown')
        if displaySizeDropDown:
            displaySizeDropDown.hideOptions()
        return

    def displayDropDownOptionSelectHandler(self, newIndex, element):
        self.gameOptions.localSettings['display'] = self.displayNames[newIndex]
        return

    def fullscreenChangedHandler(self, value):
        self.gameOptions.localSettings['fullscreen'] = value == 1
        return

    def displaySizeDropDownOptionSelectHandler(self, newIndex, element):
        self.gameOptions.localSettings['displaySize'] = self.resolutions[newIndex]
        return

    def displaySizeDropDownClickHandler(self):
        displayDropDown = self.getElementByName('displayDropDown')
        if displayDropDown:
            displayDropDown.hideOptions()
        return

    def cancelClickHandler(self):
        if self.wasValueChanged():
            self.revertChanges()
        self.doClose()
        return

    def okClickHandler(self):
        if self.wasValueChanged():
            self.msgBox(TextCatalog.getClienttext('videoOptionsOptionsChangedMsgText', decodeStringEscape=True))
            self.gameOptions.localSettings.write()
        else:
            self.doClose()
        return


# return  # was bare module-level return

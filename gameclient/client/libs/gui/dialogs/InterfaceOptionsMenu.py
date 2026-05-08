# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\InterfaceOptionsMenu.pyo
# Compiled at: 2009-12-01 03:22:27
from proto.framework.TextCatalog import TextCatalog
from client.libs.gui.dialogs.OptionsMenu import OptionsMenu
from client.libs.gui.dialogs.SupportedLanguagesMixin import SupportedLanguagesMixin
from client.libs.gui.MsgBoxMixin import MsgBoxMixin
from client.libs.TutorialManager import TutorialManager
from client.libs.network.Message import MessageOut
from client.libs.network.ProtocolDatatypes import Boolean
from client.libs.network.Protocol import tellIfClientAutoTracksQuestsMsg

class InterfaceOptionsMenu(OptionsMenu, SupportedLanguagesMixin, MsgBoxMixin):

    def __init__(self, gameOptions, closeCallback):
        SupportedLanguagesMixin.__init__(self)
        OptionsMenu.__init__(self, gameOptions, closeCallback)
        MsgBoxMixin.__init__(self)
        self.dlgType = None
        return

    def getLayoutFileName(self):
        return 'data/config/dialogs/interfaceOptionsMenu_Layout.ini'

    def getOptionValues(self):
        return [
         'activeLanguage', 'enableTutorial', 'autoTrackLastAcceptedQuest', 'notifyFriendsStatus']

    def destroy(self):
        if self.msgBoxDialog:
            self.closeMsgBox(-1)
        OptionsMenu.destroy(self)
        return

    def closeMsgBox(self, buttonId):
        MsgBoxMixin.closeMsgBox(self, buttonId)
        if self.dlgType is None:
            self.doClose()
        elif self.dlgType == 'reset':
            if buttonId == 1:
                tutorialManager = TutorialManager.getSingleton()
                if tutorialManager:
                    tutorialManager.resetActivatedTutorials()
            self.dlgType = None
        return

    def languageDropDownOptionSelectHandler(self, newIndex, element):
        self.gameOptions.localSettings['activeLanguage'] = self.languages[newIndex]
        return

    def enableTutorialChangedHandler(self, value):
        self.gameOptions.localSettings['enableTutorial'] = value == 1
        return

    def autoTrackLastAcceptedQuestChangedHandler(self, value):
        isAutoTracking = value == 1
        self.gameOptions.localSettings['autoTrackLastAcceptedQuest'] = isAutoTracking
        MessageOut(tellIfClientAutoTracksQuestsMsg, Boolean(isAutoTracking))
        return

    def notifyFriendsStatusChangedHandler(self, value):
        self.gameOptions.localSettings['notifyFriendsStatus'] = value == 1
        return

    def resetTutorialClickHandler(self):
        self.dlgType = 'reset'
        self.msgBoxYesNo(TextCatalog.getClienttext('interfaceOptionsTutorialResetMsgText', decodeStringEscape=True), 'no', 'yes')
        return

    def cancelClickHandler(self):
        if self.wasValueChanged():
            self.revertChanges()
        self.doClose()
        return

    def okClickHandler(self):
        if self.wasValueChanged():
            showMessageBox = False
            if self.oldValues['activeLanguage'] != self.gameOptions.localSettings['activeLanguage']:
                showMessageBox = True
            elif self.oldValues['enableTutorial'] != self.gameOptions.localSettings['enableTutorial']:
                if self.gameOptions.localSettings['enableTutorial']:
                    messenger.send('tutorialmanager-activated')
                else:
                    messenger.send('tutorialmanager-deactivated')
            self.gameOptions.localSettings.write()
            if showMessageBox:
                self.msgBox(TextCatalog.getClienttext('videoOptionsOptionsChangedMsgText', decodeStringEscape=True))
            else:
                self.doClose()
        else:
            self.doClose()
        return


# return  # was bare module-level return

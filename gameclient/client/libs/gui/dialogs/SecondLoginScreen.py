# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\SecondLoginScreen.pyo
# Compiled at: 2009-12-01 03:22:27
import logging
from proto.framework.utilities import doMethodAfterNFrames
from client.libs.gui.dialogs.BgViewerScreen import BgViewerScreen
from client.libs.gui.dialogs.CharacterCustomizeScreen import CharacterCustomizeScreen
from client.libs.gui.dialogs.CanSelectWorld import CanSelectWorld
from client.libs.gui.dialogs.StartScreen import StartScreen
from client.libs.gui.dialogs.SwitchInputFieldsMixin import SwitchInputFieldsMixin
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.MsgBoxMixin import MsgBoxMixin
from client.libs.utilities import getCorrectedPath

class SecondLoginScreen(StartScreen, CanSelectWorld, SwitchInputFieldsMixin):

    def __init__(self, version, network, serverListRequestHandler, loginHandler, localSettings, exitCallback, successCallback, characterCustomizeCallback, characterToSelect=None):
        SwitchInputFieldsMixin.__init__(self)
        StartScreen.__init__(self, 'data/config/dialogs/secondLoginScreen.ini')
        self.localSettings = localSettings
        self.exitCallback = exitCallback
        self.successCallback = successCallback
        self.loginHandler = loginHandler
        self.characterCustomizeCallback = characterCustomizeCallback
        self.network = network
        self.characterToSelect = characterToSelect
        versionElement = self.getElementByName('version')
        if versionElement:
            versionElement.updateTextParams(version=version)
        self.characterCustomizeScreen = None
        self.__usernameFocus = 1
        self.__passwordFocus = 0
        CanSelectWorld.__init__(self, serverListRequestHandler)
        doMethodAfterNFrames(2, self.loadLastSettings, [])
        return

    def enterNameAndPassword(self, username, password):
        if username is not None and password is not None:
            self.__setInput('username', username)
            self.__setInput('password', password)
            base.graphicsEngine.renderFrame()
            self.enterClickHandler()
        return

    def destroy(self):
        CanSelectWorld.destroy(self)
        if self.characterCustomizeScreen:
            self.characterCustomizeScreen.destroy()
        StartScreen.destroy(self)
        return

    def doExit(self):
        self.destroy()
        self.exitCallback()
        return

    def enterClickHandler(self):
        username = self.__getInput('username')
        password = self.__getInput('password')
        (success, result, msgBoxTxt, msgBoxButtons, msgBoxParams) = self.loginHandler.receiveAvatarsList(username.lower(), password)
        if success:
            self.localSettings['lastServer'] = self.serverListRequestHandler.getSelectedServer().getName()
            self.localSettings['lastEmail'] = username
            self.localSettings.write()
            self.successCallback(result.getData()[0], self.characterToSelect)
        else:
            self.switchOffInputFocus()
            if msgBoxButtons:
                self.msgBoxEx(msgBoxTxt, msgBoxButtons, msgBoxParams, shadeScreen=True)
            else:
                self.msgBox(msgBoxTxt, shadeScreen=True)
        return

    def closeMsgBox(self, buttonId=0):
        self.restoreInputFocus()
        MsgBoxMixin.closeMsgBox(self, buttonId)
        return

    def __getInput(self, name):
        element = self.getElementByName(name)
        if element:
            return element.get()
        else:
            logging.error('Could not get element %s', name)
            return ''
        return

    def __setInput(self, name, value):
        element = self.getElementByName(name)
        if element:
            element.set(value)
        else:
            logging.error('Could not get element %s', name)
        return

    def cancelClickHandler(self):
        self.doExit()
        return

    def switchOffInputFocus(self):
        username = self.getElementByName('username')
        self.__usernameFocus = username['focus']
        username['focus'] = 0
        password = self.getElementByName('password')
        self.__passwordFocus = password['focus']
        password['focus'] = 0
        return

    def restoreInputFocus(self):
        self.getElementByName('username')['focus'] = self.__usernameFocus
        self.getElementByName('password')['focus'] = self.__passwordFocus
        return

    def usernameTextEnteredHandler(self, input):
        username = self.getElementByName('username')
        if username:
            if username.get():
                password = self.getElementByName('password')
                password['focus'] = 1
            else:
                username['focus'] = 1
        return

    def passwordTextEnteredHandler(self, input):
        password = self.getElementByName('password')
        if password.get():
            self.enterClickHandler()
        else:
            password['focus'] = 1
        return

    def createCharacterClickHandler(self):
        self.hide()
        self.characterCustomizeCallback()
        return

    def loadLastSettings(self):
        lastServer = self.localSettings.get('lastServer', None)
        lastEmail = self.localSettings.get('lastEmail', None)
        if lastServer is not None:
            self.selectWorld(lastServer)
        if lastEmail is not None:
            self.__setInput('username', lastEmail)
            self.usernameTextEnteredHandler(None)
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\FirstLoginScreen.pyo
# Compiled at: 2009-12-01 03:22:27
from client.libs.gui.dialogs.SecondLoginScreen import StartScreen

class FirstLoginScreen(StartScreen):

    def __init__(self, version, network, loginFunction, exitCallback, startGameCallback, versionCheckFunction):
        StartScreen.__init__(self, 'data/config/dialogs/firstLoginScreen.ini')
        self.version = version
        self.exitCallback = exitCallback
        self.loginFunction = loginFunction
        self.network = network
        self.versionCheckFunction = versionCheckFunction
        self.startGameCallback = startGameCallback
        versionElement = self.getElementByName('version')
        if versionElement:
            versionElement.updateTextParams(version=version)
        return

    def doExit(self):
        self.destroy()
        self.exitCallback()
        return

    def startGameClickHandler(self):
        (success, msgBoxTxt, msgBoxButtons, msgBoxParams) = self.versionCheckFunction()
        if success:
            self.startGameCallback(showAssignedDialog=True)
        elif msgBoxButtons:
            self.msgBoxEx(msgBoxTxt, msgBoxButtons, msgBoxParams, shadeScreen=True)
        else:
            self.msgBox(msgBoxTxt, shadeScreen=True)
        return

    def loginClickHandler(self):
        self.loginFunction()
        return

    def exitClickHandler(self):
        self.doExit()
        return


# return  # was bare module-level return

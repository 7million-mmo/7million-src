# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\UseAccountDialog.pyo
# Compiled at: 2009-12-01 03:22:27
import logging
from proto.framework.TextCatalog import TextCatalog
from client.libs.network.Protocol import useExistingAccountMsg
from client.libs.network.Message import MessageOut
from client.libs.network.NetworkConnection import NC_GAMESERVER
from client.libs.network.ProtocolDatatypes import String
from client.libs.gui.dialogs.AccountDialogBase import AccountDialogBase

class UseAccountDialog(AccountDialogBase):

    def __init__(self, configPath, answerDispatcher, cancelCallBack, successCallback, localSettings):
        AccountDialogBase.__init__(self, configPath, answerDispatcher, cancelCallBack, successCallback, useExistingAccountMsg, localSettings)
        return

    def sendMessage(self):
        email = self._getInput('emailInput')
        password = self._getInput('pwdInput')
        if len(email) <= 5:
            self.inputError('changePwdErrorEmail')
        elif len(password) < 6 or len(password) > 10:
            self.inputError('changePwdErrorEmpty')
        else:
            MessageOut(useExistingAccountMsg, String(email), String(password))
            AccountDialogBase.sendMessage(self)
        return

    def emailInputTextEnteredHandler(self, input):
        self.getElementByName('pwdInput')['focus'] = True
        return

    def pwdInputTextEnteredHandler(self, input):
        self.buttonOkClickHandler()
        return


# return  # was bare module-level return

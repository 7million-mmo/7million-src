# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\CreateAccountDialog.pyo
# Compiled at: 2009-12-01 03:22:27
import logging
from proto.framework.TextCatalog import TextCatalog
from client.libs.network.Protocol import createAccountMsg
from client.libs.network.Message import MessageOut
from client.libs.network.NetworkConnection import NC_GAMESERVER
from client.libs.network.ProtocolDatatypes import String
from client.libs.gui.dialogs.AccountDialogBase import AccountDialogBase

class CreateAccountDialog(AccountDialogBase):
    PwdCheck_OK = 0
    PwdCheck_Error_NotSame = 1
    PwdCheck_Error_Empty = 2

    def __init__(self, configPath, answerDispatcher, cancelCallBack, successCallback, localSettings):
        self.languageCodes = {}
        AccountDialogBase.__init__(self, configPath, answerDispatcher, cancelCallBack, successCallback, createAccountMsg, localSettings)
        return

    def sendMessage(self):
        email = self._getInput('emailInput')
        password = self._getInput('pwdInput')
        password2 = self._getInput('pwdInput2')
        if len(email) <= 5:
            self.inputError('changePwdErrorEmail')
        else:
            pwdState = self.__checkPwd(password, password2)
            if pwdState == CreateAccountDialog.PwdCheck_Error_Empty:
                self.inputError('changePwdErrorEmpty')
            elif pwdState == CreateAccountDialog.PwdCheck_Error_NotSame:
                self.inputError('changePwdErrorSame')
            else:
                MessageOut(createAccountMsg, String(email), String(self.languageCodes.get(self.localSettings['activeLanguage'], 'en')), String(password))
                AccountDialogBase.sendMessage(self)
        return

    def __checkPwd(self, newPwd1, newPwd2):
        if newPwd1 != newPwd2:
            return CreateAccountDialog.PwdCheck_Error_NotSame
        if len(newPwd1) < 6 or len(newPwd1) > 10:
            return CreateAccountDialog.PwdCheck_Error_Empty
        return CreateAccountDialog.PwdCheck_OK

    def newPwd2FocusInHandler(self):
        self.getElementByName('pwdInput2').enterText('')
        return

    def emailInputTextEnteredHandler(self, input):
        self.getElementByName('pwdInput')['focus'] = True
        return

    def pwdInputTextEnteredHandler(self, input):
        self.getElementByName('pwdInput2')['focus'] = True
        return

    def pwdInput2TextEnteredHandler(self, input):
        self.buttonOkClickHandler()
        return

    def loadLanguageCodesData(self, data):
        self.languageCodes = data
        return


# return  # was bare module-level return

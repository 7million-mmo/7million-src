# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\AccountDialogBase.pyo
# Compiled at: 2009-12-01 03:22:27
import logging
from proto.framework.TextCatalog import TextCatalog
from client.libs.network.Protocol import acknowledgedMsg, rejectedMsg
from client.libs.network.Handler import Handler
from client.libs.gui.gamegui.DialogFactory import DialogFactory
from client.libs.gui.dialogs.StartScreen import StartScreen
from client.libs.gui.dialogs.SwitchInputFieldsMixin import SwitchInputFieldsMixin

class AccountDialogBase(StartScreen, SwitchInputFieldsMixin):

    def __init__(self, configPath, answerDispatcher, cancelCallBack, successCallback, accountMsg, localSettings):
        self.waitingMsgTextID = ''
        self.localSettings = localSettings
        self.answerDispatcher = answerDispatcher
        self.cancelCallBack = cancelCallBack
        self.successCallback = successCallback
        SwitchInputFieldsMixin.__init__(self)
        StartScreen.__init__(self, configPath)
        self.answerDispatcher.registerAnswerHandler(accountMsg, Handler(self.answerHandler))
        self.df = DialogFactory.getSingleton()
        window = self.getElementByName('window')
        if window:
            window.setBin('gui-popup', 0)
        self.__opened = False
        self.hide()
        return

    def destroy(self):
        self.close()
        StartScreen.destroy(self)
        self.answerDispatcher.reset()
        self.answerDispatcher = None
        self.df = None
        self.cancelCallBack = None
        self.successCallback = None
        return

    def open(self):
        if not self.__opened:
            self.__opened = True
            self.show()
            for inputElementName in self.switchableInputElements:
                inputElement = self.getElementByName(inputElementName)
                if inputElement:
                    inputElement.enterText('')

            if self.df:
                self.df.shadeWindow()
            emailInput = self.getElementByName('emailInput')
            if emailInput:
                emailInput['focus'] = 1
        return

    def close(self):
        if self.__opened:
            self.df.unShadeWindow()
            self.__opened = False
            self.hide()
            for inputElement in ['emailInput', 'pwdInput', 'pwdInput2']:
                elem = self.getElementByName(inputElement)
                if elem and elem['focus'] == True:
                    elem['focus'] = False
                    if elem['focusOutCommand']:
                        elem['focusOutCommand']()

        return

    def isOpen(self):
        return self.__opened

    def sendMessage(self):
        self.inputError(self.waitingMsgTextID)
        return

    def success(self, email):
        self.localSettings['lastEmail'] = email
        self.localSettings.write()
        self.successCallback()
        return

    def answerHandler(self, question, answer):
        answerID = answer.getID()
        if answerID == acknowledgedMsg:
            self.closeMsgBox(0, False)
            self.success(question.getData()[0].value)
        elif answerID == rejectedMsg:
            self.show()
            errorMsg = TextCatalog.getClienttext('accountErrorMsg', decodeStringEscape=True, reason=TextCatalog.getScript(answer.getData()[1]))
            self.msgBox(errorMsg, shadeScreen=True)
            self.hide()
        return

    def _getInput(self, name):
        element = self.getElementByName(name)
        if element:
            return element.get()
        else:
            logging.error('Could not get element %s', name)
            return ''
        return

    def closeMsgBox(self, buttonId, setEmailInputFocus=True):
        StartScreen.closeMsgBox(self, buttonId)
        self.show()
        if self.df:
            self.df.shadeWindow()
        if setEmailInputFocus:
            emailInput = self.getElementByName('emailInput')
            if emailInput:
                emailInput['focus'] = 1
        return

    def inputError(self, textID):
        self.msgBox(TextCatalog.getClienttext(textID, decodeStringEscape=True), shadeScreen=True)
        self.hide()
        return

    def msgBoxClickHandler(self, buttonID):
        self.closeMsgBox(buttonID)
        self.cancelCallBack()
        self.show()
        return

    def buttonCancelClickHandler(self):
        self.cancelCallBack()
        return

    def buttonOkClickHandler(self):
        self.sendMessage()
        return

    def newPwdFocusInHandler(self):
        self.getElementByName('pwdInput').enterText('')
        return

    def setWaitingMsgTextID(self, data):
        self.waitingMsgTextID = data
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\SaveCharacterDialogFlow.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from proto.framework.TextCatalog import TextCatalog
from client.libs.gui.MsgBoxMixin import MsgBoxMixin
from client.libs.gui.dialogs.CreateAccountDialog import CreateAccountDialog
from client.libs.gui.dialogs.UseAccountDialog import UseAccountDialog

class SaveCharacterDialogFlow(MsgBoxMixin):

    def __init__(self, answerDispatcher, gameOptions, quitGameCallback, continueGameCallback, savedCharCallback):
        MsgBoxMixin.__init__(self)
        self.answerDispatcher = answerDispatcher
        self.gameOptions = gameOptions
        self.quitGameCallback = quitGameCallback
        self.continueGameCallback = continueGameCallback
        self.savedCharCallback = savedCharCallback
        self.quitAfterSuccess = False
        self.madeNewAccount = False
        self.useAccountDialog = UseAccountDialog('data/config/dialogs/useAccountDialog.ini', self.answerDispatcher, self._continueGame, self.charHasBeenSavedExistingAccount, self.gameOptions.localSettings)
        self.createAccountDialog = CreateAccountDialog('data/config/dialogs/createAccountDialog.ini', self.answerDispatcher, self._continueGame, self.charHasBeenSavedNewAccount, self.gameOptions.localSettings)
        return

    def destroy(self):
        self.useAccountDialog.destroy()
        self.useAccountDialog = None
        self.createAccountDialog.destroy()
        self.createAccountDialog = None
        MsgBoxMixin.destroy(self)
        self.answerDispatcher = None
        self.continueGameCallback = None
        self.savedCharCallback = None
        self.quitGameCallback = None
        return

    def closeAccountDialogs(self):
        self.useAccountDialog.close()
        self.createAccountDialog.close()
        return

    def quitGame(self):
        self.quitAfterSuccess = True
        self.msgBoxEx(TextCatalog.getClienttext('saveCharacterSaveCharacterTitle'), [
         'saveCharacterQuitAnyways', 'saveCharacterSaveCharacter'], [
         self.quitAnywaysClickHandler, self.quitSaveClickHandler], shadeScreen=True, descriptionText=TextCatalog.getClienttext('saveCharacterSaveCharacterDesc', decodeStringEscape=True))
        return

    def saveCharacter(self, quitAfterSuccess=False):
        self.quitAfterSuccess = quitAfterSuccess
        self.msgBoxEx(TextCatalog.getClienttext('saveCharacterCreateAccountTitle'), [
         'saveCharacterUseExistingAccount', 'saveCharacterCreateAccount'], [
         self.saveExistingClickHandler, self.saveCreateClickHandler], shadeScreen=True, descriptionText=TextCatalog.getClienttext('saveCharacterCreateAccountDesc', decodeStringEscape=True))
        return

    def reallyQuitGame(self):
        self.msgBoxEx(TextCatalog.getClienttext('saveCharacterQuitTitle'), [
         'yes', 'no'], [
         self.reallyQuitYesClickHandler, self.reallyQuitNoClickHandler], shadeScreen=True)
        return

    def charHasBeenSavedNewAccount(self):
        self.madeNewAccount = True
        self.charHasBeenSavedExistingAccount()
        return

    def charHasBeenSavedExistingAccount(self):
        self.closeAccountDialogs()
        if self.quitAfterSuccess:
            buttonTextID = 'mainMenuExitGame'
        else:
            buttonTextID = 'saveCharacterContinuePlaying'
        if self.madeNewAccount:
            msgBoxTitleTextID = 'saveCharacterHasBeenSavedTitle'
            msgBoxDescTextID = 'saveCharacterHasBeenSavedDesc'
        else:
            msgBoxTitleTextID = 'saveCharacterHasBeenSavedShortTitle'
            msgBoxDescTextID = 'saveCharacterHasBeenSavedShortDesc'
            self.madeNewAccount = False
        self.msgBoxEx(TextCatalog.getClienttext(msgBoxTitleTextID, decodeStringEscape=True), [
         buttonTextID], [self.charSavedClickHandler], shadeScreen=True, descriptionText=TextCatalog.getClienttext(msgBoxDescTextID, decodeStringEscape=True))
        return

    def quitAnywaysClickHandler(self, buttonID):
        self.closeMsgBox(buttonID)
        self.reallyQuitGame()
        return

    def quitSaveClickHandler(self, buttonID):
        self.closeMsgBox(buttonID)
        self.saveCharacter(quitAfterSuccess=True)
        return

    def saveExistingClickHandler(self, buttonID):
        self.closeMsgBox(buttonID)
        self.useAccountDialog.open()
        return

    def saveCreateClickHandler(self, buttonID):
        self.closeMsgBox(buttonID)
        self.createAccountDialog.open()
        return

    def reallyQuitYesClickHandler(self, buttonID):
        self.closeMsgBox(buttonID)
        self._quitGame()
        return

    def reallyQuitNoClickHandler(self, buttonID):
        self.closeMsgBox(buttonID)
        self._continueGame()
        return

    def charSavedClickHandler(self, buttonID):
        self.closeMsgBox(buttonID)
        self.savedCharCallback(False)
        if self.quitAfterSuccess:
            self._quitGame()
        else:
            self._continueGame()
        return

    def _quitGame(self):
        self.quitAfterSuccess = False
        self.quitGameCallback()
        return

    def _continueGame(self):
        self.closeAccountDialogs()
        self.quitAfterSuccess = False
        self.continueGameCallback()
        return


# return  # was bare module-level return

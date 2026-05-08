# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\MainMenu.pyo
# Compiled at: 2009-12-04 07:37:24
import webbrowser
from proto.framework.Configurable import Configurable
from proto.framework.TextCatalog import TextCatalog
from proto.engine.SoundSource import SoundSource
from proto.framework.Service import Service, handle
from proto.libs.massive.AdClient import getAdRunnable
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.MsgBoxMixin import MsgBoxMixin
from client.libs.gui.gamegui.SaveCharacterDialogFlow import SaveCharacterDialogFlow
from client.libs.gui.dialogs.SoundOptionsMenu import SoundOptionsMenu
from client.libs.gui.dialogs.VideoOptionsMenu import VideoOptionsMenu
from client.libs.gui.dialogs.InterfaceOptionsMenu import InterfaceOptionsMenu
from client.libs.gui.dialogs.SocialNetworksOptionsMenu import SocialNetworksOptionsMenu
from client.libs.gui.dialogs.CreditsMenu import CreditsMenu
from client.libs.network.Message import MessageOut
from client.libs.network.Protocol import unstuckMsg
from client.libs.gui.gamegui.DialogFactory import DialogFactory
from client.libs.PlayerCharacterRegistry import getOwnPlayer
from client.libs.TutorialLogic import isTutorialEnabled, wasTutorialEnabled
from client.libs.DialogManager import DialogManager

class Questionnairs:

    def __init__(self, gameOptions):
        self.exitURLs = {}
        self.level2URLs = {}
        self.__gameOptions = gameOptions
        self.__reachedLevel = 0
        self.__skillLevel = 0
        self.__msgBox = None
        self.__closeCallback = None
        return

    def playerSkillLevelChanged(self, player, skillLevel):
        if 0 == self.__skillLevel:
            self.__skillLevel = skillLevel
        elif player == getOwnPlayer() and skillLevel in self.level2URLs:
            self.__reachedLevel = skillLevel
        return

    def openExit(self, closeCallback):
        self.__openURL(self.exitURLs)
        closeCallback()
        return

    def openLevel(self, closeCallback):
        self.__closeCallback = closeCallback
        if self.__reachedLevel:
            self.__messageBox('surveyLevelReached')
        else:
            self.__closeCallback()
        return

    def __messageBox(self, textID):
        text = TextCatalog.getClienttext(textID, decodeStringEscape=True)
        self.__msgBox = MsgBoxMixin()
        self.__msgBox.msgBoxEx(text, ['buttonOk'], [self.__close], shadeScreen=True)
        return

    def __close(self, buttonID):
        self.__msgBox.closeMsgBox()
        self.__openURL(self.level2URLs.get(self.__reachedLevel))
        self.__closeCallback()
        self.__closeCallback = None
        self.__gameOptions = None
        self.exitURLs = None
        self.level2URLs = None
        return

    def __openURL(self, urls):
        url = urls.get(self.__gameOptions.localSettings['activeLanguage'], None)
        if url is not None:
            webbrowser.open(url)
        return


class MainMenu(Service, MsgBoxMixin, GuiBuilder, Configurable, SoundSource):

    def __init__(self, answerDispatcher, gameOptions, shutDownGameCallback, exitCallback):
        self.visible = True
        self.windowLayout = None
        self.questionnairs = Questionnairs(gameOptions)
        Configurable.__init__(self, 'data/config/dialogs/mainMenu.ini')
        self.initialize()
        GuiBuilder.__init__(self)
        if self.windowLayout:
            self.buildGuiElements(self.windowLayout)
        MsgBoxMixin.__init__(self)
        ownPlayer = getOwnPlayer()
        if ownPlayer:
            self.setNeedToSaveCharacter(ownPlayer.isTemporaryCharacter())
        self.answerDispatcher = answerDispatcher
        self.gameOptions = gameOptions
        self.shutDownGameCallback = shutDownGameCallback
        self.exitCallback = exitCallback
        self.optionDialog = None
        self.saveCharacterDialogFlow = SaveCharacterDialogFlow(answerDispatcher, gameOptions, self.doExit, self.returnToGameClickHandler, self.setNeedToSaveCharacter)
        Service.__init__(self, 'MainMenu')
        self.activate()
        self.updateTutorialStatus(isTutorialEnabled())
        self.hide(playSound=False)
        return

    @handle('updateTutorialStatus')
    def updateTutorialStatus(self, enabled):
        if self.visible:
            unstuckGroup = self.getElementByName('unstuckGroup')
            if enabled:
                unstuckGroup.hide()
            else:
                unstuckGroup.show()
            for element in self.getRootElements():
                element.update()

        return

    @handle('playerSkillLevelChanged')
    def playerSkillLevelChanged(self, player, delta, skillLevel):
        self.questionnairs.playerSkillLevelChanged(player, skillLevel)
        return

    def destroy(self):
        self.answerDispatcher = None
        self.gameOptions = None
        self.shutDownGameCallback = None
        self.exitCallback = None
        self.questionnairs = None
        self.__destroyOptionDialog()
        Service.destroy(self)
        self.removeAllSounds()
        GuiBuilder.destroy(self)
        MsgBoxMixin.destroy(self)
        if self.saveCharacterDialogFlow is not None:
            self.saveCharacterDialogFlow.destroy()
            self.saveCharacterDialogFlow = None
        return

    def toggle(self):
        if self.optionDialog:
            self.closeOptionDialog()
        elif self.visible:
            self.hide()
        else:
            self.show()
        return

    def hide(self, playSound=True):
        if self.visible and playSound:
            self.playSound('close')
        self.visible = False
        if self.msgBoxDialog:
            self.closeMsgBox(-1)
        for element in self.getRootElements():
            element.hide()

        ar = getAdRunnable()
        if ar:
            ar.unpause(1)
        return

    def show(self):
        self.visible = True
        for element in self.getRootElements():
            element.show()

        self.updateTutorialStatus(isTutorialEnabled())
        ar = getAdRunnable()
        if ar:
            ar.pause(1)
        return

    def setNeedToSaveCharacter(self, needToSaveCharacter):
        self.needToSaveCharacter = needToSaveCharacter
        ownPlayer = getOwnPlayer()
        if ownPlayer:
            ownPlayer.setTemporaryCharacter(needToSaveCharacter)
        saveCharacterButton = self.getElementByName('saveCharacter')
        logoutButton = self.getElementByName('logout')
        buttonGroup = self.getElementByName('buttonGroup')
        if saveCharacterButton and logoutButton and buttonGroup:
            if self.needToSaveCharacter:
                saveCharacterButton.show()
                logoutButton.hide()
            else:
                saveCharacterButton.hide()
                logoutButton.show()
            buttonGroup.update()
        return

    def doExit(self):
        if self.needToSaveCharacter:
            self.questionnairs.openExit(self.__destroyAndExit)
        else:
            self.questionnairs.openLevel(self.__destroyAndExit)
        return

    def __destroyAndExit(self):
        exitCallback = self.exitCallback
        self.destroy()
        exitCallback()
        return

    def __destroyOptionDialog(self):
        if self.optionDialog:
            self.optionDialog.destroy()
            self.optionDialog = None
        return

    def closeOptionDialog(self):
        self.__destroyOptionDialog()
        self.show()
        return

    def videoOptionsClickHandler(self):
        self.optionDialog = VideoOptionsMenu(self.gameOptions, self.closeOptionDialog)
        self.hide(False)
        return

    def soundOptionsClickHandler(self):
        self.optionDialog = SoundOptionsMenu('data/config/dialogs/soundOptionsMenu.ini', self.gameOptions, self.closeOptionDialog)
        self.hide(False)
        return

    def interfaceOptionsClickHandler(self):
        self.optionDialog = InterfaceOptionsMenu(self.gameOptions, self.closeOptionDialog)
        self.hide(False)
        return

    def socialNetworkOptionsClickHandler(self):
        self.optionDialog = SocialNetworksOptionsMenu(self.gameOptions, self.closeOptionDialog)
        self.hide(False)
        return

    def helpClickHandler(self):
        return

    def saveCharacterClickHandler(self):
        self.saveCharacterDialogFlow.saveCharacter()
        return

    def logoutClickHandler(self):
        self.questionnairs.openLevel(self.__destroyAndShutdownGame)
        return

    def __destroyAndShutdownGame(self):
        shutDownGameCallback = self.shutDownGameCallback
        self.destroy()
        shutDownGameCallback()
        return

    def exitGameClickHandler(self):
        if self.needToSaveCharacter:
            self.saveCharacterDialogFlow.quitGame()
        else:
            self.saveCharacterDialogFlow.reallyQuitGame()
        return

    def returnToGameClickHandler(self):
        self.hide()
        return

    def unstuckClickHandler(self):
        self.msgBoxEx(TextCatalog.getClienttext('unstuckCharacterTitle'), [
         'buttonCancel', 'buttonOk'], [
         self.unstuckCancelHandler, self.unstuckOkHandler], shadeScreen=True, descriptionText=TextCatalog.getClienttext('unstuckCharacterDesc', decodeStringEscape=True))
        return

    def creditsClickHandler(self):
        self.optionDialog = CreditsMenu(self.closeOptionDialog)
        self.hide(False)
        return

    def __unshade(self):
        df = DialogFactory.getSingleton()
        if df:
            df.unShadeWindow()
        return

    def unstuckCancelHandler(self, buttonIndex):
        self.__unshade()
        MsgBoxMixin.destroy(self)
        return

    def unstuckOkHandler(self, buttonIndex):
        self.__unshade()
        self.hide()
        dm = DialogManager.getSingleton()
        if dm is not None:
            dm.closeAllDialogs()
        MessageOut(unstuckMsg)
        return

    def setWindowLayout(self, layout):
        self.windowLayout = layout
        return

    def loadExitQuestionnaireURLsData(self, data):
        self.questionnairs.exitURLs = data
        return

    def loadReachedFirstLevelQuestionnaireURLsData(self, data):
        self.__setQuestionnaire(data)
        return

    def loadReachedSecondLevelQuestionnaireURLsData(self, data):
        self.__setQuestionnaire(data)
        return

    def __setQuestionnaire(self, data):
        level = int(data['level'])
        self.questionnairs.level2URLs[level] = data
        return


# return  # was bare module-level return

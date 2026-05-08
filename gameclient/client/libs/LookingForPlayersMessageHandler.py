# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\LookingForPlayersMessageHandler.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.Service import Service, Command, handle
from client.libs.Quest import Quest
from client.libs.network.Protocol import playersFoundMsg, playersLookingMsg, whoIsLookingMsg, lookingForPlayersMsg, rejectedMsg
from client.libs.network.Handler import Handler
from client.libs.network.Message import MessageOut, MessageIn
from client.libs.gui.dialogs.LookingForPlayersDialog import LookingForPlayersDialog, PlayerStruct
from client.libs.TextOutputDispatcher import TextOutputDispatcher
import client.libs.globalObjects as globalObjects

class LookingForPlayersMessageHandler(Service):

    def __init__(self, dialogManager, answerDispatcher):
        self.dialogManager = dialogManager
        self.lookingForPlayersDialog = LookingForPlayersDialog('data/config/dialogs/lookingForPlayersDialog.ini', dialogManager.questLog.getQuestsAndCurrentlyTracked)
        self.lookingForPlayersDialog.stash()
        if answerDispatcher:
            answerDispatcher.registerAnswerHandler(whoIsLookingMsg, Handler(self.handleWhoIsLookingAnswer))
            answerDispatcher.registerAnswerHandler(lookingForPlayersMsg, Handler(self.handleLookingForPlayersMsgAnswer))
        Service.__init__(self)
        self.addCommand(Command('toggleLookingForPlayers', self.toggleDialog))
        self.addCommand(Command('lookForPlayerForQuest', self.lookForPlayerForQuest))
        self.addCommand(Command('lookForPlayerDialogReloadDropDowns', self.reloadDropDowns))
        self.activate()
        return

    def destroy(self):
        self.dialogManager = None
        self.lookingForPlayersDialog.destroy()
        self.lookingForPlayersDialog = None
        Service.destroy(self)
        return

    def closeDialog(self):
        if self.lookingForPlayersDialog is not None:
            self.lookingForPlayersDialog.closeButtonClickHandler()
        return

    @handle('toggleLookingForPlayers')
    def toggleDialog(self):
        if self.lookingForPlayersDialog is not None:
            if self.lookingForPlayersDialog.isStashed():
                if self.dialogManager:
                    self.dialogManager.closeAllDialogs(includingServerMessages=False)
                self.lookingForPlayersDialog.unstash()
            else:
                self.lookingForPlayersDialog.stash()
        return

    @handle('lookForPlayerForQuest')
    def lookForPlayerForQuest(self, questStableID):
        if self.lookingForPlayersDialog.isStashed():
            if self.dialogManager:
                self.dialogManager.closeAllDialogs(includingServerMessages=False)
            self.lookingForPlayersDialog.unstash()
            self.lookingForPlayersDialog.preselectQuest(questStableID)
        return

    @handle('lookForPlayerDialogReloadDropDowns')
    def reloadDropDowns(self):
        self.lookingForPlayersDialog.reloadDropDowns()
        return

    def isOpenDialogRequestAllowedForObject(self, objectID):
        ret = True
        if self.lookingForPlayersDialog is not None:
            ret = self.lookingForPlayersDialog.isStashed()
        return ret

    def handleWhoIsLookingAnswer(self, question, answer):
        if question.isValid() and answer.isValid():
            if answer.getID() == rejectedMsg:
                TextOutputDispatcher.writeScript(answer.getData()[1])
            elif answer.getID() == playersLookingMsg:
                playerList = []
                for (objectID, name, skillLevel, stableID, comment) in answer.getData()[1]:
                    playerList.append(PlayerStruct(objectID, name, skillLevel, self.__getTargetOrQuestName(stableID), comment))

                self.updateLookingForPlayersDialog(playerList, question)
            else:
                logging.error('got an answer with an unexpected id: %s', answer.getID())
        else:
            logging.error('question or answer was invalid. Question: %s, Answer: %s', question, answer)
        return

    def handleLookingForPlayersMsgAnswer(self, question, answer):
        if question.isValid() and answer.isValid():
            if answer.getID() == rejectedMsg:
                TextOutputDispatcher.writeScript(answer.getData()[1])
            elif answer.getID() == playersFoundMsg:
                playerList = []
                for (objectID, name, skillLevel, comment) in answer.getData()[1]:
                    playerList.append(PlayerStruct(objectID, name, skillLevel, None, comment))

                self.updateLookingForPlayersDialog(playerList, question)
            else:
                logging.error('got an answer with an unexpected id: %s', answer.getID())
        else:
            logging.error('question or answer was invalid. Question: %s, Answer: %s', question, answer)
        return

    def updateLookingForPlayersDialog(self, playerList, question):
        self.lookingForPlayersDialog.update(playerList, question)
        return

    def __getTargetOrQuestName(self, stableID):
        sectorRegistry = globalObjects.sectorRegistry
        if sectorRegistry:
            sector = sectorRegistry.getSectorByStableID(stableID)
            if sector:
                return sector.getName()
        r = Quest.getTitleForStableID(stableID)
        return r


# return  # was bare module-level return

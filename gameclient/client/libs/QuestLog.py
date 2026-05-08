# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\QuestLog.pyo
# Compiled at: 2009-12-01 03:22:38
import sys, logging
from functools import cmp_to_key
from panda3d.core import Vec3
from proto.framework.TextCatalog import TextCatalog
from proto.framework.Service import Service, Command, handle
from proto.framework.Configurable import Configurable
from proto.framework.utilities import doMethodAfterNFrames
from proto.engine.SoundSource import SoundSource
from proto.framework.Singleton import Singleton
from client.libs.Quest import Quest
from client.libs.PlayerCharacterRegistry import getPlayerName, getPlayer
from client.libs.network.Protocol import questDescriptionMsg, questLogMsg, questFinishedMsg, questObjectiveItemProgressMsg
from client.libs.network.Protocol import questObjectiveFlagProgressMsg, QS_Offered, QS_InProgress, QS_ReadyForCompletion
from client.libs.network.Protocol import questAcceptedMsg, questCompletionMsg, closeQuestDialogMsg, cancelQuestMsg, acknowledgedMsg
from client.libs.network.Protocol import rejectedMsg, ackTrackedQuestMsg, rejectTrackedQuestMsg, requestTrackedQuestMsg
from client.libs.network.Protocol import askIfClientAutoTracksQuestsMsg, tellIfClientAutoTracksQuestsMsg
from client.libs.network.Protocol import NC_OffersQuestValue
from client.libs.network.ProtocolDatatypes import QuestID, Boolean
from client.libs.network.Message import MessageOut
from client.libs.network.Handler import Handler, LookupHandler
from client.libs.gui.dialogs.QuestDialogGetQuest import QuestDialogGetQuest
from client.libs.gui.dialogs.QuestDialogReadQuest import QuestDialogReadQuest
from client.libs.gui.dialogs.QuestDialogReturnQuest import QuestDialogReturnQuest
from client.libs.gui.dialogs.QuestDialogSummary import QuestDialogSummary
from client.libs.gui.dialogs.QuestDialogQuestLog import QuestDialogQuestLog
from client.libs.TextOutputDispatcher import TextOutputDispatcher
from client.libs.gui.PlaceVisualization import PlaceVisualization
from client.libs.TutorialLogic import isTutorialEnabled

class QuestLog(Service, Configurable, SoundSource):
    QuestStatusToDialogType = {QS_Offered: QuestDialogGetQuest, 
       QS_InProgress: QuestDialogReadQuest, 
       QS_ReadyForCompletion: QuestDialogReturnQuest}

    def __init__(self, configPath, dialogManager, messageDispatcher, answerDispatcher, localSettings):
        self.dialogManager = dialogManager
        self.quests = {}
        self.dialog = None
        self.currentNpcObjectID = None
        self.pv = PlaceVisualization('data/config/PlaceIntoQuestLog.ini')
        self.localSettings = localSettings
        Configurable.__init__(self, configPath)
        self.initialize()
        self.__trackedQuestID = None
        self.__lastViewedQuestID = None
        if messageDispatcher:
            messageDispatcher.registerHandler(questDescriptionMsg, Handler(self.questDescriptionMsgHandler, usesSerial=True))
            messageDispatcher.registerHandler(questLogMsg, Handler(self.questLogMsgHandler))
            messageDispatcher.registerHandler(questFinishedMsg, Handler(self.questFinishedMsgHandler))
            messageDispatcher.registerHandler(closeQuestDialogMsg, Handler(self.questCloseQuestDialogMsgHandler))
            messageDispatcher.registerHandler(askIfClientAutoTracksQuestsMsg, Handler(self.askIfClientAutoTracksQuestsMsgHandler))
            messageDispatcher.registerHandler(questObjectiveItemProgressMsg, LookupHandler(self.lookupQuest, 'questObjectiveItemProgressMsgHandler'))
            messageDispatcher.registerHandler(questObjectiveFlagProgressMsg, LookupHandler(self.lookupQuest, 'questObjectiveFlagProgressMsgHandler'))
            messageDispatcher.registerHandler(ackTrackedQuestMsg, Handler(self.ackTrackedQuestMsgHandler))
            messageDispatcher.registerHandler(rejectTrackedQuestMsg, Handler(self.rejectTrackedQuestMsgHandler))
            answerDispatcher.registerAnswerHandler(questAcceptedMsg, Handler(self.questAcceptedMsgAnswerHandler))
            answerDispatcher.registerAnswerHandler(questCompletionMsg, Handler(self.questCompletionMsgAnswerHandler))
            answerDispatcher.registerAnswerHandler(cancelQuestMsg, Handler(self.cancelQuestMsgAnswerHandler))
        Service.__init__(self)
        self.addCommand(Command('toggleQuestLog', self.toggleQuestLog))
        self.addCommand(Command('setLastViewedQuest', self.setLastViewedQuest))
        self.activate()
        return

    def destroy(self):
        self.__reset()
        self.pv.destroy()
        self.pv = None
        Service.destroy(self)
        self.removeAllSounds()
        self.__notifyOfChanges()
        return

    def __reset(self):
        self.__setDialog(None)
        for quest in list(self.quests.values()):
            quest.destroy()

        self.quests = {}
        return

    def __notifyOfChanges(self):
        messenger.send('lookForPlayerDialogReloadDropDowns')
        return

    def getQuestsAndCurrentlyTracked(self):
        currentlyTrackedQuest = self.quests.get(self.__trackedQuestID, None)
        currentlyTrackedQuestStableID = None
        if currentlyTrackedQuest is not None:
            currentlyTrackedQuestStableID = currentlyTrackedQuest.stableID
        return ([quest for quest in self.__sortedQuests()], currentlyTrackedQuestStableID)

    def __sortedQuests(self):
        return sorted(list(self.quests.values()), key=cmp_to_key(self.__cmpQuest))

    def __cmpQuest(self, lhs, rhs):
        if lhs.skillLevel == rhs.skillLevel:
            return (lhs.getTitle() > rhs.getTitle()) - (lhs.getTitle() < rhs.getTitle())
        else:
            return (lhs.skillLevel > rhs.skillLevel) - (lhs.skillLevel < rhs.skillLevel)
        return

    def lookupQuest(self, questID, *args):
        quest = self.quests.get(questID)
        if questID is None:
            logging.warning('lookup for quest failed: %r is not known', questID)
        return quest

    def questDescriptionMsgHandler(self, serial, npcObjectID, questDescriptions):
        allowOpen = True
        if self.dialogManager:
            allowOpen = self.dialogManager.isOpenDialogAllowedForObject(npcObjectID, serial)
        if allowOpen:
            npcName = getPlayerName(npcObjectID)
            quests = [Quest(*questDescription) for questDescription in questDescriptions]
            if len(quests) > 1:
                npcText = ''
                self.__setDialog(QuestDialogSummary(npcName, npcObjectID, npcText, self.__questSummaryOpenQuestDialog, quests), npcObjectID)
            elif len(quests) > 0:
                quest = quests[0]
                self.__setDialog(self.__openQuestDialogFromQuest(npcName, npcObjectID, quests[0]), npcObjectID)
        self.__notifyOfChanges()
        return

    def isOpenDialogRequestAllowedForObject(self, objectID):
        ret = True
        if self.dialog:
            ret = False
            if self.currentNpcObjectID is None:
                player = getPlayer(objectID)
                if player and player.categoryBits & NC_OffersQuestValue:
                    self.__setDialog(None)
                    ret = True
        return ret

    def __questSummaryOpenQuestDialog(self, npcName, npcObjectID, quest):
        if quest:
            self.__setDialog(self.__openQuestDialogFromQuest(npcName, npcObjectID, quest), npcObjectID)
        else:
            self.__setDialog(None)
        return

    def __setDialog(self, dialog, npcObjectID=None):
        if self.dialog:
            self.dialog.destroy()
        self.dialog = dialog
        self.currentNpcObjectID = npcObjectID
        return

    def __getQuestDialogType(self, quest):
        return QuestLog.QuestStatusToDialogType.get(quest.status, None)

    def __openQuestDialogFromQuest(self, npcName, npcObjectID, quest):
        questDialogClass = self.__getQuestDialogType(quest)
        if questDialogClass:
            self.quests[quest.questID] = quest
            return questDialogClass(npcName, npcObjectID, quest, self.__doneCallback)
        return

    def questLogMsgHandler(self, questDescriptionList):
        self.__reset()
        for questDescription in questDescriptionList:
            quest = Quest(*questDescription)
            self.quests[quest.questID] = quest

        self.__notifyOfChanges()
        return

    def questFinishedMsgHandler(self, questID, isFinished):
        quest = self.lookupQuest(questID)
        if quest:
            quest.questFinishedMsgHandler(questID, isFinished)
        return

    def questCloseQuestDialogMsgHandler(self):
        if self.dialog and not isinstance(self.dialog, QuestDialogQuestLog):
            self.dialog.closeButtonClickHandler()
        return

    def questCloseQuestDialogs(self):
        if self.dialog:
            self.dialog.closeButtonClickHandler()
        return

    def __removeQuest(self, questID):
        if questID in self.quests:
            self.quests.pop(questID)
            if questID == self.__lastViewedQuestID:
                self.__lastViewedQuestID = None
            self.__selectQuest()
            self.__notifyOfChanges()
        else:
            logging.warning('Questlog inconsistent: %r not found', questID)
        return

    def __removeQuestUpdateLog(self, questID):
        quest = self.quests.get(questID, None)
        if quest:
            if self.dialog and hasattr(self.dialog, 'removeQuest'):
                self.dialog.removeQuest(quest)
            self.__removeQuest(quest.questID)
        return

    def __doneCallback(self, quest, removeQuest):
        self.__setDialog(None)
        if removeQuest and quest:
            self.__removeQuest(quest.questID)
        elif quest:
            if quest.status == QS_Offered:
                quest.status = QS_InProgress
        return

    def openQuestLogDialog(self):
        self.__setDialog(QuestDialogQuestLog(list(self.quests.values()), self.__questLogDoneCallback))
        if self.__trackedQuestID:
            self.ackTrackedQuestMsgHandler(self.__trackedQuestID)
        else:
            self.rejectTrackedQuestMsgHandler(None)
        self.__selectQuest()
        return

    def __selectQuest(self):
        if self.dialog and self.quests:
            questIdxToSelect = list(self.quests.keys())[0]
            if self.__lastViewedQuestID in list(self.quests.keys()):
                questIdxToSelect = self.__lastViewedQuestID
            elif self.__trackedQuestID in list(self.quests.keys()):
                questIdxToSelect = self.__trackedQuestID
            else:
                lowestSkillLevel = sys.maxsize
                for quest in list(self.quests.values()):
                    if quest.skillLevel < lowestSkillLevel:
                        lowestSkillLevel = quest.skillLevel
                        questIdxToSelect = quest.questID

            questToSelect = self.quests.get(questIdxToSelect)
            self.dialog.setQuestContent(questToSelect)
            self.dialog.selectCurrentQuest()
        return

    def __questLogDoneCallback(self, quest):
        self.__setDialog(None)
        return

    def __questMsgAnswerHandler(self, question, answer, acceptHandler, rejectHandler):
        questID = question.getData()[0]
        answerID = answer.getID()
        if answerID == acknowledgedMsg:
            acceptHandler(questID)
        elif answerID == rejectedMsg:
            TextOutputDispatcher.writeScript(answer.getData()[1])
            rejectHandler(questID)
        else:
            logging.warning('Got unexpected answer: %r', answerID)
        return

    def questAcceptedMsgAnswerHandler(self, question, answer):
        self.__questMsgAnswerHandler(question, answer, self.__questAcceptAckMsgHandler, self.__removeQuest)
        return

    def __questAcceptAckMsgHandler(self, questID):
        self.playSound('acceptQuest')
        quest = self.lookupQuest(questID)
        if quest:
            messenger.send('acceptQuest', [quest.stableID])
        doMethodAfterNFrames(1, self.pv.showPlacement)
        if self.__isAutoTracking() and not self.__trackedQuestID:
            MessageOut(requestTrackedQuestMsg, QuestID(quest.questID))
        return

    def __isAutoTracking(self):
        return self.localSettings and self.localSettings.get('autoTrackLastAcceptedQuest')

    def questCompletionMsgAnswerHandler(self, question, answer):
        self.__questMsgAnswerHandler(question, answer, self.__questCompletionAckMsgHandler, (lambda questID: None))
        return

    def __questCompletionAckMsgHandler(self, questID):
        self.playSound('completeQuest')
        quest = self.lookupQuest(questID)
        if quest:
            messenger.send('completeQuest', [quest.stableID])
        quest = self.lookupQuest(questID)
        if quest:
            TextOutputDispatcher.writeClienttext('questCompleted', questName=quest.getTitle())
        self.__removeQuest(questID)
        return

    def cancelQuestMsgAnswerHandler(self, question, answer):
        self.__questMsgAnswerHandler(question, answer, self.__removeQuestUpdateLog, (lambda questID: None))
        return

    def ackTrackedQuestMsgHandler(self, questID):
        shallWriteTrackedQuest = self.__trackedQuestID != questID and not isTutorialEnabled()
        self.rejectTrackedQuestMsgHandler(questID)
        questToTrack = self.lookupQuest(questID)
        if questToTrack:
            if shallWriteTrackedQuest:
                TextOutputDispatcher.writeClienttext('trackedQuest', questName=questToTrack.getTitle())
            self.__trackedQuestID = questID
            if self.dialog:
                self.dialog.trackQuest(questToTrack, True)
        else:
            self.__trackedQuestID = None
        return

    def rejectTrackedQuestMsgHandler(self, questID):
        if self.dialog:
            currentTrackedQuest = self.quests.get(self.__trackedQuestID)
            if currentTrackedQuest:
                self.dialog.trackQuest(currentTrackedQuest, False)
        self.__trackedQuestID = None
        return

    def askIfClientAutoTracksQuestsMsgHandler(self):
        MessageOut(tellIfClientAutoTracksQuestsMsg, Boolean(self.__isAutoTracking()))
        return

    def toggleQuestLog(self):
        if self.dialog:
            if isinstance(self.dialog, QuestDialogQuestLog):
                self.__setDialog(None)
            else:
                self.dialog.closeButtonClickHandler()
                self.openQuestLogDialog()
        elif self.dialogManager:
            self.dialogManager.closeAllDialogs(includingServerMessages=False)
        self.openQuestLogDialog()
        return

    @handle('setLastViewedQuest')
    def setLastViewedQuest(self, questID):
        self.__lastViewedQuestID = questID
        return

    @handle('updateTutorialStatusFromServer')
    def updateTutorialStatus(self, isTutorialEnabled):
        if not isTutorialEnabled:
            self.__trackedQuestID = None
        return


# return  # was bare module-level return

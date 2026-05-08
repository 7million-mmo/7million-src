# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\Quest.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.TextCatalog import TextCatalog
from client.libs.network.Protocol import IT_NONE, IT_CLOTH, IT_PLAN, IT_BAG, IT_TOOL, IT_VALUABLE, IT_CHEQUE, itemChoice
from client.libs.network.Protocol import QS_InProgress, QS_ReadyForCompletion
from client.libs.network.ProtocolDatatypes import ProgressByte
from client.libs.ItemFactory import createItem, parseItems
from client.libs.TextOutputDispatcher import TextOutputDispatcher

class Quest:
    Description = 'description'
    Objective = 'objective'
    Completion = 'completion'
    Title = 'title'

    def __init__(self, questID, stableID, questItems, objectiveItems, objectiveFlags, rewardItems, choiceRewardItems, reputationReward, cashReward, status, isDaily, isSocial, suggestedPlayers, isRepeatable, skillLevel):
        self.questID = questID
        self.stableID = stableID
        self.questItems = []
        self.objectiveItems = dict([item for (item, (progress,)) in zip(*parseItems(objectiveItems))])
        self.objectiveFlags = dict(objectiveFlags)
        self.rewardItems = parseItems(rewardItems)[0]
        self.choiceRewardItems = parseItems(choiceRewardItems)[0]
        self.reputationReward = reputationReward
        self.cashReward = cashReward
        self.status = status
        self.isDaily = isDaily
        self.isRepeatable = isRepeatable
        self.isSocial = isSocial
        self.suggestedPlayers = suggestedPlayers
        self.skillLevel = skillLevel
        return

    def destroy(self):
        for itemList in [self.questItems, self.rewardItems, self.choiceRewardItems, [item for (item, progress) in list(self.objectiveItems.values())]]:
            for item in itemList:
                if item:
                    item.destroy()

        self.questItems = []
        self.objectiveItems = {}
        self.objectiveFlags = {}
        self.rewardItems = []
        self.choiceRewardItems = []
        self.reputationReward = []
        return

    def questFinishedMsgHandler(self, questID, isComplete):
        if isComplete:
            if self.status != QS_ReadyForCompletion:
                self.status = QS_ReadyForCompletion
                if self.objectiveItems or self.objectiveFlags:
                    TextOutputDispatcher.writeClienttext('questObjectivesCompleted', questName=self.getTitle())
        else:
            self.status = QS_InProgress
        return

    def __getObjectiveItemProgressString(self, stableID):
        progress = self.objectiveItems[stableID][1]
        completed = ''
        if progress.completed():
            completed = TextCatalog.getClienttext('questFlagCompleted')
        return TextCatalog.getClienttext('questItemProgress', itemName=TextCatalog.getItem(stableID), progress=progress, completed=completed)

    def __getObjectiveFlagString(self, stableID):
        text = TextCatalog.getFlag('%s.%s' % (self.stableID, stableID))
        if stableID in self.objectiveFlags and self.objectiveFlags[stableID].completed():
            text += TextCatalog.getClienttext('questFlagCompleted')
        return text

    def questObjectiveItemProgressMsgHandler(self, questID, stableID, progress):
        if stableID in self.objectiveItems:
            self.objectiveItems[stableID][1] = progress
            completed = ''
            if progress.completed():
                completed = TextCatalog.getClienttext('questFlagCompleted')
            TextOutputDispatcher.writeClienttext('questItemProgress', itemName=TextCatalog.getItem(stableID), progress=progress, completed=completed)
        else:
            logging.warning('Received an objective item progress update, but the objetcive item %r is unknown', stableID)
        return

    def questObjectiveFlagProgressMsgHandler(self, questID, stableID, progress):
        if stableID in self.objectiveFlags:
            if progress.completed():
                self.objectiveFlags[stableID] = progress
                TextOutputDispatcher.writeClienttext('questStatus', statusText=self.__getObjectiveFlagString(stableID))
            else:
                newBits = self.objectiveFlags[stableID].getNewlySetBits(progress)
                for bit in newBits:
                    statusText = TextCatalog.getFlag('%s.%s.%d' % (self.stableID, stableID, bit))
                    if statusText:
                        TextOutputDispatcher.writeClienttext('questStatus', statusText=statusText)

                self.objectiveFlags[stableID] = progress
        else:
            logging.warning('Received an objective flag progress update, but the objetcive flag %r is unknown', stableID)
        return

    def __getQuestText(self, textID):
        return Quest._getQuestTextForTextID(textID)

    def getTitle(self):
        return Quest.getTitleForStableID(self.stableID)

    @staticmethod
    def getTitleForStableID(stableID, client_language=None):
        return Quest._getQuestTextForTextID('%s.%s' % (stableID, Quest.Title), client_language=client_language)

    @staticmethod
    def _getQuestTextForTextID(textID, client_language=None):
        text = TextCatalog.getQuest(textID, decodeStringEscape=True, client_language=client_language)
        if not text:
            logging.warning('Got empty string for quest text %s', str(textID))
            text = 'TBD'
        return text

    def getDescription(self):
        return self.__getQuestText('%s.%s' % (self.stableID, Quest.Description))

    def getObjectiveDescription(self):
        indent = '   '
        text = self.__getQuestText('%s.%s' % (self.stableID, Quest.Objective))
        if len(list(self.objectiveFlags.keys())) + len(list(self.objectiveItems.keys())) > 0:
            text += '\n'
            for stableID in list(self.objectiveFlags.keys()):
                text += '\n' + indent + self.__getObjectiveFlagString(stableID)

            for stableID in list(self.objectiveItems.keys()):
                text += '\n' + indent + self.__getObjectiveItemProgressString(stableID)

        return text

    def getQuestResult(self):
        return self.__getQuestText('%s.%s' % (self.stableID, Quest.Completion))

    def __str__(self):
        string = ('\n').join(('%r' % item for item in [self.questID, self.stableID, self.questItems, self.objectiveItems, self.objectiveFlags, self.rewardItems, self.choiceRewardItems, self.reputationReward, self.status]))
        return str(id(self)) + '\n' + string


# return  # was bare module-level return

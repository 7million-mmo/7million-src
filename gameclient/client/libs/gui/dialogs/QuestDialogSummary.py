# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\QuestDialogSummary.pyo
# Compiled at: 2009-12-01 03:22:27
from proto.framework.IndentedFileParser import parse, buildChildLists
from client.libs.gui.dialogs.QuestDialog import QuestDialog
from client.libs.network.Protocol import QS_Offered, QS_InProgress, QS_ReadyForCompletion

class QuestDialogSummary(QuestDialog):

    def __init__(self, npcName, npcObjectID, npcText, openQuestCallback, questList):
        self.npcName = npcName
        self.npcObjectID = npcObjectID
        self.npcText = npcText
        self.buildSortedQuestLists(questList)
        QuestDialog.__init__(self, npcName, openQuestCallback)
        return

    def readNodes(self):
        nodes = buildChildLists(parse('data/config/dialogs/questSummary_Layout.ini', True))
        return nodes

    def buildSortedQuestLists(self, questList):
        self.currentQuests = []
        self.availableQuests = []
        for quest in questList:
            if quest.status == QS_Offered:
                self.availableQuests.append(quest)
            elif quest.status == QS_InProgress or quest.status == QS_ReadyForCompletion:
                self.currentQuests.append(quest)

        return

    def getConstants(self):
        return {'$npcText': (self.npcText)}

    def modifyNodes(self, nodes):
        if len(self.currentQuests) > 0:
            self.modifyQuestNodes(nodes, 'currentQuestsGroup', 0, self.currentQuests)
        else:
            self.removeGroup(nodes, 'currentQuestsMainGroup')
        if len(self.availableQuests) > 0:
            self.modifyQuestNodes(nodes, 'availableQuestsGroup', len(self.currentQuests), self.availableQuests)
        else:
            self.removeGroup(nodes, 'availableQuestsMainGroup')
        return nodes

    def questIconClickHandler(self, idx):
        self.chooseQuest(self.getQuest(idx))
        return

    def questTitleClickHandler(self, idx):
        self.chooseQuest(self.getQuest(idx))
        return

    def getQuest(self, idx):
        idx = int(idx)
        if idx < len(self.currentQuests):
            return self.currentQuests[idx]
        idx -= len(self.currentQuests)
        return self.availableQuests[idx]

    def chooseQuest(self, quest):
        self._doneCallback(self.npcName, self.npcObjectID, quest)
        return

    def cancelClickHandler(self):
        self._doneCallback(self.npcName, self.npcObjectID, None)
        self.destroy()
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\QuestDialogGetQuest.pyo
# Compiled at: 2009-12-01 03:22:27
from client.libs.gui.dialogs.QuestDialog import QuestDialog
from client.libs.network.Message import MessageOut
from client.libs.network.ProtocolDatatypes import QuestID
from client.libs.network.Protocol import questAcceptedMsg

class QuestDialogGetQuest(QuestDialog):

    def __init__(self, npcName, npcObjectID, quest, doneCallback):
        self.quest = quest
        QuestDialog.__init__(self, npcName, doneCallback)
        self.setButtonNames('questDialogButtonDecline', 'questDialogButtonAccept')
        self.updateItemSlots()
        return

    def getConstants(self):
        constants = QuestDialog.getConstants(self)
        constants.update({'$questTitle': (self.quest.getTitle()), '$questTitleDescription': (self.quest.getDescription()), 
           '$questObjectiveDescription': (self.quest.getObjectiveDescription()), 
           '$scrolledFrameSize': (355, 361)})
        return constants

    def getExcludeElements(self):
        excludes = [
         1, 2, 3, 4, 5]
        excludes.extend(QuestDialog.getExcludeElements(self))
        return excludes

    def modifyNodes(self, nodes):
        nodes = QuestDialog.modifyNodes(self, nodes)
        currentItemSlotId = 0
        if len(self.quest.rewardItems) > 0:
            currentItemSlotId = self.modifyItemSlotNodes(nodes, 'itemSlotRewardGroup', self.quest.rewardItems, currentItemSlotId)
        if len(self.quest.choiceRewardItems) > 0:
            currentItemSlotId = self.modifyItemSlotNodes(nodes, 'itemSlotChoiceRewardGroup', self.quest.choiceRewardItems, currentItemSlotId)
        return nodes

    def cancelClickHandler(self):
        self._doneCallback(self.quest, True)
        return

    def okClickHandler(self):
        if self.quest:
            MessageOut(questAcceptedMsg, QuestID(self.quest.questID))
        self._doneCallback(self.quest, False)
        return


# return  # was bare module-level return

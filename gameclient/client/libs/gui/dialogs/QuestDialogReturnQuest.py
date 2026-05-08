# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\QuestDialogReturnQuest.pyo
# Compiled at: 2009-12-01 03:22:27
from proto.framework.TextCatalog import TextCatalog
from client.libs.network.Message import MessageOut
from client.libs.network.ProtocolDatatypes import QuestID, StableID
from client.libs.network.Protocol import questCompletionMsg
from client.libs.gui.dialogs.QuestDialog import QuestDialog
from client.libs.gui.MsgBoxMixin import MsgBoxMixin

class QuestDialogReturnQuest(QuestDialog, MsgBoxMixin):

    def __init__(self, npcName, npcObjectID, quest, doneCallback):
        self.quest = quest
        self.npcObjectID = npcObjectID
        self.selectedReward = 0
        QuestDialog.__init__(self, npcName, doneCallback)
        MsgBoxMixin.__init__(self)
        self.setButtonNames('questDialogButtonCancel', 'questDialogButtonComplete')
        self.updateItemSlots()
        self.setChoiceItemButtonHandlers()
        return

    def destroy(self):
        MsgBoxMixin.destroy(self)
        QuestDialog.destroy(self)
        return

    def setChoiceItemButtonHandlers(self):
        self.__choiceItems = []
        startOffset = len(self.quest.rewardItems)
        for (index, item) in enumerate(self.quest.choiceRewardItems):
            itemName = 'itemSlot' + str(index + startOffset)
            itemSlot = self.getElementByName(itemName)
            if itemSlot:
                self.__choiceItems.append(itemSlot)
                itemSlot.setClickHandler(self.__choiceClickHandler)

        return

    def __choiceClickHandler(self, itemSlot):
        for slot in self.__choiceItems:
            slot.highlight(False)

        itemSlot.highlight(True)
        item = itemSlot._getItem()
        if item:
            self.selectedReward = item.stableID
        return

    def getConstants(self):
        constants = QuestDialog.getConstants(self)
        constants.update({'$questTitle': (self.quest.getTitle()), '$questTitleDescription': (self.quest.getQuestResult()), 
           '$scrolledFrameSize': (355, 361)})
        return constants

    def getExcludeElements(self):
        excludes = [
         1, 2, 3, 4, 5, 6, 7]
        excludes.extend(QuestDialog.getExcludeElements(self))
        return excludes

    def modifyNodes(self, nodes):
        nodes = QuestDialog.modifyNodes(self, nodes)
        currentItemSlotId = self.modifyItemSlotNodes(nodes, 'itemSlotRewardGroup', self.quest.rewardItems)
        currentItemSlotId = self.modifyItemSlotNodes(nodes, 'itemSlotChoiceRewardGroup', self.quest.choiceRewardItems, currentItemSlotId)
        return nodes

    def cancelClickHandler(self):
        self._doneCallback(self.quest, False)
        return

    def okClickHandler(self):
        if self.quest:
            if self.selectedReward or len(self.quest.choiceRewardItems) == 0:
                MessageOut(questCompletionMsg, QuestID(self.quest.questID), StableID(self.selectedReward), self.npcObjectID)
                self._doneCallback(self.quest, False)
            else:
                self.msgBox(TextCatalog.getClienttext('questDialogChooseReward'))
        else:
            self._doneCallback(self.quest, False)
        return


# return  # was bare module-level return

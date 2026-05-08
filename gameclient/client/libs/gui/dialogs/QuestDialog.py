# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\QuestDialog.pyo
# Compiled at: 2009-12-01 03:22:27
import logging
from proto.framework.IndentedFileParser import parse, buildChildLists, ParserNode
from proto.framework.pcast import cast
from proto.framework.TextCatalog import TextCatalog
from proto.gui.GuiElement import GuiElement
from client.libs.gui.gamegui.DialogFactory import DialogFactory
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.DuplicateGuiElementsMixin import DuplicateGuiElementsMixin
from client.libs.gui.RegisterFeedbackElementMixin import RegisterFeedbackElementMixin
from client.libs.network.Protocol import QS_InProgress, QS_ReadyForCompletion, QS_Offered
from client.libs.Money import Money
from client.libs.TutorialLogic import isTutorialEnabled, wasTutorialEnabled
import client.libs.globalObjects as globalObjects
from client.libs.gui.dialogs.RepositionsDressingRoomMixin import RepositionsDressingRoomMixin

class QuestDialog(GuiBuilder, DuplicateGuiElementsMixin, RegisterFeedbackElementMixin, RepositionsDressingRoomMixin):

    def __init__(self, npcName, doneCallback):
        GuiBuilder.__init__(self)
        self.doneCallback = doneCallback
        nodes = self.readNodes()
        nodes = self.modifyNodes(nodes)
        nodes = buildChildLists(nodes)
        self.buildGuiElementsFromChildList(nodes, self.getConstants())
        questDescriptionWindow = self.getElementByName('questDescriptionWindow')
        if questDescriptionWindow:
            RegisterFeedbackElementMixin.__init__(self, None, None, questDescriptionWindow.frame)
        if npcName:
            captionElement = self.getElementByName('caption')
            if captionElement:
                captionElement.updateTextParams(npcName=npcName)
        self.dockDressingRoom()
        GuiElement.setTooltipShowMask(-1 & -3)
        return

    def destroy(self):
        GuiElement.setTooltipShowMask(-1)
        GuiBuilder.destroy(self)
        self.undockDressingRoom()
        return

    def readNodes(self):
        nodes = buildChildLists(parse('data/config/dialogs/questDialog_Layout.ini', True))
        return nodes

    def _doneCallback(self, *args):
        if callable(self.doneCallback):
            self.doneCallback(*args)
        else:
            logging.warning('The done callback is not callable.')
            self.destroy()
        return

    def getConstants(self):
        dollars = 0
        cents = 0
        if self.quest:
            (dollars, cents) = Money.calcDollarsCents(int(self.quest.cashReward))
        return {'$cashReward': (TextCatalog.getClienttext('questDialogCashReward', dollars=dollars, cents=cents, decodeStringEscape=True))}

    def getExcludeElements(self):
        excludes = []
        if self.quest:
            if int(self.quest.cashReward) == 0:
                excludes.append('cashRewardsDescription')
            if len(self.quest.rewardItems) < 1:
                excludes.append('rewardGroup')
            if len(self.quest.choiceRewardItems) < 1:
                excludes.append('choiceRewardGroup')
                if len(self.quest.rewardItems) < 1:
                    if int(self.quest.cashReward) == 0:
                        excludes.append('rewardsLabel')
                        excludes.append('cashRewardsDescription')
                    excludes.append('rewardsDescription')
        if isTutorialEnabled():
            excludes.append('cancel')
        return excludes

    def setButtonNames(self, cancelButton, okButton):
        for (elementName, textId) in [('cancel', cancelButton), ('ok', okButton)]:
            self.setElementText(elementName, textId)

        return

    def setElementText(self, elementName, textId, **params):
        element = self.getElementByName(elementName)
        if element:
            if textId:
                element.textID = textId
                element.updateTextParams(**params)
            else:
                element.hide()
        return

    def removeGroup(self, nodes, groupName):
        groupIdxStart = self.findNodeWithName(groupName, nodes)
        groupIdxEnd = self._getLastChildNode(nodes, groupIdxStart)
        del nodes[groupIdxStart:groupIdxEnd]
        return

    def modifyItemSlotNodes(self, nodes, itemSlotGroupName, items, startSlotId=0):
        (templateIdxStart, templateNodes) = self.extractTemplate(nodes, itemSlotGroupName)
        currentItemSlotId = startSlotId
        if templateIdxStart >= 0:
            numItemsPerGroup = 0
            for templateNode in templateNodes:
                if templateNode.type == 'ItemSlotQuest':
                    numItemsPerGroup = numItemsPerGroup + 1

            if numItemsPerGroup == 0:
                return currentItemSlotId
            numDuplicates = (len(items) + (numItemsPerGroup - 1)) // numItemsPerGroup
            insertIndex = templateIdxStart
            for i in range(0, numDuplicates):
                for (idx, templateNode) in enumerate(templateNodes):
                    node = ParserNode(templateNode)
                    addNode = True
                    if node.type == 'ItemSlotQuest':
                        if node.args['name'] == 'itemSlotName':
                            node.args['name'] = 'itemSlot' + str(currentItemSlotId)
                        addNode = currentItemSlotId - startSlotId < len(items)
                        if addNode:
                            currentItemSlotId = currentItemSlotId + 1
                    if addNode:
                        if node.parent:
                            if node.parent in templateNodes:
                                parentIndex = templateNodes.index(node.parent)
                                node.parent = nodes[insertIndex + parentIndex - idx]
                        nodes.insert(insertIndex, node)
                        insertIndex = insertIndex + 1

        else:
            logging.warning("modifyItemSlotNodes '" + itemSlotGroupName + "' not found in ini file")
        return currentItemSlotId

    def modifyQuestNodes(self, nodes, questsGroupName, questStartIdx, quests):
        (templateIdxStart, templateNodes) = self.extractTemplate(nodes, questsGroupName)
        if templateIdxStart >= 0:
            questIdx = questStartIdx
            insertIndex = templateIdxStart
            for quest in quests:
                title = quest.getTitle()
                for (idx, templateNode) in enumerate(templateNodes):
                    node = ParserNode(templateNode)
                    if node.args.get('extraArgs', None) == '$lineIndex':
                        node.args['extraArgs'] = [
                         questIdx]
                    if node.args.get('text', None) == '$questTitle':
                        node.args['text'] = title
                    if node.args.get('name', None) == 'questIcon':
                        if quest.status == QS_InProgress:
                            node.args['state'] = 0
                        elif quest.status == QS_ReadyForCompletion or quest.status == QS_Offered:
                            if quest.isRepeatable or quest.isDaily:
                                node.args['state'] = 2
                            else:
                                node.args['state'] = 1
                    if node.parent:
                        if node.parent in templateNodes:
                            parentIndex = templateNodes.index(node.parent)
                            node.parent = nodes[insertIndex + parentIndex - idx]
                    nodes.insert(insertIndex, node)
                    insertIndex = insertIndex + 1

                questIdx = questIdx + 1

        return

    def updateItemSlots(self):
        if self.quest:
            for (index, item) in enumerate(self.quest.rewardItems + self.quest.choiceRewardItems):
                itemName = 'itemSlot' + str(index)
                itemSlot = self.getElementByName(itemName)
                if itemSlot:
                    itemSlot.setItem(item)
                    itemSlot.update()

            if len(self.quest.rewardItems) > 0 and len(self.quest.choiceRewardItems) > 0:
                self.setElementText('questDialogChoiceRewardLabel', 'questDialogChoiceRewardAdditionaly')
        return

    def cancelClickHandler(self):
        return

    def closeButtonClickHandler(self):
        self.cancelClickHandler()
        return

    def trackQuest(self, quest, enable):
        return

    def getDebugInfo(self):
        if self.quest:
            return 'Quest\nTitle: %s\nQuestID: %s\nStableID: %s' % (self.quest.getTitle(), self.quest.questID, self.quest.stableID)
        else:
            return 'Quest\nQuest is None'
        return


# return  # was bare module-level return

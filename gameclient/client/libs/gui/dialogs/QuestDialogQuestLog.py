# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\QuestDialogQuestLog.pyo
# Compiled at: 2009-12-01 03:22:27
from panda3d.core import Vec4
import direct.gui.DirectGuiGlobals as DGG
from proto.framework.IndentedFileParser import buildChildLists, ParserNode
from proto.framework.Configurable import Configurable
from proto.framework.ServiceManager import ServiceManager
from proto.framework.TextCatalog import TextCatalog
from client.libs.gui.dialogs.QuestDialog import QuestDialog
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.network.Message import MessageOut
from client.libs.network.Protocol import cancelQuestMsg, requestTrackedQuestMsg
from client.libs.network.ProtocolDatatypes import QuestID

class QuestDialogQuestLog(QuestDialog, Configurable):

    def __init__(self, quests, doneCallback):
        self.quests = quests
        self.quest = None
        self.questGuiBuilder = None
        self.selectionColor = Vec4(1, 1, 1, 1)
        self.selectionColorMO = Vec4(1, 1, 1, 1)
        self.trackQuestButton = None
        self.lookForPlayersButton = None
        self.initRepeatableAndNormalLists()
        Configurable.__init__(self, 'data/config/dialogs/questDialogQuestLog.ini')
        self.initialize()
        QuestDialog.__init__(self, None, doneCallback)
        self.setButtonNames('questDialogButtonAbandon', 'questDialogButtonContinue')
        captionElement = self.getElementByName('caption')
        if captionElement:
            captionElement.textID = 'questDialogLogTitle'
            captionElement.updateTextParams()
        self.trackQuestButton = self.getElementByName('trackQuest')
        if self.trackQuestButton:
            self.trackQuestButton['state'] = DGG.DISABLED
            self.trackQuestButton['text'] = TextCatalog.getClienttext('questDialogButtonTrackQuest')
        self.lookForPlayersButton = self.getElementByName('lookingForPlayers')
        if self.lookForPlayersButton:
            self.lookForPlayersButton['state'] = DGG.DISABLED
        self.__requestTrack = True
        return

    def initRepeatableAndNormalLists(self):
        self.normalQuests = []
        self.repeatableQuests = []
        for quest in self.quests:
            if quest.isDaily or quest.isRepeatable:
                self.repeatableQuests.append(quest)
            else:
                self.normalQuests.append(quest)

        if not self.quests:
            self.disableQuestLogSpecialButtons()
        return

    def disableQuestLogSpecialButtons(self):
        if self.trackQuestButton:
            self.trackQuestButton['state'] = DGG.DISABLED
            self.trackQuestButton['text'] = TextCatalog.getClienttext('questDialogButtonTrackQuest')
        if self.lookForPlayersButton:
            self.lookForPlayersButton['state'] = DGG.DISABLED
        return

    def setSelectionColor(self, data):
        self.selectionColor = data
        return

    def setSelectionColorMO(self, data):
        self.selectionColorMO = data
        return

    def readNodes(self):
        nodes = QuestDialog.readNodes(self)
        (questTemplateNodeStartIdx, questTemplateNodes) = self.extractTemplate(nodes, 'questContent')
        nodes.insert(questTemplateNodeStartIdx, questTemplateNodes[0])
        self.questTemplateNodes = questTemplateNodes[1:]
        return nodes

    def getConstants(self):
        constants = QuestDialog.getConstants(self)
        if self.quest:
            constants.update({'$questTitle': (self.quest.getTitle()), '$questTitleDescription': (self.quest.getDescription()), 
               '$questObjectiveDescription': (self.quest.getObjectiveDescription()), 
               '$scrolledFrameSize': (355, 330)})
        else:
            constants.update({'$scrolledFrameSize': (355, 330)})
        return constants

    def getExcludeElements(self):
        excludes = [
         'objectivesLabel', 'questTitleDescription', 'topLevelGroupUsername']
        excludes.extend(QuestDialog.getExcludeElements(self))
        return excludes

    def modifyNodes(self, nodes):
        nodes = QuestDialog.modifyNodes(self, nodes)
        self.modifyQuestNodes(nodes, 'questGroup', 0, self.normalQuests)
        self.modifyQuestNodes(nodes, 'repeatableQuestGroup', 0, self.repeatableQuests)
        if self.quest:
            currentItemSlotId = 0
            if len(self.quest.rewardItems) > 0:
                currentItemSlotId = self.modifyItemSlotNodes(nodes, 'itemSlotRewardGroup', self.quest.rewardItems)
            if len(self.quest.choiceRewardItems) > 0:
                currentItemSlotId = self.modifyItemSlotNodes(nodes, 'itemSlotChoiceRewardGroup', self.quest.choiceRewardItems, currentItemSlotId)
        return nodes

    def setQuestContent(self, quest):
        self.quest = None
        if quest is not None and quest in self.quests:
            self.quest = quest
        questContentElement = self.getElementByName('questContent')
        questScrollWindowElement = self.getElementByName('questScrollWindow')
        if questContentElement and questScrollWindowElement:
            questContentElement.removeAll()
            if self.quest:
                nodes = []
                for templateNode in self.questTemplateNodes:
                    node = ParserNode(templateNode)
                    if node.parent:
                        if node.parent in self.questTemplateNodes:
                            parentIdx = self.questTemplateNodes.index(node.parent)
                            node.parent = nodes[parentIdx]
                        else:
                            node.parent = None
                    nodes.append(node)

                nodes = buildChildLists(nodes)
                nodes = self.modifyNodes(nodes)
                nodes = buildChildLists(nodes)
                self.questGuiBuilder = GuiBuilder()
                self.questGuiBuilder.buildGuiElementsFromChildList(nodes, self.getConstants())
                questContentElement.addElements(self.questGuiBuilder.getRootElements())
            questContentElement.update()
            questScrollWindowElement.scrolledFrame.updateCanvasSize(questContentElement.getDimensions())
            questScrollWindowElement.update()
            self.updateItemSlots()
        return

    def getAllElements(self):
        elementList = QuestDialog.getAllElements(self)
        if self.questGuiBuilder:
            elementList.extend(self.questGuiBuilder.getAllElements())
        return elementList

    def getRelevantQuestGroup(self, quest):
        if quest in self.normalQuests:
            questIdx = self.normalQuests.index(quest)
            listGroupElement = self.getElementByName('chooseQuestList')
            questScrollWindowElement = self.getElementByName('questListScrolledWindow')
            buttonName = 'questChooser'
        else:
            questIdx = self.repeatableQuests.index(quest)
            listGroupElement = self.getElementByName('chooseRepeatableQuestList')
            questScrollWindowElement = self.getElementByName('repeatableQuestListScrolledWindow')
            buttonName = 'repeatableQuestChooser'
        return (
         listGroupElement, questIdx, buttonName, questScrollWindowElement)

    def trackQuest(self, quest, enable):
        (listGroupElement, questIdx, buttonName, questScrollWindowElement) = self.getRelevantQuestGroup(quest)
        if listGroupElement:
            buttonElements = self.getElementsByNames([buttonName])
            frameElements = self.getElementsByNames([buttonName + '_frame'])
            for (buttonElement, frameElement) in zip(buttonElements, frameElements):
                if buttonElement['extraArgs'][0] == questIdx:
                    frameElement.guiItem.setState(int(enable))

        self.selectCurrentQuest()
        return

    def removeQuest(self, quest):
        if quest not in self.quests:
            return
        questIdx = self.quests.index(quest)
        del self.quests[questIdx]
        (listGroupElement, questIdx, buttonName, questScrollWindowElement) = self.getRelevantQuestGroup(quest)
        if listGroupElement:
            buttonElements = self.getElementsByNames([buttonName])
            for buttonElement in buttonElements:
                if buttonElement['extraArgs'][0] >= questIdx:
                    buttonElement['extraArgs'] = [
                     buttonElement['extraArgs'][0] - 1]

            elementToRemove = listGroupElement.elements[questIdx]
            for removeElement in elementToRemove.getAllElements() + [elementToRemove]:
                self.removeElement(removeElement)

            listGroupElement.removeElement(elementToRemove)
            questScrollWindowElement.scrolledFrame.updateCanvasSize(listGroupElement.getDimensions())
            questScrollWindowElement.update()
        if self.quest == quest:
            self.setQuestContent(None)
            self.disableQuestLogSpecialButtons()
            self.quest = None
        self.initRepeatableAndNormalLists()
        return

    def selectCurrentQuest(self):
        if not self.quest:
            return
        (listGroupElement, questIdx, buttonName, questScrollWindowElement) = self.getRelevantQuestGroup(self.quest)
        if listGroupElement:
            buttonElements = self.getElementsByNames([buttonName])
            frameElements = self.getElementsByNames([buttonName + '_frame'])
            for (buttonElement, frameElement) in zip(buttonElements, frameElements):
                if buttonElement['extraArgs'][0] == questIdx:
                    buttonElement.text_OldfgNoMO = buttonElement.text_fgNoMO
                    buttonElement.text_OldfgMO = buttonElement.text_fgMO
                    buttonElement.text_fgNoMO = self.selectionColor
                    buttonElement['text_fg'] = self.selectionColor
                    buttonElement.text_fgMO = self.selectionColorMO
                    if self.trackQuestButton:
                        if frameElement.guiItem.getState() == 1:
                            self.trackQuestButton['text'] = TextCatalog.getClienttext('questDialogButtonUntrackQuest')
                            self.__requestTrack = False
                        else:
                            self.trackQuestButton['text'] = TextCatalog.getClienttext('questDialogButtonTrackQuest')
                            self.__requestTrack = True

        if self.trackQuestButton:
            self.trackQuestButton['state'] = DGG.NORMAL
        if self.lookForPlayersButton:
            self.lookForPlayersButton['state'] = DGG.NORMAL
        messenger.send('setLastViewedQuest', [self.quest.questID])
        return

    def deselectCurrentQuest(self):
        if not self.quest:
            return
        (listGroupElement, questIdx, buttonName, questScrollWindowElement) = self.getRelevantQuestGroup(self.quest)
        if listGroupElement:
            buttonElements = self.getElementsByNames([buttonName])
            for buttonElement in buttonElements:
                if buttonElement['extraArgs'][0] == questIdx:
                    buttonElement.text_fgNoMO = buttonElement.text_OldfgNoMO
                    buttonElement.text_fgMO = buttonElement.text_OldfgMO
                    buttonElement['text_fg'] = buttonElement.text_fgNoMO

        messenger.send('setLastViewedQuest', [None])
        return

    def questChooserClickHandler(self, idx):
        self.deselectCurrentQuest()
        self.setQuestContent(self.normalQuests[idx])
        self.selectCurrentQuest()
        return

    def repeatableQuestChooserClickHandler(self, idx):
        self.deselectCurrentQuest()
        self.setQuestContent(self.repeatableQuests[idx])
        self.selectCurrentQuest()
        return

    def cancelClickHandler(self):
        if self.quest:
            MessageOut(cancelQuestMsg, self.quest.questID)
        return

    def okClickHandler(self):
        self._doneCallback(self.quest)
        return

    def trackQuestClickHandler(self):
        if self.quest:
            if self.__requestTrack:
                MessageOut(requestTrackedQuestMsg, QuestID(self.quest.questID))
            else:
                MessageOut(requestTrackedQuestMsg, QuestID(0))
        return

    def lookingForPlayersClickHandler(self):
        messenger.send('lookForPlayerForQuest', [self.quest.stableID])
        return

    def closeButtonClickHandler(self):
        sm = ServiceManager.getSingleton()
        if sm:
            sm.dispatch('toggleQuestLog')
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\LookingForPlayersDialog.pyo
# Compiled at: 2009-12-01 03:22:27
import logging
from functools import cmp_to_key
from math import ceil
from panda3d.core import Vec3, Vec4, NodePath
import direct.gui.DirectGuiGlobals as DGG
from proto.framework.pcast import cast
from proto.framework.IndentedFileParser import parse, buildChildLists, ParserNode
from proto.framework.Configurable import Configurable
from proto.framework.TextCatalog import TextCatalog
from proto.framework.IndentedFileParser import parse, buildChildLists, copyNodeList, ParserNode
from client.libs.Quest import Quest
from client.libs.network.Message import MessageOut
from client.libs.network.Protocol import lookingForPlayersMsg, whoIsLookingMsg, invitePlayerToGroupMsg
from client.libs.network.ProtocolDatatypes import String, ObjectID, Byte, Int, StableID
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.CreateScrollableListMixin import CreateScrollableListMixin
from client.libs.gui.DuplicateGuiElementsMixin import DuplicateGuiElementsMixin
from client.libs.gui.gamegui.DialogFactory import DialogFactory
from client.libs.gui.gamegui.GameGUI import GameGUI
from client.libs.PlayerCharacterRegistry import getOwnPlayerID
import client.libs.globalObjects as globalObjects

class PlayerStruct:

    def __init__(self, objectID, playerName, skillLevel, targetOrQuestName, comment):
        self.objectID = objectID
        self.playerName = playerName.utf8Str
        self.skillLevel = skillLevel
        self.targetOrQuestName = targetOrQuestName
        self.comment = comment.utf8Str
        return

    def getObjectID(self):
        return self.objectID

    def getName(self):
        return self.playerName.title()


class LookingForPlayersDialog(GuiBuilder, Configurable, CreateScrollableListMixin, DuplicateGuiElementsMixin):
    RESET = 0
    QUEST = 1
    TARGET = 2
    WHOIS = 0
    SEARCH = 1

    def __init__(self, configPath, getQuestsCallBack):
        GuiBuilder.__init__(self)
        self.getQuestsCallBack = getQuestsCallBack
        self.selectableQuests = []
        self.selectableSectors = []
        self.selectableTargets = []
        self.windowLayout = None
        self.gamegui = GameGUI.getSingleton()
        self.playerElements = {}
        self.templateNodes = None
        self.templateNodes2 = None
        self.selectedColor = Vec4(1, 1, 1, 1)
        self.unselectedColor = Vec4(1, 1, 1, 1)
        self.numberOfEntriesPerPage = 5
        self.playersList = [[], []]
        self.playersDict = [{}, {}]
        self.selectedPlayer = [
         None, None]
        self.currentPage = [0, 0]
        self.openTab = LookingForPlayersDialog.WHOIS
        self.__questionToTabMapping = {lookingForPlayersMsg: (LookingForPlayersDialog.SEARCH), whoIsLookingMsg: (LookingForPlayersDialog.WHOIS)}
        self.sortBy = None
        self.sortOrder = None
        Configurable.__init__(self, configPath)
        self.initialize()
        nodes = self.readNodes(self.windowLayout)
        nodes = self.modifyNodes(nodes)
        nodes = buildChildLists(nodes)
        self.buildGuiElementsFromChildList(nodes, self.getConstants())
        self.toggleButtons()
        self.stash()
        self.enableElementsLogic()
        return

    def stash(self):
        commentInputField = self.getElementByName('commentName')
        if commentInputField:
            commentInputField['focus'] = False
        GuiBuilder.stash(self)
        return

    def destroy(self):
        self.templateNodes = None
        self.templateNodes2 = None
        self.selectableQuests = []
        self.selectableSectors = []
        self.selectableTargets = []
        self.playerElements = {}
        self.playersList = [[], []]
        self.playersDict = [{}, {}]
        self.selectedPlayer = [
         None, None]
        self.currentPage = [0, 0]
        GuiBuilder.destroy(self)
        return

    def getExcludeElements(self):
        excludes = []
        return excludes

    def getConstants(self):
        return {}

    def modifyNodes(self, nodes):
        nodes = DuplicateGuiElementsMixin.modifyNodes(self, nodes)
        (templateIdxStart, self.templateNodes) = self.extractTemplate(nodes, 'playerTemplate')
        if self.templateNodes:
            self.templateNodes[0].parent = None
        (templateIdxStart, self.templateNodes2) = self.extractTemplate(nodes, 'playerTemplate2')
        if self.templateNodes2:
            self.templateNodes2[0].parent = None
        return nodes

    def createScrollElements(self, scrolledFrameSize):
        scrollElements = []
        self.playerElements = {}
        ownPlayerID = getOwnPlayerID()
        if self.playersList[self.openTab]:
            currentOffset = self.currentPage[self.openTab] * self.numberOfEntriesPerPage
            for player in self.playersList[self.openTab][currentOffset:currentOffset + self.numberOfEntriesPerPage]:
                constants = {}
                constants['$playerName'] = player.playerName.title()
                constants['$playerLevel'] = TextCatalog.getClienttext('lookingForPlayersSkillLevelDescription', level=player.skillLevel)
                constants['$playerQuestTarget'] = player.targetOrQuestName
                constants['$playerComment'] = player.comment
                constants['$objectID'] = player.objectID
                if player.targetOrQuestName is None:
                    templateNodes = self.templateNodes2
                    templateName = 'playerTemplate2'
                else:
                    templateNodes = self.templateNodes
                    templateName = 'playerTemplate'
                guiBuilder = GuiBuilder()
                copyNodes = copyNodeList(templateNodes)
                for node in copyNodes:
                    nodeName = node.args.get('name', None)
                    if nodeName:
                        if nodeName == templateName:
                            if player.objectID != ownPlayerID:
                                node.args['fill_holder'] = self
                            if player.objectID == self.selectedPlayer[self.openTab]:
                                node.args['fill_colorScale'] = self.selectedColor
                            else:
                                node.args['fill_colorScale'] = self.unselectedColor

                guiBuilder.buildGuiElementsFromChildList(copyNodes, constants)
                guiBuilder.setupTooltips(self.getRootElements()[0])
                self.playersDict[self.openTab][player.objectID] = player
                scrollElements.extend(guiBuilder.getRootElements())
                elem = guiBuilder.getElementsByNames([templateName])
                if elem:
                    self.playerElements[player.objectID] = elem[0]

        return scrollElements

    def preselectQuest(self, questStableID):
        tabGroup = self.getElementByName('tabGroup')
        if tabGroup:
            tabGroup.tabSelected(LookingForPlayersDialog.SEARCH)
        categoryDropDown = self.getElementByName('categoryDropDown')
        if categoryDropDown:
            categoryDropDown.optionButtonClickHandler(LookingForPlayersDialog.QUEST, doCallback=False)
        self.categoryDropDownOptionSelectHandler(LookingForPlayersDialog.QUEST, None, overridePreselectedStableID=questStableID)
        commentInputField = self.getElementByName('commentName')
        if commentInputField:
            commentInputField['focus'] = True
        return

    def reloadDropDowns(self):
        categoryDropDown = self.getElementByName('categoryDropDown')
        if categoryDropDown:
            categoryDropDown.optionButtonClickHandler(categoryDropDown.getSelectedOption())
        self.__closeContentDropDowns()
        return

    def update(self, playersList, questionMsg):
        tabToUse = self.__questionToTabMapping[questionMsg.getID()]
        self.playersList[tabToUse] = playersList
        if questionMsg.getID() == whoIsLookingMsg:
            self.__sortPlayers(tabToUse, self.sortBy, self.sortOrder)
        self.__createPlayersDict()
        self.currentPage[tabToUse] = 0
        self.selectedPlayer[tabToUse] = None
        self.updateScrollList()
        return

    def __sortPlayers(self, tabToUse, sortBy, sortOrder):
        if sortBy is None or sortOrder is None:
            logging.warning('Invalid sort criteria in LookingForPlayersDialog.__sortPlayers')
            return
        self.playersList[tabToUse].sort(key=cmp_to_key(self.__selectCmp(sortBy)), reverse=1 == sortOrder)
        return

    def __selectCmp(self, sortBy):
        if 0 == sortBy:
            return (lambda l, r: (l.playerName > r.playerName) - (l.playerName < r.playerName))
        elif 1 == sortBy:
            return (lambda l, r: (l.skillLevel > r.skillLevel) - (l.skillLevel < r.skillLevel))
        else:
            return (lambda l, r: (l.targetOrQuestName > r.targetOrQuestName) - (l.targetOrQuestName < r.targetOrQuestName))
        return

    def __createPlayersDict(self):
        self.playersDict[self.openTab] = {}
        for player in self.playersList[self.openTab]:
            self.playersDict[self.openTab][player.objectID] = player

        return

    def selectFriend(self, objectID):
        elem = self.playerElements.get(objectID, None)
        if elem is not None:
            elem.fill.setColorScale(self.selectedColor)
        return

    def deselectFriend(self, objectID):
        elem = self.playerElements.get(objectID, None)
        if elem is not None:
            elem.fill.setColorScale(self.unselectedColor)
        return

    def toggleButtons(self):
        self.enableElements(['invitePlayer', 'whisperPlayer'], self.selectedPlayer[self.openTab] is not None)
        self.enableElement('scrollUpButton', self.currentPage[self.openTab] > 0)
        self.enableElement('scrollDownButton', (self.currentPage[self.openTab] + 1) * self.numberOfEntriesPerPage < len(self.playersList[self.openTab]))
        return

    def __getOptionSelected(self, dropDownName):
        ret = 0
        elem = self.getElementByName(dropDownName)
        if elem:
            ret = elem.getSelectedOption()
        return ret

    def __getTextSelected(self, dropDownName):
        ret = ''
        elem = self.getElementByName(dropDownName)
        if elem:
            ret = elem.getSelectedText()
        return ret

    def enableElementsLogic(self):
        self.__closeContentDropDowns()
        self.enableElements([1, 2, 3, 4, 5], False)
        category = self.__getOptionSelected('categoryDropDown')
        if category == LookingForPlayersDialog.QUEST:
            self.enableElements(['commentName', 'contentDropDown'], True)
            if self.__getTextSelected('contentDropDown'):
                self.enableElements(['buttonStop', 'buttonStart'], True)
        if category == LookingForPlayersDialog.TARGET:
            self.enableElements([3, 1, 2, 4, 5], True)
            if self.__getTextSelected('contentDropDown'):
                self.enableElement('content2DropDown', True)
                if self.__getTextSelected('content2DropDown'):
                    self.enableElements(['buttonStop', 'buttonStart'], True)
        return

    def enableElements(self, elementNames, enable):
        for elementName in elementNames:
            self.enableElement(elementName, enable)

        return

    def enableElement(self, elementName, enable):
        elem = self.getElementByName(elementName)
        if elem:
            if enable:
                elem.enable()
            else:
                elem.disable()
        return

    def setOptions(self, elementName, options, selectIndex):
        elem = self.getElementByName(elementName)
        if elem:
            elem.setOptions(options, doCallback=True, selectIndex=selectIndex)
        return

    def setLabelText(self, labelName, text):
        elem = self.getElementByName(labelName)
        if elem:
            elem['text'] = text
        return

    def getSelectedPlayerStruct(self):
        return self.getPlayerStruct(self.selectedPlayer[self.openTab])

    def getPlayerStruct(self, objectID):
        return self.playersDict[self.openTab].get(objectID, None)

    def updatePageLabel(self):
        pageLabel = self.getElementByName('pageLabel')
        if pageLabel is not None:
            pages = int(ceil(float(len(self.playersList[self.openTab])) / float(self.numberOfEntriesPerPage)))
            if pages > 0:
                pageLabel['text'] = TextCatalog.getClienttext('lookingForPlayersPage', page=self.currentPage[self.openTab] + 1, pages=pages)
            else:
                pageLabel['text'] = ''
        return

    def changeTab(self, idx):
        self.openTab = idx
        self.updateScrollList()
        return

    def updateScrollList(self):
        CreateScrollableListMixin.createScrollableList(self, 'playersListScrolledWindow', 'playerGroup')
        self.toggleButtons()
        self.updatePageLabel()
        return

    def closeButtonClickHandler(self):
        self.stash()
        return

    def invitePlayerClickHandler(self):
        if self.selectedPlayer[self.openTab] is not None:
            MessageOut(invitePlayerToGroupMsg, self.selectedPlayer[self.openTab])
        return

    def whisperPlayerClickHandler(self):
        whisperPlayer = self.getSelectedPlayerStruct()
        if whisperPlayer is not None:
            messenger.send('start-whisper', [whisperPlayer])
        return

    def buttonStopClickHandler(self):
        elem = self.getElementByName('categoryDropDown')
        if elem:
            elem.optionButtonClickHandler(0)
        messenger.send('setLookingForPlayersQueryActive', [False])
        return

    def buttonStartClickHandler(self):
        category = self.__getOptionSelected('categoryDropDown')
        stableID = 0
        comment = ''
        labelText = ''
        if category == LookingForPlayersDialog.QUEST:
            elem = self.getElementByName('contentDropDown')
            if elem:
                selectedQuest = elem.getSelectedOption()
                if selectedQuest < len(self.selectableQuests):
                    stableID = self.selectableQuests[selectedQuest]
                labelText = TextCatalog.getClienttext('lookingForPlayersPlayersLookingQuest', quest=elem.getSelectedText())
        if category == LookingForPlayersDialog.TARGET:
            elem = self.getElementByName('content2DropDown')
            if elem:
                selectedTarget = elem.getSelectedOption()
                if selectedTarget < len(self.selectableTargets):
                    stableID = self.selectableTargets[selectedTarget][0]
                labelText = TextCatalog.getClienttext('lookingForPlayersPlayersLookingTarget', target=elem.getSelectedText())
        elem = self.getElementByName('commentName')
        if elem:
            comment = elem.get()
        self.sortBy = None
        self.sortOrder = None
        MessageOut(lookingForPlayersMsg, Byte(category), StableID(stableID), String(comment))
        self.setLabelText('listHeading', labelText)
        messenger.send('setLookingForPlayersQueryActive', [True])
        return

    def buttonLookingClickHandler(self):
        filterMode = self.__getOptionSelected('filterDropDown')
        self.sortBy = self.__getOptionSelected('sortByDropDown')
        self.sortOrder = self.__getOptionSelected('sortOrderDropDown')
        MessageOut(whoIsLookingMsg, Byte(filterMode))
        self.setLabelText('listHeading', '')
        return

    def playerElementReleaseHandler(self, objectID, mousewatcher):
        self.deselectFriend(self.selectedPlayer[self.openTab])
        self.selectedPlayer[self.openTab] = objectID
        self.selectFriend(self.selectedPlayer[self.openTab])
        self.toggleButtons()
        return

    def __closeContentDropDowns(self):
        contentDropDowns = ['contentDropDown', 'content2DropDown']
        for elementName in contentDropDowns:
            elem = self.getElementByName(elementName)
            if elem:
                elem.hideOptions()

        return

    def categoryDropDownOptionSelectHandler(self, newIndex, element, overridePreselectedStableID=None):
        self.__closeContentDropDowns()
        contentDropDowns = ['contentDropDown', 'content2DropDown']
        if newIndex == LookingForPlayersDialog.RESET:
            for elementName in contentDropDowns:
                elem = self.getElementByName(elementName)
                if elem:
                    elem.setOptions([])

            MessageOut(lookingForPlayersMsg, Byte(0), StableID(0), String(''))
            self.setLabelText('listHeading', '')
        if newIndex == LookingForPlayersDialog.QUEST:
            self.selectableQuests = []
            questNames = []
            (quests, currentlyTrackedStableID) = self.getQuestsCallBack()
            if overridePreselectedStableID is not None:
                currentlyTrackedStableID = overridePreselectedStableID
            preselect = 0
            for (stableID, quest) in quests:
                if currentlyTrackedStableID == stableID:
                    preselect = len(self.selectableQuests)
                self.selectableQuests.append(stableID)
                questNames.append({'text': (quest.getTitle())})

            self.setOptions('contentDropDown', questNames, preselect)
            self.setOptions('content2DropDown', [], 0)
        if newIndex == LookingForPlayersDialog.TARGET:
            if globalObjects.sectorRegistry:
                self.selectableSectors = globalObjects.sectorRegistry.getOuterSectorIDsWithNameSorted()
                outerSectorNames = [sectorID for (sectorID, sectorName) in self.selectableSectors]
                sectorToSelect = globalObjects.sectorRegistry.getOuterSectorIDToSelect()
                idxToSelect = 0
                for i in range(len(self.selectableSectors)):
                    if self.selectableSectors[i][0] == sectorToSelect:
                        idxToSelect = i

                self.setOptions('contentDropDown', outerSectorNames, idxToSelect)
        self.enableElementsLogic()
        return

    def contentDropDownOptionSelectHandler(self, newIndex, element):
        if self.__getOptionSelected('categoryDropDown') == LookingForPlayersDialog.TARGET:
            if globalObjects.sectorRegistry:
                if newIndex < len(self.selectableSectors):
                    sectorToSelect = self.selectableSectors[newIndex][0]
                    self.selectableTargets = globalObjects.sectorRegistry.getTargetsForOuterSectorSorted(sectorToSelect)
                    targetNames = [targetID for (targetID, targetName) in self.selectableTargets]
                    self.setOptions('content2DropDown', targetNames, 0)
        return

    def scrollDownButtonClickHandler(self):
        self.currentPage[self.openTab] += 1
        self.updateScrollList()
        return

    def scrollUpButtonClickHandler(self):
        self.currentPage[self.openTab] -= 1
        self.updateScrollList()
        return

    def tabGroupClickHandler(self, oldSelectedIdx, newSelectedIdx):
        self.__closeContentDropDowns()
        if newSelectedIdx != self.openTab:
            self.changeTab(newSelectedIdx)
        return

    def setWindowLayout(self, configPath):
        self.windowLayout = configPath
        return

    def setSelectedColor(self, color):
        self.selectedColor = color
        return

    def setUnselectedColor(self, color):
        self.unselectedColor = color
        return

    def setNumberOfEntriesPerPage(self, data):
        self.numberOfEntriesPerPage = data
        return


# return  # was bare module-level return

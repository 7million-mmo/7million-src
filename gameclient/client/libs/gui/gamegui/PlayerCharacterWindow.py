# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\PlayerCharacterWindow.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from os.path import dirname
from panda3d.core import Vec3, Vec4
from proto.framework.TextCatalog import TextCatalog
from proto.framework.Service import Service, Command, handle
from proto.framework.IndentedFileParser import parse, buildChildLists, copyNodeList, ParserNode
from proto.engine.Font import Font
from proto.gui.Frame import Frame
from proto.gui.OrderedGeom import OrderedGeom
from proto.gui.Draggable import Draggable
from client.libs.utilities import firstCharacterToLowercase
from client.libs.network.Protocol import factionIDToString, SI_Head, SI_Accessory1, SI_Accessory2, BI_InspectBag, queryDynamicObjectPropertiesMsg, dynamicObjectProperties_characterItemsVal
from client.libs.network.Protocol import FT_PIRATES
from client.libs.network.Protocol import migameStringToCode
from client.libs.network.ProtocolDatatypes import Bitfield
from client.libs.network.Message import MessageOut
from client.libs.Item import ClothItem
from client.libs.PlayerCharacterFactory import PlayerCharacterFactory
from client.libs.PlayerCharacterRegistry import getOwnPlayer
import client.libs.globalObjects as globalObjects
from client.libs.MiniGames import MiniGames
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.gamegui.ItemSlot import ItemSlot
from client.libs.gui.ProgressBarWidget import ProgressBarWidget
from client.libs.gui.gamegui.NonPlayerCharacterWindow import NonPlayerCharacterWindow
from client.libs.gui.CreateScrollableListMixin import CreateScrollableListMixin
from client.libs.gui.gamegui.FactionReputationColors import getReputationColor
from client.libs.gui.dialogs.RepositionsDressingRoomMixin import RepositionsDressingRoomMixin

class PlayerCharacterWindow(NonPlayerCharacterWindow, Service, CreateScrollableListMixin, RepositionsDressingRoomMixin):

    def __init__(self, configPath, character, bagID=BI_InspectBag):
        self.iconManager = globalObjects.getIconResourceManager()
        self.defaultIconManager = globalObjects.getDefaultIconsResourceManager()
        CreateScrollableListMixin.__init__(self)
        self.loadFactionLogosData({})
        self.loadFactionBackgroundsData({})
        self.reputationTemplateNodes = None
        self.itemSlots = []
        self.bagID = bagID
        self.__withinMiniGameTexts = {}
        NonPlayerCharacterWindow.__init__(self, configPath, character)
        self._prepareItemSlots()
        Service.__init__(self, self.__class__.__name__)
        self.addCommand(Command('item-update', self.itemUpdate))
        self.addCommand(Command('playerEquipChanged', self._characterEquipmentChanged))
        self.activate()
        self._updatePersonalScore(character)
        return

    def activate(self):
        Service.activate(self)
        return

    def deactivate(self):
        Service.deactivate(self)
        return

    def destroy(self):
        NonPlayerCharacterWindow.destroy(self)
        Service.destroy(self)
        self.itemSlots = []
        return

    def stash(self):
        self.undockDressingRoom()
        NonPlayerCharacterWindow.stash(self)
        return

    def unstash(self):
        self.dockDressingRoom()
        NonPlayerCharacterWindow.unstash(self)
        return

    def getExcludeElements(self):
        return [
         'skillBar', 'titleChooser']

    def modifyNodes(self, nodes):
        nodes = NonPlayerCharacterWindow.modifyNodes(self, nodes)
        (reputationTemplateIdxStart, self.reputationTemplateNodes) = self.extractTemplate(nodes, 'reputationTTFrame')
        if self.reputationTemplateNodes:
            self.reputationTemplateNodes[0].parent = None
        (templateIdxStart, templateNodes) = self.extractTemplate(nodes, 'miniGameTTFrame')
        if templateIdxStart >= 0:
            minigames = MiniGames.getSingleton()
            minigameTypes = self.__getMinigameTypes()
            insertIndex = templateIdxStart
            if minigameTypes:
                for minigameType in minigameTypes:
                    for (idx, templateNode) in enumerate(templateNodes):
                        node = ParserNode(templateNode)
                        nodeName = node.args.get('name', None)
                        if nodeName and nodeName == 'miniGameFrame':
                            node.args['geom'] = dirname(node.args['geom']) + '/BGbar_' + minigames.getMinigameName(minigameType) + '.ini'
                            node.args['extraArg'] = minigameType
                        elif nodeName and nodeName == 'game':
                            iconIniFileName = dirname(node.args['geom'][0]) + '/Icon' + minigames.getMinigameName(minigameType) + '.ini'
                            node.args['geom'] = tuple([iconIniFileName] + list(node.args['geom'][1:]))
                        elif nodeName and nodeName == 'gameText':
                            node.args['textID'] = firstCharacterToLowercase(minigames.getMinigameName(minigameType) + 'Name')
                        elif nodeName and nodeName == 'gameTime':
                            node.args['name'] = 'gameTime_' + str(minigameType)
                        elif nodeName and nodeName == 'gameScore':
                            node.args['name'] = 'gameScore_' + str(minigameType)
                        elif nodeName and nodeName == 'miniGameTTFrame':
                            node.args['tooltipTextID'] = 'tooltipCharacterWindowScores' + str(minigames.getMinigameName(minigameType))
                        if node.parent:
                            if node.parent in templateNodes:
                                parentIndex = templateNodes.index(node.parent)
                                node.parent = nodes[insertIndex + parentIndex - idx]
                        nodes.insert(insertIndex, node)
                        insertIndex = insertIndex + 1

            else:
                logging.error('MiniGames not initalized correctly')
        else:
            logging.error("PlayerCharacterWindow modifyNodes 'miniGameGroup' not found in layout ini file")
        self._modifyItemSlotNodes(nodes)
        return nodes

    def __getMinigameTypes(self):
        minigames = MiniGames.getSingleton()
        minigameTypes = None
        if minigames is not None:
            minigameTypes = minigames.getMinigamesOrder()
        return minigameTypes

    def _modifyItemSlotNodes(self, nodes):
        templateIdxStart = self.findNodeWithName('itemSlotGroup', nodes)
        if templateIdxStart > 0:
            templateIdxEnd = self._getLastChildNode(nodes, templateIdxStart)
            for idx in range(templateIdxStart, templateIdxEnd):
                if nodes[idx].type == 'ItemSlot':
                    if self.bagID is not None:
                        nodes[idx].args['bagID'] = self.bagID
                    if self.itemEnableDragNDrop is not None:
                        nodes[idx].args['enableDragNDrop'] = self.itemEnableDragNDrop

        return

    def getConstants(self):
        constants = {}
        constants.update(migameStringToCode)
        return constants

    def update(self, character):
        self._queryForCharacterEquipment(character)
        NonPlayerCharacterWindow.update(self, character)
        self._updateSkillLevel()
        self._updateSocialReputation()
        self._updateFactionReputation()
        self._updatePersonalScore(character)
        return

    def _queryForCharacterEquipment(self, character):
        if character and character != getOwnPlayer():
            for itemSlot in self.itemSlots:
                self.updateItemSlot(itemSlot.slotID, None, None)

            MessageOut(queryDynamicObjectPropertiesMsg, character.getObjectID(), Bitfield(dynamicObjectProperties_characterItemsVal))
        return

    @handle('playerEquipChanged')
    def _characterEquipmentChanged(self, character):
        if character == self.character:
            self._queryForCharacterEquipment(character)
            if character != getOwnPlayer():
                self._updateCharacterFrame()
        return

    def _updateSkillLevel(self):
        skillLabel = self.getElementByName('skillLabel')
        if skillLabel:
            if self.character is not None:
                skillLevel = '%s' % self.character.getSkillLevel()
            else:
                skillLevel = '0'
            skillLabel.trimText(TextCatalog.getClienttext('characterWindowSkillLevel', skill=skillLevel))
        return

    def updateSkill(self):
        self._updateSkillLevel()
        return

    @handle('updateHeartStarButtons')
    def _updateSocialReputation(self):
        if self.character is not None:
            for (elementName, resourceName, rank) in [('popLabel', 'Popularity', self.character.getPopularityRank()), ('coolLabel', 'Coolness', self.character.getCoolnessRank()), ('duelLabel', 'Duellist', self.character.getDuellistRank()), ('leaderLabel', 'Leadership', self.character.getLeadershipRank())]:
                element = self.getElementByName(elementName)
                if element:
                    element.trimText(TextCatalog.getClienttext('characterWindow%s' % resourceName))
                element = self.getElementByName(elementName + 'Rank')
                if element:
                    element.trimText(TextCatalog.getClienttext('characterWindow%sRank%s' % (resourceName, rank)))

            for (elementName, rank) in [('popIcon', self.character.getPopularityRank()), ('coolIcon', self.character.getCoolnessRank()), ('duelIcon', self.character.getDuellistRank()), ('leaderIcon', self.character.getLeadershipRank())]:
                element = self.getElementByName(elementName)
                if element:
                    element.update(rank)

            for (elementName, progress) in [('popProgress', self.character.getPopularityProgress()), ('coolProgress', self.character.getCoolnessProgress()), ('duelProgress', self.character.getDuellistProgress()), ('leaderProgress', self.character.getLeadershipProgress())]:
                element = self.getElementByName(elementName)
                if element:
                    element.update(progress)

            gotStarElement = self.getElementByName('gotStar')
            gotStarCheckButtonElement = self.getElementByName('gotStarCheckButton')
            gotStarCheckButtonCheckedElement = self.getElementByName('gotStarCheckButtonChecked')
            if gotStarElement and gotStarCheckButtonElement and gotStarCheckButtonCheckedElement:
                if self.character == getOwnPlayer():
                    gotStarElement.hide()
                    gotStarCheckButtonElement.hide()
                    gotStarCheckButtonCheckedElement.hide()
                else:
                    gotStarElement.show()
                    gotStarCheckButtonElement.show()
                    gotStarCheckButtonCheckedElement.show()
                    if self.character.getGotStarFromPlayer():
                        gotStarElement.trimText(TextCatalog.getClienttext('gotStar'))
                        gotStarCheckButtonCheckedElement.show()
                        gotStarCheckButtonElement.hide()
                    else:
                        gotStarElement.trimText(TextCatalog.getClienttext('giveStar'))
                        gotStarCheckButtonElement.show()
                        gotStarCheckButtonCheckedElement.hide()
                    gotStarButtonsVerticalGroup = self.getElementByName('gotStarButtonsVerticalGroup')
                    gotStarButtonsVerticalGroup.update()
        return

    def gotStarCheckButtonClickHandler(self):
        messenger.send('giveStar')
        return

    def gotStarCheckButtonCheckedClickHandler(self):
        messenger.send('revokeStar')
        return

    def _updateFactionReputation(self):
        CreateScrollableListMixin.createScrollableList(self, 'factionReputationScrollWindow', 'reputationVGroup')
        return

    def __factionCmp(self, x, y):
        (xFaction, xRank, xProgress) = x
        (yFaction, yRank, yProgress) = y
        return xFaction - yFaction

    def createScrollElements(self, scrolledFrameSize):
        factionReputations = []
        if self.character is not None:
            reputationList = self.character.getFactionReputationList()
            if reputationList:
                import functools
                reputationList.sort(key=functools.cmp_to_key(self.__factionCmp))
                for (faction, rank, progress) in reputationList:
                    displayFaction = True
                    if faction == FT_PIRATES:
                        displayFaction = rank > 1 or rank == 1 and progress.current > 0
                    if displayFaction:
                        faction = factionIDToString.get(faction, '')
                        constants = {}
                        constants['$labelText'] = TextCatalog.getClienttext('characterWindowFactionReputation', faction=TextCatalog.getClienttext('characterWindowFaction%s' % faction), reputation=TextCatalog.getClienttext('characterWindowReputation%s' % rank))
                        constants['$factionLogoIni'] = self.factionLogos.get(faction, None)
                        guiBuilder = GuiBuilder()
                        copyNodes = copyNodeList(self.reputationTemplateNodes)
                        for node in copyNodes:
                            nodeName = node.args.get('name', None)
                            if nodeName and nodeName == 'reputationLogo':
                                node.args['geom'] = self.factionLogos.get(faction, None)
                            if nodeName and nodeName == 'reputationFrame':
                                node.args['geom'] = self.factionBackgrounds.get(faction, None)
                            if nodeName and nodeName == 'reputationTTFrame':
                                node.args['tooltipTextID'] = 'tooltipCharacterWindowReputation' + faction.title()

                        guiBuilder.buildGuiElementsFromChildList(copyNodes, constants)
                        guiBuilder.setupTooltips(self.getRootElements()[0])
                        if progress:
                            progressBar = guiBuilder.getElementByName('reputationProgress')
                            if progressBar:
                                progressBar.update(progress)
                                progressBar.setProgressBarColor(getReputationColor(rank))
                        factionReputations.extend(guiBuilder.getRootElements())

        return factionReputations

    def _prepareItemSlots(self):
        for itemSlot in self._getElementsByPrefix('itemSlot', 10):
            self.itemSlots.append(itemSlot)
            itemSlot.setAllowedSlots(Bitfield(0))
            itemSlot.allowedSlots.setBit(int(itemSlot.slotID))
            itemSlot.addAcceptedItemType(ClothItem)
            itemSlot.DroppingDelegate = self
            item = None
            if self.character:
                if globalObjects.itemFactory is not None:
                    item = globalObjects.itemFactory.getItem(self.bagID, itemSlot.slotID)
                else:
                    logging.warning("Tried to access the itemFactory, but it's not registred yet as a globalObject")
                self.updateItemSlot(itemSlot.slotID, None, item)

        return

    @handle('item-update')
    def itemUpdate(self, bagID, slotID, oldItem, newItem):
        if bagID == self.bagID and slotID >= SI_Head and slotID <= SI_Accessory2:
            self.updateItemSlot(slotID, oldItem, newItem)
            self._dressUndressOnUpdate(oldItem, newItem)
        return

    def updateItemSlot(self, slotIndex, oldItem, newItem):
        if slotIndex >= 0 and slotIndex < len(self.itemSlots):
            icon = None
            if newItem is not None:
                icon = self.iconManager.getIcon(newItem.iconID)
            self.itemSlots[slotIndex].setIcon(icon)
            self.itemSlots[slotIndex].setIconState(ItemSlot.Normal)
            self.itemSlots[slotIndex].update()
        else:
            logging.warning('tried to update an invalid item slot index')
        return

    @handle('playerPersonalScoreChanged')
    def _updatePersonalScore(self, character):
        if character == self.character:
            minigameTypes = self.__getMinigameTypes()
            if minigameTypes:
                for minigameType in minigameTypes:
                    self.__updateMiniGameText(minigameType)

        return

    def _dressUndressOnUpdate(self, oldItem, newItem):
        return

    def __updateMiniGameText(self, minigameType):
        textID = 'characterWindowMiniGameNoTime'
        params = {'elo': ''}
        if self.character is not None:
            personalScores = self.character.getPersonalScore()
            if personalScores:
                personalScore = personalScores.get(minigameType, None)
                if personalScore:
                    if personalScore.haveGamesBeingPlayed():
                        if self.__withinMiniGameTexts.get(minigameType, False):
                            textID = 'characterWindowMiniGameWonLost'
                        else:
                            textID = 'characterWindowMiniGameTime'
                        params = personalScore.getAsParams()
        gameTimeElement = self.getElementByName('gameTime_' + str(minigameType))
        if gameTimeElement:
            gameTimeElement.textID = textID
            gameTimeElement.updateTextParams(**params)
        gameScoreElement = self.getElementByName('gameScore_' + str(minigameType))
        if gameScoreElement:
            gameScoreElement.updateTextParams(**params)
        return

    def miniGameFrameWithinHandler(self, minigameType, mouseWatcher):
        self.__withinMiniGameTexts[minigameType] = True
        self.__updateMiniGameText(minigameType)
        return

    def miniGameFrameWithoutHandler(self, minigameType, mouseWatcher):
        self.__withinMiniGameTexts[minigameType] = False
        self.__updateMiniGameText(minigameType)
        return

    def loadFactionLogosData(self, data):
        self.factionLogos = {}
        for (key, value) in list(data.items()):
            self.factionLogos[key] = value

        return

    def loadFactionBackgroundsData(self, data):
        self.factionBackgrounds = {}
        for (key, value) in list(data.items()):
            self.factionBackgrounds[key] = value

        return


# return  # was bare module-level return

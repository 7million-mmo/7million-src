# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\GameGUI.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from direct.gui.DirectGui import *
from direct.gui.OnscreenText import OnscreenText
from panda3d.core import Vec3, Vec4, NodePath
import direct.gui.DirectGuiGlobals as DGG
from proto.framework.Singleton import Singleton
from proto.framework.Configurable import Configurable
from proto.framework.Service import Service, Command, handle
from proto.framework.TextCatalog import TextCatalog
from proto.engine.TextureModel import TextureModel
from proto.engine.MouseCursor import MouseCursor
from proto.engine.BlobShadow import BlobShadow
from proto.engine.CameraManager import CameraManager
from proto.engine.SoundSource import SoundSource
from proto.gui.DragNDropManager import DragNDropManager
from proto.gui.HorizontalGroup import HorizontalGroup
from proto.gui.VerticalGroup import VerticalGroup
from proto.gui.Window import Window
from proto.gui.Label import Label
from client.libs.network.Protocol import invitePlayerToGroupMsg, leaveGroupMsg, kickPlayerFromGroupMsg, takeLootMsg, moveItemMsg
from client.libs.network.Protocol import executeObjectActionMsg
from client.libs.network.Protocol import giveHeartMsg, giveStarMsg, challengeMsg, initiateTradeMsg
from client.libs.network.ProtocolBag import *
from client.libs.network.ProtocolDatatypes import BagID, SlotID, Byte, Bitfield, ObjectID
from client.libs.network.Message import MessageOut
from client.libs.PlayerCharacter import PlayerCharacter
from client.libs.NonPlayerCharacter import NonPlayerCharacter
from client.libs.OwnPlayerCharacter import OwnPlayerCharacter
from client.libs.PlayerCharacterRegistry import getOwnPlayerID, getOwnPlayer, getPlayer
from client.libs.gui.gamegui.UnitFrameFactory import UnitFrameFactory
from client.libs.gui.gamegui.BagFactory import BagFactory
from client.libs.gui.gamegui.OwnPlayerCharacterWindow import OwnPlayerCharacterWindow
from client.libs.gui.gamegui.PlayerCharacterWindow import PlayerCharacterWindow
from client.libs.gui.gamegui.NonPlayerCharacterWindow import NonPlayerCharacterWindow
from client.libs.gui.dialogs.PeopleWindow import PeopleWindow
from client.libs.gui.gamegui.ActionBar import ActionBar
from client.libs.gui.gamegui.BagBar import BagBar
from client.libs.gui.gamegui.ToolBarFactory import ToolBarFactory
from client.libs.ItemSlotEventHandler import ItemSlotEventHandler
from client.libs.gui.gamegui.DialogFactory import DialogFactory
from client.libs.gui.gamegui.ItemSlot import ItemSlot
from client.libs.TextOutputDispatcher import TextOutputDispatcher
from client.libs.gui.gamegui.utilities import destroyContainer
from client.libs.PlayerGroup import PlayerGroup
from client.libs.MiniGames import MiniGames
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName, finishAllPendingIntervals
from client.libs.TutorialLogic import isTutorialEnabled
import client.libs.globalObjects as globalObjects

class GameGUI(Singleton, Service, Configurable, SoundSource):
    LB_DRAGNDROP = 1
    LB_MINIGAME = 2
    LB_TRANSACTION = 4
    LB_LOADING = 8

    def __init__(self, configPath):
        logging.debug('GameGUI init')
        self.setToolBarPos(Vec3(0, 0, -75))
        self.setPlayerUnitFramePos(Vec3(20, 0, 20))
        self.setTargetUnitFramePos(Vec3(-167, 0, 20))
        self.setDialogOffset(Vec3(0, 0, -60))
        self.setCharacterWindowPos(Vec3(120, 0, 200))
        self.setGroupUnitFramesPos(Vec3(20, 0, 200))
        self.setGroupUnitFramesVertBorder(0)
        self.setGroupUnitFramesVertSpacing(0)
        self.ownPlayer = None
        Singleton.__init__(self)
        Configurable.__init__(self, configPath)
        self.initialize()
        self.mouseCursor = MouseCursor.instantiateSingleton('data/config/mousecursor.ini', base.win)
        self.mouseCursor.setCurrent('default')
        self.__pickingLockedBy = 0
        self.__cameraLockedBy = 0
        self.__currentDraggable = None
        self.actionBar = ActionBar('data/config/actionBar.ini', self)
        self.disableGroupButtons()
        self.characterSelector = BlobShadow(NodePath(''), 'data/textures/gui/CharacterSelector.png', height=0.002, scaleX=2, scaleY=2)
        self.characterSelector.setLightOff()
        self.characterSelector.hide()
        self.selectedCharacter = None
        self.unitFrameFactory = UnitFrameFactory('data/config/unitFrameFactory.ini')
        self.playerCharUnitFrame = None
        self.targetUnitFrame = None
        self.minigameUnitFrame = None
        self.groupUnitFramesWindow = Window(border=(0, 0))
        self.groupUnitFramesList = []
        self.updateCharacterList = []
        self.characterWindow = OwnPlayerCharacterWindow('data/config/dialogs/ownPlayerCharacterWindow.ini', None)
        self.updateCharacterList.append(self.characterWindow)
        self.targetCharacterWindow = None
        self.npcCharacterWindow = NonPlayerCharacterWindow('data/config/dialogs/playerCharacterWindow.ini', None)
        self.updateCharacterList.append(self.npcCharacterWindow)
        self.otherPlayerCharacterWindow = PlayerCharacterWindow('data/config/dialogs/playerCharacterWindow.ini', None)
        self.updateCharacterList.append(self.otherPlayerCharacterWindow)
        self.peopleWindow = PeopleWindow('data/config/dialogs/peopleWindow.ini', 'data/config/dialogs/peopleWindow_Layout.ini')
        self.bagFactory = BagFactory('data/config/bagFactory.ini', globalObjects.getItemSlotFactory())
        self.bagBar = None
        self.createBagBar()
        self.toolBarFactory = ToolBarFactory('data/config/toolBarFactory.ini')
        self.toolBar = None
        self.itemSlotEventHandler = ItemSlotEventHandler('data/config/itemSlotEventHandler.ini')
        self.itemSlotEventHandler.activate()
        self.dragNDropManager = DragNDropManager(displayParent=globalObjects.getTopLeft())
        self.dragNDropManager.activate()
        DialogFactory.instantiateSingleton('data/config/dialogFactory.ini')
        self.destroyDialog = None
        Service.__init__(self, 'GameGUI')
        self.addCommand(Command('drag-MouseMoved', self.draggingStarted))
        self.addCommand(Command('drag stop', self.draggingStopped))
        self.activate()
        globalObjects.getPickerUpdater().activate()
        self.__characterSelectionChanged(None)
        self.__checkGroupButtons()
        return

    def destroy(self):
        logging.debug('GameGUI destroy')
        Service.destroy(self)
        for destroyable in [self.actionBar, self.bagBar, self.playerCharUnitFrame, self.targetUnitFrame,
         self.minigameUnitFrame, self.groupUnitFramesWindow, self.itemSlotEventHandler, self.characterWindow,
         self.targetCharacterWindow, self.npcCharacterWindow, self.otherPlayerCharacterWindow,
         self.peopleWindow, self.bagFactory, self.unitFrameFactory] + self.groupUnitFramesList:
            if destroyable is not None:
                destroyable.destroy()

        self.bagFactory = None
        self.actionBar = None
        self.bagBar = None
        self.unitFrameFactory = None
        self.playerCharUnitFrame = None
        self.targetUnitFrame = None
        self.minigameUnitFrame = None
        self.itemSlotEventHandler = None
        self.characterWindow = None
        self.targetCharacterWindow = None
        self.groupUnitFramesWindow = None
        self.npcCharacterWindow = None
        self.otherPlayerCharacterWindow = None
        self.peopleWindow = None
        self.groupUnitFramesList = []
        self.selectedCharacter = None
        self.destroyToolContainer()
        self.removeAllSounds()
        if self.dragNDropManager is not None:
            self.dragNDropManager.destroy()
            self.dragNDropManager = None
        self.updateCharacterList = []
        return

    def createBagBar(self):
        if self.bagBar is None:
            self.bagBar = BagBar('data/config/bagBar.ini', globalObjects.getItemSlotFactory(), self.bagFactory)
        return

    def __enable(self, value, enable, bitmask, enableFunc, disableFunc):
        if enable:
            value &= ~bitmask
        else:
            value |= bitmask
        if value:
            disableFunc()
        else:
            enableFunc()
        return value

    def __enableCameraFunc(self):
        if CameraManager.getSingleton().getActiveCamera():
            CameraManager.getSingleton().getActiveCamera().controller.foreachCall('activate')
        return

    def __disableCameraFunc(self):
        if CameraManager.getSingleton().getActiveCamera():
            CameraManager.getSingleton().getActiveCamera().controller.foreachCall('deactivate')
        return

    def enableCamera(self, enable, bitmask):
        self.__cameraLockedBy = self.__enable(self.__cameraLockedBy, enable, bitmask, self.__enableCameraFunc, self.__disableCameraFunc)
        return

    def __enablePickingFunc(self):
        pu = globalObjects.getPickerUpdater()
        if pu:
            pu.activate()
        return

    def __disablePickingFunc(self):
        pu = globalObjects.getPickerUpdater()
        if pu:
            pu.unselect()
            pu.deactivate()
        return

    def enablePicking(self, enable, bitmask):
        self.__pickingLockedBy = self.__enable(self.__pickingLockedBy, enable, bitmask, self.__enablePickingFunc, self.__disablePickingFunc)
        return

    def enableGroupButtons(self):
        self.actionBar.enable('invite')
        self.actionBar.enable('leave')
        self.actionBar.enable('kick')
        return

    def disableGroupButtons(self):
        self.actionBar.disable('invite')
        self.actionBar.disable('leave')
        self.actionBar.disable('kick')
        return

    def deselectCurrentCharacter(self):
        pu = globalObjects.getPickerUpdater()
        if pu and pu.getSelectedObject() == self.selectedCharacter:
            pu.unselect()
        return

    def selectCharacter(self, char):
        pu = globalObjects.getPickerUpdater()
        if pu:
            pu.selectObject(char)
        return

    def getMiniGameUnitFrame(self):
        if self.minigameUnitFrame is None and self.unitFrameFactory is not None:
            self.minigameUnitFrame = self.unitFrameFactory.createMiniGameUnitFrame(getOwnPlayer())
        return self.minigameUnitFrame

    def __characterSelectionChanged(self, player):
        if self.targetUnitFrame is not None:
            self.targetUnitFrame.destroy()
            self.updateCharacterList.remove(self.targetUnitFrame)
            self.targetUnitFrame = None
        if self.selectedCharacter:
            if self.selectedCharacter != player and isinstance(self.selectedCharacter, NonPlayerCharacter):
                self.selectedCharacter.hideName()
                self.selectedCharacter.faceNobody()
        if player is not None:
            self.selectedCharacter = player
            self.selectedCharacter.showName()
            self.targetUnitFrame = self.unitFrameFactory.createTargetUnitFrame(player)
            self.targetUnitFrame.reparentTo(globalObjects.getTopCenter())
            self.targetUnitFrame.setPos(self.targetUnitFramePos)
            self.targetUnitFrame.setClickHandler(self.targetUnitFrameClickHandler, player)
            self.targetUnitFrame.bind(DGG.WITHIN, self.unitFrameWithin)
            self.targetUnitFrame.bind(DGG.WITHOUT, self.unitFrameWithout)
            if self.targetUnitFrame not in self.updateCharacterList:
                self.updateCharacterList.append(self.targetUnitFrame)
            if player.isRendered():
                self.characterSelector.reparentTo(player)
                self.characterSelector.show()
                self.characterSelector.setColor(0.1, 1, 0.1, 1)
                if player.getAvatar() and player.getAvatar().getNameBillboard():
                    self.characterSelector.setColor(player.getAvatar().getNameBillboard().getColor())
        else:
            self.selectedCharacter = None
            self.characterSelector.hide()
        if self.__isNearbyPlayerCharacterSelected():
            self.actionBar.enable('duel')
            self.actionBar.enable('trade')
            self.actionBar.enable('invite')
            self.peopleWindow.playerCharacterSelected(player.getObjectID())
        else:
            self.actionBar.disable('duel')
            self.actionBar.disable('trade')
            self.actionBar.disable('invite')
            self.peopleWindow.playerCharacterSelected(None)
        self.updateHeartStarButtons()
        return

    @handle('temporaryCharacterStatusChanged', 'updateHeartStarButtons')
    def updateHeartStarButtons(self):
        isTemporaryCharacter = False
        ownPlayer = getOwnPlayer()
        if ownPlayer is not None:
            isTemporaryCharacter = ownPlayer.isTemporaryCharacter()
        if self.__isNearbyPlayerCharacterSelected():
            if self.ownPlayer and self.ownPlayer.getHearts() >= 1 and not isTemporaryCharacter:
                self.actionBar.enable('heart')
            else:
                self.actionBar.disable('heart')
            if ownPlayer is not None:
                self.actionBar.updateHeartButtonTooltip(self.__isNearbyPlayerCharacterSelected(), ownPlayer.getHearts(), isTemporaryCharacter)
            if self.__isNearbyPlayerCharacterSelected() and not isTemporaryCharacter:
                self.selectedCharacter.getGotStarFromPlayer() or self.actionBar.hideButton('gotStar')
                self.actionBar.showButton('star')
                self.actionBar.enable('star')
            else:
                self.actionBar.showButton('gotStar')
                self.actionBar.enable('gotStar')
                self.actionBar.hideButton('star')
        else:
            self.actionBar.hideButton('gotStar')
            self.actionBar.showButton('star')
            self.actionBar.disable('star')
        self.actionBar.updateStarButtonTooltip(self.__isNearbyPlayerCharacterSelected() and self.selectedCharacter.getGotStarFromPlayer(), isTemporaryCharacter)
        return

    def updateToolBarVisibility(self):
        if isTutorialEnabled():
            self.toolBar.hide()
        else:
            self.toolBar.show()
        return

    def updateActionBarVisibility(self):
        if isTutorialEnabled():
            self.actionBar.hide()
        else:
            self.actionBar.show()
        return

    @handle('removePlayerFromGui')
    def removePlayerFromGui(self, player):
        if self.selectedCharacter is not None and self.selectedCharacter == player:
            self.__characterSelectionChanged(None)
        if self.targetCharacterWindow and self.targetCharacterWindow.character == player:
            self.targetCharacterWindow.stash()
        return

    @handle('pickerObjectSelect')
    def onPlayerSelect(self, player, hitPosition):
        self.playSound('select')
        if isinstance(player, (OwnPlayerCharacter, PlayerCharacter, NonPlayerCharacter)):
            self.__characterSelectionChanged(player)
        self.__checkGroupButtons()
        return

    def __checkGroupButtons(self):
        if self.ownPlayer:
            playerGroup = PlayerGroup.getSingleton()
            if playerGroup and playerGroup.alreadyInGroup(self.ownPlayer.getObjectID()):
                if playerGroup.leader() == self.ownPlayer.getObjectID():
                    if self.selectedCharacter is not None and not isinstance(self.selectedCharacter, NonPlayerCharacter):
                        if playerGroup.alreadyInGroup(self.selectedCharacter.getObjectID()):
                            self.__changeActionBarInviteButton('kick')
                        else:
                            self.__changeActionBarInviteButton('invite')
                        self.enableGroupButtons()
                    else:
                        self.disableGroupButtons()
                else:
                    self.__changeActionBarInviteButton('leave')
                    self.enableGroupButtons()
            else:
                self.__changeActionBarInviteButton('invite')
                if self.selectedCharacter is not None and not isinstance(self.selectedCharacter, NonPlayerCharacter):
                    self.enableGroupButtons()
                else:
                    self.disableGroupButtons()
        else:
            self.disableGroupButtons()
        return

    @handle('pickerObjectUnselect')
    def onPlayerUnselect(self, player, hitPosition):
        self.__characterSelectionChanged(None)
        self.playSound('unselect')
        self.__checkGroupButtons()
        return

    @handle('playerStatisticsReady')
    def onPlayerStatisticsReady(self, ownPlayer):
        self.characterWindow.update(ownPlayer)
        if self.characterWindow not in self.updateCharacterList:
            self.updateCharacterList.append(self.characterWindow)
        self.ownPlayer = ownPlayer
        self.handleShowGroupUnitFrames()
        return

    def createPlayerUnitFrame(self, player):
        if self.playerCharUnitFrame is not None:
            if self.playerCharUnitFrame in self.updateCharacterList:
                self.updateCharacterList.remove(self.playerCharUnitFrame)
            self.playerCharUnitFrame.destroy()
        self.playerCharUnitFrame = self.unitFrameFactory.createPlayerUnitFrame(player)
        self.playerCharUnitFrame.reparentTo(globalObjects.getUnitFrameParent())
        self.playerCharUnitFrame.setPos(self.playerUnitFramePos)
        self.playerCharUnitFrame.setClickHandler(self.playerUnitFrameClickHandler, player)
        self.playerCharUnitFrame.bind(DGG.WITHIN, self.unitFrameWithin)
        self.playerCharUnitFrame.bind(DGG.WITHOUT, self.unitFrameWithout)
        if self.playerCharUnitFrame not in self.updateCharacterList:
            self.updateCharacterList.append(self.playerCharUnitFrame)
        return

    @handle('drag-MouseMoved')
    def draggingStarted(self):
        if self.ownPlayer:
            self.ownPlayer.setPickable(True)
        return

    @handle('drag stop')
    def draggingStopped(self):
        if self.ownPlayer:
            self.ownPlayer.setPickable(False)
        return

    @handle('draggable-enter')
    def draggableEnter(self, guiElement):
        if self.__currentDraggable is not None:
            logging.warning('Entered draggable %r, but the gui still believes to be over %r', guiElement, self.__currentDraggable)
        self.__currentDraggable = guiElement
        self.enableCamera(False, GameGUI.LB_DRAGNDROP)
        return

    @handle('draggable-exit')
    def draggableExit(self, guiElement):
        if self.__currentDraggable == guiElement:
            self.enableCamera(True, GameGUI.LB_DRAGNDROP)
            self.__currentDraggable = None
        return

    @handle('equip-bag')
    def equipBag(self, bagID):
        if bagID == BI_ToolBag:
            self.__createToolContainer()
        return

    @handle('destroy-bag')
    def destroyBag(self, bagID):
        if bagID == BI_ToolBag:
            self.destroyToolContainer()
        return

    @handle('gamegui-createGroupUnitFrames')
    def handleShowGroupUnitFrames(self):
        self.__checkGroupButtons()
        self.createPlayerUnitFrame(self.ownPlayer)
        if self.groupUnitFramesWindow is not None:
            self.groupUnitFramesWindow.destroy()
            self.groupUnitFramesWindow = None
        for uf in self.groupUnitFramesList:
            if uf in self.updateCharacterList:
                self.updateCharacterList.remove(uf)
            uf.destroy()

        self.groupUnitFramesList = []
        playerGroup = PlayerGroup.getSingleton()
        if playerGroup:
            groupMembers = playerGroup.members()
            ownPlayerID = getOwnPlayerID()
            if len(groupMembers) > 1 and ownPlayerID in groupMembers:
                vg = VerticalGroup(self.groupUnitFramesVertBorder, self.groupUnitFramesVertSpacing)
                for member in groupMembers:
                    if member != ownPlayerID:
                        character = getPlayer(member)
                        unitFrame = self.unitFrameFactory.createGroupUnitFrame(character)
                        unitFrame.setClickHandler(self.groupUnitFrameClickHandler, unitFrame.character)
                        unitFrame.bind(DGG.WITHIN, self.groupUnitFrameWithin, [unitFrame.character])
                        unitFrame.bind(DGG.WITHOUT, self.unitFrameWithout)
                        vg.addElement(unitFrame)
                        self.groupUnitFramesList.append(unitFrame)

                self.updateCharacterList.extend(self.groupUnitFramesList)
                self.groupUnitFramesWindow = Window(border=(0, 0), contents=vg)
            else:
                self.groupUnitFramesWindow = Window(border=(0, 0))
            self.groupUnitFramesWindow.reparentTo(globalObjects.getUnitFrameParent())
            self.groupUnitFramesWindow.setPos(self.groupUnitFramesPos)
        return

    def getUnitFramePositions(self, playerIDs):
        retList = []
        unitFrames = self.groupUnitFramesList + [self.playerCharUnitFrame]
        for uf in unitFrames:
            if uf and uf.character and uf.character.getObjectID() in playerIDs:
                pos = globalObjects.getUnitFrameParent().getRelativePoint(uf.getParent(), uf.getPos())
                retList.append(pos + uf.getDimensions() / 2)

        return retList

    def __changeActionBarInviteButton(self, buttonName):
        for bn in ['invite', 'leave', 'kick']:
            if bn == buttonName:
                self.actionBar.showButton(bn)
            else:
                self.actionBar.hideButton(bn)
                for b in self.actionBar.getButton(bn):
                    if b:
                        b.hideTooltip()

        return

    @handle('playerStatsChanged')
    def handleCharacterUpdate(self, character):
        for guiElement in self.updateCharacterList:
            if guiElement.character is not None and character is not None:
                if guiElement.character.getObjectID() == character.getObjectID():
                    guiElement.update(character)

        return

    @handle('playerSkillPointsChanged', 'playerSkillPointsChangedByGroupMember')
    def handleCharacterSkillPointsUpdate(self, character, delta, current):
        if self.characterWindow and self.characterWindow.character == character:
            self.characterWindow.updateSkillProgress()
        return

    def updateGuiElementProperty(self, character, functionName, optionalParameter=None):
        for guiElement in self.updateCharacterList:
            if guiElement.character is not None and character is not None:
                if guiElement.character.getObjectID() == character.getObjectID():
                    if guiElement.character == character:
                        function = getattr(guiElement, functionName, None)
                        if callable(function):
                            if optionalParameter is not None:
                                function(optionalParameter)
                            else:
                                function()
                    else:
                        guiElement.update(character)

        return

    @handle('playerEquipChanged')
    def handlePlayerEquipChanged(self, character):
        self.updateGuiElementProperty(character, 'updatePortrait')
        return

    @handle('playerSkillLevelChanged')
    def handleCharacterSkillUpdate(self, character, delta, newSkillLevel):
        self.updateGuiElementProperty(character, 'updateSkill')
        return

    @handle('playerAlarmLevelChanged')
    def handleCharacterAlarmLevelUpdate(self, character, alarmLevel):
        self.updateGuiElementProperty(character, 'updateAlarmLevel')
        return

    @handle('playerMiniGameChanged')
    def handleCharacterMiniGameUpdate(self, character):
        self.updateGuiElementProperty(character, 'updateMiniGameIndicator')
        return

    @handle('showAlarmLevelIndicators')
    def handleShowAlarmLevelIndicator(self, show):
        allList = [guiElement for guiElement in self.updateCharacterList]
        distinctList = self.__eliminateDoubleCharacters(allList)
        for character in distinctList:
            self.updateGuiElementProperty(character, 'showAlarmLevel', show)

        return

    def __eliminateDoubleCharacters(self, oldList):
        newList = []
        newIDList = []
        for character in oldList:
            if character is not None:
                if not hasattr(character, 'getObjectID'):
                    inner = getattr(character, 'character', None)
                    if inner is None or not hasattr(inner, 'getObjectID'):
                        continue
                    character = inner
                objectID = character.getObjectID()
                if objectID not in newIDList:
                    newIDList.append(objectID)
                    newList.append(character)

        return newList

    @handle('gamegui-showDestroyDialog')
    def handleShowDestroyDialog(self, sourceItemSlot, item):
        if sourceItemSlot is not None and item is not None:
            if item.isQuestRelevant:
                TextOutputDispatcher.writeClienttext('questCannotDestroyQuestItems')
                self.dragNDropManager.abortDragging(item)
                sourceItemSlot.setIconState(ItemSlot.Normal)
            else:
                self.dragNDropManager.deactivate()
                self.destroyDialog = DialogFactory.getSingleton().createDialog(TextCatalog.getClienttext('destroyDialog', item=item.getNameText().strip()), ['buttonNo', 'buttonYes'], [self.cancelDestroyItem, self.destroyItem], [[sourceItemSlot], [sourceItemSlot]])
                self.destroyDialog.reparentTo(globalObjects.getCenter())
                self.destroyDialog.setPos(-self.destroyDialog.getDimensions() / 2 + self.dialogOffset)
        else:
            logging.error('wanted to open a destroy dialog, but either sourceItemSlot or item is None')
        return

    @handle('togglePeopleWindow')
    def togglePeopleWindow(self):
        if self.peopleWindow.isStashed():
            self.peopleWindow.unstash()
        else:
            self.peopleWindow.stash()
        return

    def destroyItem(self, sourceItemSlot):
        if sourceItemSlot is not None:
            targetID = BagID(BISpecial_Delete)
            targetSlot = SlotID(0)
            messenger.send('item-ongoing-drag', [targetID, targetSlot])
            MessageOut(moveItemMsg, sourceItemSlot.bagID, SlotID(sourceItemSlot.slotID), Byte(1), targetID, targetSlot)
        else:
            logging.error('wanted to destroy an item, but sourceItemSlot is None')
        self.cleanUpDestroyDialog()
        return

    def cancelDestroyItem(self, sourceItemSlot):
        if sourceItemSlot is not None:
            sourceItemSlot.setIconState(ItemSlot.Normal)
        else:
            logging.error('wanted to cancel item destruction, but sourceItemSlot is None')
        self.cleanUpDestroyDialog()
        return

    @handle('enableDragAndDrop')
    def enableDragAndDrop(self, enable):
        if enable:
            self.dragNDropManager.activate()
        else:
            self.dragNDropManager.deactivate()
        return

    def cleanUpDestroyDialog(self):
        self.dragNDropManager.activate()
        if self.destroyDialog:
            self.destroyDialog.destroy()
            self.destroyDialog = None
        return

    def __createToolContainer(self):
        if self.toolBar is not None:
            self.toolBar.destroy()
        bag = None
        if globalObjects.itemFactory:
            bag = globalObjects.itemFactory.getBag(BI_ToolBag)
        if bag:
            if self.toolBarFactory:
                self.toolBar = self.toolBarFactory.createToolBar(bag.getSlotCount())
                if self.toolBar:
                    self.toolBar.handle.setPos(self.toolBarPos)
                    self.toolBar.handle.reparentTo(globalObjects.getBottomCenter())
                self.updateToolBarVisibility()
            else:
                logging.warning("Couldn't create the  tool bar, because the factory doesn't exist yet")
        else:
            logging.warning("Got a create ToolContainer request, but the tool bag wasn't created yet in the ItemFactory")
        return

    def destroyToolContainer(self):
        destroyContainer(self.toolBar, BI_ToolBag)
        self.toolBar = None
        return

    def getOtherSelectedPlayer(self):
        if self.__isOtherPlayerCharacterSelected():
            return self.selectedCharacter
        return

    def __isOtherPlayerCharacterSelected(self):
        return isinstance(self.selectedCharacter, PlayerCharacter) and not isinstance(self.selectedCharacter, NonPlayerCharacter) and self.selectedCharacter != self.ownPlayer

    def __isNearbyPlayerCharacterSelected(self):
        return self.__isOtherPlayerCharacterSelected() and self.selectedCharacter.isRendered()

    def heartClickHandler(self):
        if self.__isNearbyPlayerCharacterSelected() and self.ownPlayer:
            self.ownPlayer.giveAwayHeart(self.selectedCharacter)
        return

    @handle('giveStar')
    def starClickHandler(self):
        if self.ownPlayer:
            if self.__isNearbyPlayerCharacterSelected():
                self.ownPlayer.giveAwayStar(self.selectedCharacter)
            elif self.otherPlayerCharacterWindow:
                self.ownPlayer.giveAwayStar(self.otherPlayerCharacterWindow.character)
        return

    @handle('revokeStar')
    def revokeStarClickHandler(self):
        if self.ownPlayer:
            if self.__isNearbyPlayerCharacterSelected():
                self.ownPlayer.revokeStar(self.selectedCharacter)
            elif self.otherPlayerCharacterWindow:
                self.ownPlayer.revokeStar(self.otherPlayerCharacterWindow.character)
        return

    @handle('startLoading')
    def hideTooltips(self):
        self.actionBar.hideTooltips()
        return

    def duelClickHandler(self):
        if self.__isNearbyPlayerCharacterSelected():
            from client.libs.DialogManager import DialogManager
            dialogManager = DialogManager.getSingleton()
            if dialogManager and dialogManager.isOpenDialogRequestAllowedForObject(self.selectedCharacter.getObjectID()):
                MessageOut(challengeMsg, ObjectID(self.selectedCharacter.getObjectID()))
        return

    def tradeClickHandler(self):
        if self.__isNearbyPlayerCharacterSelected():
            from client.libs.DialogManager import DialogManager
            dialogManager = DialogManager.getSingleton()
            if dialogManager and dialogManager.isOpenDialogRequestAllowedForObject(self.selectedCharacter.getObjectID()):
                MessageOut(initiateTradeMsg, ObjectID(self.selectedCharacter.getObjectID()))
        return

    def __updateTargetCharacterWindow(self, newCharacterWindow, newCharacter):
        if newCharacter and newCharacterWindow:
            newCharacterWindow.update(newCharacter)
            if self.targetCharacterWindow:
                self.targetCharacterWindow.stash()
            self.targetCharacterWindow = newCharacterWindow
            self.targetCharacterWindow.unstash()
        return

    def inviteClickHandler(self):
        if self.__isOtherPlayerCharacterSelected():
            invitation = MessageOut(invitePlayerToGroupMsg, self.selectedCharacter.getObjectID())
        return

    def leaveClickHandler(self):
        leave = MessageOut(leaveGroupMsg)
        return

    def kickClickHandler(self):
        if self.__isOtherPlayerCharacterSelected():
            kick = MessageOut(kickPlayerFromGroupMsg, self.selectedCharacter.getObjectID())
        return

    def playerUnitFrameClickHandler(self, player):
        if not isTutorialEnabled():
            self.__openCharacterWindow(player)
        return

    def targetUnitFrameClickHandler(self, player):
        if not isTutorialEnabled():
            self.__openCharacterWindow(player)
        return

    def groupUnitFrameClickHandler(self, player):
        if not isTutorialEnabled():
            if player != self.selectedCharacter:
                self.__selectPlayer(player)
                self.groupUnitFrameWithin(player, None)
            else:
                self.__openCharacterWindow(player)
        return

    def groupUnitFrameWithin(self, player, mouseWatcher):
        if player == self.selectedCharacter:
            self.unitFrameWithin(mouseWatcher)
        return

    def unitFrameWithin(self, mouseWatcher):
        if not isTutorialEnabled():
            self.mouseCursor.setCurrent('lens')
        return

    def unitFrameWithout(self, mouseWatcher):
        self.mouseCursor.setCurrent('default')
        return

    def __selectPlayer(self, player):
        if player is not None:
            pu = globalObjects.getPickerUpdater()
            if pu:
                pu.selectObject(player)
        return

    def closeCharacterWindows(self):
        self.characterWindow.stash()
        self.npcCharacterWindow.stash()
        self.otherPlayerCharacterWindow.stash()
        return

    def __openCharacterWindow(self, player):
        if player:
            if self.targetCharacterWindow and player == self.targetCharacterWindow.character:
                self.targetCharacterWindow.unstash()
            else:
                inspectWindow = None
                if isinstance(player, OwnPlayerCharacter):
                    inspectWindow = self.characterWindow
                elif isinstance(player, NonPlayerCharacter):
                    inspectWindow = self.npcCharacterWindow
                elif isinstance(player, PlayerCharacter):
                    inspectWindow = self.otherPlayerCharacterWindow
                self.__updateTargetCharacterWindow(inspectWindow, player)
        return

    def enableMainGameInput(self, enable, bitmask):
        ownPlayer = getOwnPlayer()
        if enable:
            pickerUpdater = globalObjects.getPickerUpdater()
            if pickerUpdater:
                pickerUpdater.activate()
            if ownPlayer:
                ownPlayer.activate()
        elif ownPlayer:
            ownPlayer.deactivate(sendStopMovementMsg=True)
            avatar = ownPlayer.getAvatar()
            if avatar is not None and avatar.controller is not None:
                avatar.controller.playIdle()
        mouseCursor = MouseCursor.getSingleton()
        if mouseCursor:
            mouseCursor.setCurrent('default')
        self.enableCamera(enable, bitmask)
        self.enablePicking(enable, bitmask)
        if self.toolBar:
            self.toolBar.enableDragNDrop(enable)
        return

    @handle('InputFieldFocusIn')
    def disableMainGameInputOnInputFieldFocusIn(self):
        self.enableMainGameInput(False, GameGUI.LB_MINIGAME)
        return

    @handle('InputFieldFocusOut')
    def enableMainGameInputOnInputFieldFocusOut(self):
        minigames = MiniGames.getSingleton()
        if minigames and minigames.isAMinigameActivated():
            return
        self.enableMainGameInput(True, GameGUI.LB_MINIGAME)
        return

    def setToolBarPos(self, data):
        self.toolBarPos = data
        return

    def setPlayerUnitFramePos(self, data):
        self.playerUnitFramePos = data
        return

    def setTargetUnitFramePos(self, data):
        self.targetUnitFramePos = data
        return

    def setDialogOffset(self, data):
        self.dialogOffset = data
        return

    def setCharacterWindowPos(self, data):
        self.characterWindowPos = data
        return

    def setGroupUnitFramesPos(self, data):
        self.groupUnitFramesPos = data
        return

    def setGroupUnitFramesVertBorder(self, data):
        self.groupUnitFramesVertBorder = data
        return

    def setGroupUnitFramesVertSpacing(self, data):
        self.groupUnitFramesVertSpacing = data
        return


# return  # was bare module-level return

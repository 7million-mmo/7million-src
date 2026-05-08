# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\securityhacker\SecurityHacker.pyo
# Compiled at: 2009-12-01 03:22:37
import logging, random
from direct.gui.DirectGui import *
from direct.gui.OnscreenText import OnscreenText
from direct.interval.IntervalGlobal import *
from direct.interval.LerpInterval import LerpColorInterval
import direct.gui.DirectGuiGlobals as DGG
from panda3d.core import Vec3, Vec4, MouseButton, TextNode, NodePath
from proto.framework.Configurable import Configurable
from proto.framework.TextCatalog import TextCatalog
from proto.engine.TextureModel import TextureModel
from proto.gui.Graphics2D import *
from client.libs.network.Handler import Handler
from client.libs.network.Protocol import clientToServer, securityHackerInitMsg, securityHackerPlaceStoneMsg, miniGameInitAckMsg, MT_Duel
from client.libs.network.Protocol import securityHackerClueEffectAckMsg, securityHackerJokerEffectAckMsg, securityHackerRadarEffectAckMsg
from client.libs.network.Protocol import GR_Victory
from client.libs.network.ProtocolDatatypes import String, Array, Byte, Short
from client.libs.network.Message import MessageOut
from client.libs.gui.gamegui.GameGUI import GameGUI
from client.libs.minigames.core.MiniGameBase import MiniGameBase
from client.libs.minigames.core.SelectionLogicMixin import SelectionLogicMixin
from client.libs.minigames.core.MiniGameDisplay import MiniGameDisplay
from client.libs.minigames.core.MiniGameCellFactory import MiniGameCellFactory
from client.libs.minigames.securityhacker.SecurityHackerGrid import SecurityHackerGrid
from client.libs.minigames.securityhacker.SecurityHackerCell import DraggableCell
from client.libs.minigames.securityhacker.SecurityHackerChooserGrid import SecurityHackerChooserGrid
from client.libs.minigames.core.SimpleTextInterval import SimpleTextInterval
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName, finishAllPendingIntervals
from client.libs.minigames.effects.VisualEffectClue import VisualEffectClue
from client.libs.minigames.effects.VisualEffectJoker import VisualEffectJoker
from client.libs.minigames.effects.VisualEffectRadar import VisualEffectRadar
from client.libs.minigames.effects.EffectClue import EffectClue
from client.libs.minigames.effects.EffectJoker import EffectJoker
from client.libs.minigames.effects.EffectRadar import EffectRadar
from client.libs.minigames.core.utilities import unpack
from client.libs.minigames.core.IntervalQueue import IntervalQueue

class SecurityHackerGame(MiniGameBase, SelectionLogicMixin):
    GAME_STATE_EMPTYBOARD = 0
    GAME_STATE_PLAYING = 1
    GAME_STATE_SELECTION = 2
    GAME_STATE_SELECTION_CHOOSER = 3
    GAME_STATE_RUNING_EFFECT = 4
    GAME_STATE_REINIT = 5

    def __init__(self, configPath, messageDispatcher, scrollingGameTextManager, miniGameUnitFrame):
        self.gameState = SecurityHackerGame.GAME_STATE_EMPTYBOARD
        self.backGroundImages = []
        self.gridFrame = None
        self.boardFrame = None
        self.chooserGridFrame = None
        self.gridFrames = []
        self.moveSpeed = 1
        self.draggingIconScale = 1.2
        self.draggingIconAlpha = 0.8
        self.borderOffsetX = 0
        self.borderOffsetY = 0
        self.mainWindow = None
        self.dragAndDropIntervalQueue = IntervalQueue()
        SelectionLogicMixin.__init__(self)
        MiniGameBase.__init__(self, configPath, messageDispatcher, scrollingGameTextManager, miniGameUnitFrame)
        self.grid = None
        self.chooseBar = None
        self.addVisualEffect('Clue', VisualEffectClue(self.pop('clueEffect')))
        self.addVisualEffect('Joker', VisualEffectJoker(self.pop('jokerEffect')))
        self.addVisualEffect('Radar', VisualEffectRadar(self.pop('radarEffect')))
        self.addEffect('clue', EffectClue(self, securityHackerClueEffectAckMsg))
        self.addEffect('joker', EffectJoker(self, securityHackerJokerEffectAckMsg))
        self.addEffect('radar', EffectRadar(self, securityHackerRadarEffectAckMsg))
        self.initialize()
        self.messageDispatcher.registerHandler(securityHackerInitMsg, Handler(self.initMsgHandlerRx))
        DraggableCell.setIconScale(self.draggingIconScale)
        DraggableCell.setIconAlpha(self.draggingIconAlpha)
        DraggableCell.setDroppingIntoCallback(self.droppingIntoHandler)
        DraggableCell.setStartDraggingCallback(self.startDraggingHandler)
        self.clearBoard()
        self.clearChooseBar()
        return

    def destroy(self):
        finishAllPendingIntervals(self)
        self.shutDown()
        for gridFrame in self.gridFrames:
            if gridFrame is not None:
                gridFrame.destroy()

        self.gridFrames = []
        self.boardFrame = None
        self.gridFrame = None
        MiniGameBase.destroy(self)
        for destroyable in [self.dragAndDropIntervalQueue]:
            if destroyable:
                destroyable.destroy()

        return

    def initialize(self):
        self.fieldCountTextPath = self.pop('fieldCountText')
        self.cellFactory = MiniGameCellFactory(self.pop('stones'))
        self.highlightFactory = MiniGameCellFactory(self.pop('highlights'))
        self.removeDuration = self.pop('removeDuration', 0.5)
        self.removeGridDuration = self.pop('removeGridDuration', 0.2)
        MiniGameBase.initialize(self)
        if self.chooserGridFrame:
            self.chooserGridFrame.reparentTo(self.mainWindow, 2)
        return

    def setCellSize(self, data):
        self.cellSizeX = int(data.getX())
        self.cellSizeY = int(data.getY())
        return

    def setChooserWidthSpacing(self, data):
        self.chooserWidthSpacing = data
        return

    def setGroupSpacing(self, data):
        self.groupWidthSpacing = int(data.getX())
        self.groupHeightSpacing = int(data.getY())
        return

    def setBorderOffset(self, data):
        self.borderOffsetX = int(data.getX())
        self.borderOffsetY = int(data.getY())
        return

    def setChooserGridFrame(self, data):
        self.chooserGridFrame = emptyFrameFromVec4(data)
        return

    def setMoveSpeed(self, data):
        self.moveSpeed = data
        return

    def setDraggingIconScale(self, scale):
        self.draggingIconScale = scale
        return

    def setDraggingIconAlpha(self, alpha):
        self.draggingIconAlpha = alpha
        return

    def loadBackgroundData(self, data):
        imgNames = list(data.keys())
        imgNames.sort()
        self.backGroundImages.append(None)
        for imgName in imgNames:
            self.backGroundImages.append(TextureModel(data[imgName]))

        return

    def loadGridFramesData(self, data):
        frameNames = list(data.keys())
        frameNames.sort()
        self.gridFrames.append(None)
        for frameName in frameNames:
            self.gridFrames.append(emptyFrameFromVec4(data[frameName]))

        return

    def addEmptyCell(self, idx):
        self.__addEmptyCell(idx)
        return

    def __addEmptyCell(self, idx):
        self.grid.addNewCell(0, idx, False, clickCallback=self.__selectButton, withinCallback=self.__enterButton, withoutCallback=self.__leaveButton)
        return

    def buildBoard(self, boardType, stoneData):
        self.boardFrame = self.gridFrames[boardType]
        self.boardFrame.setScale(1)
        self.boardFrame.reparentTo(self.gridFrame)
        self.backGroundImages[boardType].instanceTo(self.boardFrame, 0)
        self.grid = SecurityHackerGrid(boardType, self.cellSizeX, self.cellSizeY, self.cellFactory, self.boardFrame, self.groupWidthSpacing, self.groupHeightSpacing, self.borderOffsetX, self.borderOffsetY, self.highlightFactory)
        for (idx, type) in zip(stoneData[0::2], stoneData[1::2]):
            cell = self.grid.addNewCell(type, idx, False)

        for (idx, cell) in enumerate(self.grid):
            if cell is None:
                self.__addEmptyCell(idx)

        return

    def buildChooseBar(self, stoneData):
        self.chooseBar = SecurityHackerChooserGrid(stoneData, self.cellSizeX + self.chooserWidthSpacing, self.cellSizeY, self.cellFactory, self.chooserGridFrame, self.handleMaxCellCount, self.fieldCountTextPath, self.__selectChooserButton, None, self.__enterChooserButton, self.__leaveChooserButton)
        return

    def shutDown(self):
        self.stopSelecting()
        self.clearBoard()
        self.clearChooseBar()
        self.dragAndDropIntervalQueue.destroy(True)
        MiniGameBase.shutDown(self)
        return

    def infoScreenMsgHandler(self, hasSecurityStones, gameDuration, skillLevel, minigameType, initialScore, boardType, numStonetypes, numSecurityLayers):
        self.numStages = numSecurityLayers
        MiniGameBase.infoScreenMsgHandler(self, False, gameDuration, skillLevel, minigameType, initialScore, numSecurityLayers=numSecurityLayers)
        self.timer.enableWarnBlinking(minigameType != MT_Duel)
        self.boardFrame = self.gridFrames[boardType]
        self.boardFrame.setScale(1)
        self.boardFrame.reparentTo(self.gridFrame)
        self.boardFrame.stash()
        self.score.frame.hide()
        self.score.geom.hide()
        self.boardFrame.getChildren().detach()
        self.backGroundImages[boardType].instanceTo(self.boardFrame, 0)
        self.stopSelecting()
        return

    def initMsgHandlerRx(self, boardType, stoneData):
        self.intervalQueue.add(Func(self.initMsgHandler, boardType, stoneData))
        return

    def initMsgHandler(self, boardType, stoneData):
        self.clearBoard()
        self.clearChooseBar()
        self.stopSelecting()
        self.buildBoard(boardType, stoneData)
        self.handleMaxCellCount = True
        self.buildChooseBar(self.grid.getMissingStonesList())
        MiniGameBase.initMsgHandler(self)
        self.gameState = SecurityHackerGame.GAME_STATE_PLAYING
        return

    def miniGameStageCompleteMsgHandler(self, finishedStageNumber):
        self.gameState = SecurityHackerGame.GAME_STATE_REINIT
        MiniGameBase.miniGameStageCompleteMsgHandler(self, finishedStageNumber)
        self.stopSelecting()
        self.enableDragging(False)
        radarVisuals = self.getVisualEffect('Radar')
        if radarVisuals and radarVisuals.isRadarRunning() and not radarVisuals.showState:
            radarVisuals.setVisualizeState(True)
            radarVisuals.doCallback()
            radarVisuals.setCallback(self.__stageCompleteRadarCallback, None)
        else:
            self.__stageCompleteRadarCallback()
        return

    def __stageCompleteRadarCallback(self):
        radarVisuals = self.getVisualEffect('Radar')
        if radarVisuals is not None and radarVisuals.isRadarRunning():
            if radarVisuals.showState:
                self.intervalQueue.add(Sequence(self.generateClearBoardInterval(), Func(self.sendMiniGameStageCompleteAck)))
                radarVisuals.setCallback(None, None)
        else:
            self.intervalQueue.add(Sequence(self.generateClearBoardInterval(), Func(self.sendMiniGameStageCompleteAck)))
            radarVisuals.setCallback(None, None)
        return

    def gameResultMsgHandler(self, *args):
        self.stopSelecting()
        self.enableDragging(False)
        radarVisuals = self.getVisualEffect('Radar')
        if radarVisuals and radarVisuals.isRadarRunning() and not radarVisuals.showState:
            if self.gameResult == GR_Victory:
                radarVisuals.setVisualizeState(True)
            radarVisuals.doCallback()
            radarVisuals.setCallback(self.__endRadarCallback, args)
        else:
            self.__endRadarCallback(*args)
        return

    def __endRadarCallback(self, *args):
        radarVisuals = self.getVisualEffect('Radar')
        if radarVisuals is not None and radarVisuals.isRadarRunning():
            if radarVisuals.showState:
                MiniGameBase.gameResultMsgHandler(self, *args)
                radarVisuals.setCallback(None, None)
        else:
            MiniGameBase.gameResultMsgHandler(self, *args)
            radarVisuals.setCallback(None, None)
        return

    def _generateClearBoardInterval(self):
        if self.grid and self.chooseBar:
            seqList = []
            for cell in self.chooseBar:
                seqList.append(cell.getDeleteInterval(self.removeDuration))

            for cell in self.grid:
                if cell and cell.stoneType > 0:
                    seqList.append(cell.getDeleteInterval(self.removeDuration))

            removeBgInterval = LerpScaleInterval(self.boardFrame, self.removeGridDuration, 0.0)
            return Sequence(Parallel(*seqList), removeBgInterval, Func(self.stopRadar))
        else:
            self.stopRadar()
            return Sequence()
        return

    def clearBoard(self):
        SelectionLogicMixin.resetSelectionLogic(self)
        self.gameState = SecurityHackerGame.GAME_STATE_EMPTYBOARD
        self.stopSelecting()
        if self.grid:
            self.grid.destroy()
            self.grid = None
        if self.boardFrame:
            for i in range(self.boardFrame.getNumChildren()):
                self.boardFrame.getChild(0).detachNode()

            self.boardFrame = None
        return

    def clearChooseBar(self):
        self.stopSelecting()
        if self.chooseBar:
            self.chooseBar.destroy()
            self.chooseBar = None
        return

    def __enterButton(self, cell, mouseWatcher):
        if cell and self.gameState == SecurityHackerGame.GAME_STATE_SELECTION:
            self.selectArea(0, cell.cellIndex)
        return

    def __leaveButton(self, cell, mouseWatcher):
        if self.gameState == SecurityHackerGame.GAME_STATE_SELECTION:
            self.unselectArea()
        return

    def __selectButton(self, cell, mouseWatcher):
        if cell and self.gameState == SecurityHackerGame.GAME_STATE_SELECTION:
            self.selectingCompletedHandler(cell.cellIndex)
        else:
            self.playSound('cannotMove')
        return

    def __enterChooserButton(self, cell, mouseWatcher):
        if cell and self.gameState == SecurityHackerGame.GAME_STATE_SELECTION_CHOOSER:
            self.selectArea(0, cell.cellIndex)
        return

    def __leaveChooserButton(self, cell, mouseWatcher):
        if self.gameState == SecurityHackerGame.GAME_STATE_SELECTION_CHOOSER:
            self.unselectArea()
        return

    def __selectChooserButton(self, cell, mouseWatcher):
        if cell and self.gameState == SecurityHackerGame.GAME_STATE_SELECTION_CHOOSER:
            self.selectingCompletedHandler(cell.stoneType)
        return

    def startSelecting(self, callBack=None, selectionCallBack=None, effectName=None, selectInChooserBar=False):
        if selectInChooserBar:
            self.gameState = SecurityHackerGame.GAME_STATE_SELECTION_CHOOSER
        else:
            self.gameState = SecurityHackerGame.GAME_STATE_SELECTION
        SelectionLogicMixin.startMarking(self, 0, callBack=callBack, selectionCallBack=selectionCallBack, effectName=effectName)
        self.enableDragging(False)
        idxToSelect = None
        if selectInChooserBar:
            for idx in range(len(self.chooseBar)):
                if self.chooseBar[idx].stoneCount:
                    idxToSelect = idx
                    break

        else:
            for idx in range(len(self.grid)):
                if self.grid[idx].stoneType == 0:
                    idxToSelect = idx
                    break

        if idxToSelect is not None:
            self.selectArea(0, idxToSelect)
        return

    def stopSelecting(self):
        SelectionLogicMixin.stopMarking(self)
        if self.gameState == SecurityHackerGame.GAME_STATE_SELECTION or self.gameState == SecurityHackerGame.GAME_STATE_SELECTION_CHOOSER:
            self.gameState = SecurityHackerGame.GAME_STATE_PLAYING
        return

    def selectingCompletedHandler(self, index):
        clickCallBack = self.markClickCallback
        self.stopSelecting()
        if clickCallBack:
            clickCallBack(index)
            self.gameState = SecurityHackerGame.GAME_STATE_RUNING_EFFECT
        return

    def finishRunningEffect(self):
        self.gameState = SecurityHackerGame.GAME_STATE_PLAYING
        if not self.gameFinished:
            self.enableDragging(True)
        return

    def __buttonRightClick(self, cell, mouseWatcher):
        self.removeStone(cell.cellIndex)
        return

    def isGridfull(self):
        ret = False
        if self.grid:
            ret = self.grid.getAllStoneTypes().count(0) == 0
        return ret

    def addStone(self, stoneType, index, sendMsg=True):
        if self.grid[index] != None:
            cell = self.grid[index]
            if cell.stoneType != 0:
                self.removeStone(index, fillInEmpty=False)
            else:
                cell.destroy()
                self.grid[index] = None
        if sendMsg:
            MessageOut(securityHackerPlaceStoneMsg, Byte(index), Byte(stoneType))
        cell = self.grid.addNewCell(stoneType, index, True, rightClickCallback=self.__buttonRightClick)
        self.chooseBar.removeStone(cell.stoneType - 1)
        self.playSound('drop')
        self.doEndCheckVisualization()
        return

    def doEndCheckVisualization(self):
        if self.isGridfull() and self.getRunningVisualEffectId() != 'Radar':
            radarVisuals = self.getVisualEffect('Radar')
            if radarVisuals:
                radarVisuals.setVisualizeState(False)
                duration = radarVisuals.startRadar(self.gridFrame)
        return

    def stopRadar(self):
        radarVisuals = self.getVisualEffect('Radar')
        if radarVisuals:
            radarVisuals.setVisualizeState(False)
            radarVisuals.resetRadar()
        return

    def removeStone(self, index, fillInEmpty=True):
        if self.isGridfull() and self.getRunningVisualEffectId() != 'Radar':
            self.stopRadar()
        MessageOut(securityHackerPlaceStoneMsg, Byte(index), Byte(0))
        cell = self.grid[index]
        cell.unselect()
        self.grid.removeCell(index, False)
        if cell.stoneType != 0:
            fromPos = self.mainWindow.getRelativePoint(self.boardFrame, cell.getPos())
            cell.reparentTo(self.mainWindow, 4)
            cell.setPos(fromPos)
            toPos = self.chooseBar.getCellPosition(cell.stoneType - 1)
            toPos = self.mainWindow.getRelativePoint(self.chooseBar.gridFrame, toPos)
            self.chooseBar.addStone(cell.stoneType - 1)
            self.dragAndDropIntervalQueue.add(Sequence(Func(self.playSound, 'remove'), LerpPosInterval(cell, self.moveSpeed, toPos, blendType='easeIn'), Func(cell.destroy)))
        else:
            cell.destroy()
        if fillInEmpty == True:
            self.__addEmptyCell(index)
        return

    def _getMouseXY(self):
        ret = (None, None)
        if base.mouseWatcherNode and base.mouseWatcherNode.hasMouse():
            mouseX = base.mouseWatcherNode.getMouseX()
            mouseY = base.mouseWatcherNode.getMouseY()
            ret = (mouseX, mouseY)
        return ret

    def startDraggingHandler(self, cell):
        self.playSound('pickup')
        return

    def droppingIntoHandler(self, draggable, target):
        if self.gameFinished:
            return
        if draggable == target:
            draggable.highlight(True)
            draggable.unselect()
            return
        if draggable:
            if target:
                draggable.highlight(False)
                target.highlight(True)
                if target in self.grid:
                    target.without(target, None)
                    if draggable in self.grid:
                        cellIndex = draggable.cellIndex
                        self.chooseBar.addStone(draggable.stoneType - 1)
                        self.grid.removeCell(cellIndex, destroy=True)
                        self.__addEmptyCell(cellIndex)
                        MessageOut(securityHackerPlaceStoneMsg, Byte(cellIndex), Byte(0))
                    self.addStone(draggable.stoneType, target.cellIndex)
                else:
                    draggable.highlight(False)
                    self.removeStone(draggable.cellIndex)
            elif draggable in self.grid:
                draggable.highlight(False)
                (mouseX, mouseY) = self._getMouseXY()
                if mouseX != None and mouseY != None:
                    draggable.setPos(self.boardFrame.getRelativePoint(render2d, Vec3(mouseX, 0, mouseY)))
                self.removeStone(draggable.cellIndex)
        return

    def enableDragging(self, enable):
        if self.grid:
            self.grid.enableDragging(enable)
        if self.chooseBar:
            self.chooseBar.enableDragging(enable)
        return

    def finishGame(self):
        self.stopSelecting()
        self.enableDragging(False)
        MiniGameBase.finishGame(self)
        return

    def isGameRunning(self):
        return self.gameState == SecurityHackerGame.GAME_STATE_PLAYING or self.gameState == SecurityHackerGame.GAME_STATE_SELECTION or self.gameState == SecurityHackerGame.GAME_STATE_SELECTION_CHOOSER

    def closeGame(self):
        self.stopSelecting()
        self.dragAndDropIntervalQueue.destroy(True)
        MiniGameBase.closeGame(self)
        return

    def _getGridToSelect(self):
        grid = None
        if self.gameState == SecurityHackerGame.GAME_STATE_SELECTION_CHOOSER:
            grid = self.chooseBar
        elif self.gameState == SecurityHackerGame.GAME_STATE_SELECTION:
            grid = self.grid
        return grid

    def unselectArea(self):
        if self.chooseBar:
            self.chooseBar.undoGroupSelection(self.areaSelection, self.highLightCells)
        SelectionLogicMixin.unselectArea(self)
        return

    def rejectEffectCallback(self, effect):
        self.gameState = SecurityHackerGame.GAME_STATE_PLAYING
        return


# return  # was bare module-level return

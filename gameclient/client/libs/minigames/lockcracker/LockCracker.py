# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\lockcracker\LockCracker.pyo
# Compiled at: 2009-12-01 03:22:36
import logging, random
from direct.interval.IntervalGlobal import Parallel, Sequence, Func, Wait
from direct.task import Task
from panda3d.core import Vec2, Vec3, PlaneNode, Plane
from proto.framework.TextCatalog import TextCatalog
from proto.framework.utilities import createTask, removeTask
from proto.gui.FrameTemplateVertical import FrameTemplateVertical
from proto.gui.Frame import Frame
from client.libs.network.Handler import Handler
from client.libs.network.Protocol import lockCrackerPlaceSecurityNodeMsg, lockCrackerRemoveSecurityNodeMsg
from client.libs.network.Protocol import lockCrackerBoardDeltaMsg, lockCrackerInitMsg, lockCrackerMutateAckMsg
from client.libs.network.Protocol import lockCrackerReDyeEffectAckMsg, lockCrackerPinUpEffectAckMsg, lockCrackerPinSaverEffectAckMsg
from client.libs.network.Protocol import GR_Victory
from client.libs.network.ProtocolDatatypes import MD5
from client.libs.minigames.core.MiniGameBase import MiniGameBase
from client.libs.minigames.core.SelectionLogicMixin import SelectionLogicMixin
from client.libs.minigames.core.MiniGameCellFactory import MiniGameCellFactory
from client.libs.minigames.core.utilities import unpack
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName, finishAllPendingIntervals
from client.libs.minigames.lockcracker.LockCrackerCell import LockCrackerCell, LockCrackerCellMoveMixin, index2Pos
from client.libs.minigames.lockcracker.LockCrackerGrid import LockCrackerGrid, LockCrackerPinGrid
from client.libs.minigames.lockcracker.LockCrackerProtocol import LockCrackerProtocol
from client.libs.minigames.lockcracker.LockCrackerPins import LockCrackerPins
from client.libs.minigames.effects.VisualEffectReDye import VisualEffectReDye
from client.libs.minigames.effects.VisualEffectPinUp import VisualEffectPinUp
from client.libs.minigames.effects.VisualEffectPinSaver import VisualEffectPinSaver
from client.libs.minigames.effects.EffectReDye import EffectReDye
from client.libs.minigames.effects.EffectPinUp import EffectPinUp
from client.libs.minigames.effects.EffectPinSaver import EffectPinSaver
from proto.gui.Graphics2D import *

def nextEven(value):
    return value + (value & 1)


class LockCrackerGame(MiniGameBase, SelectionLogicMixin):
    GAME_STATE_EMPTYBOARD = 0
    GAME_STATE_PLAYING = 1
    GAME_STATE_SELECTION = 2
    GAME_STATE_RUNNING_EFFECT = 4
    GAME_STATE_EFFECT_FINISHED = 5
    GAME_STATE_MOUSE_RELEASED = 6
    GAME_STATE_REINIT = 7

    def __init__(self, configPath, messageDispatcher, scrollingGameTextManager, miniGameUnitFrame):
        self.setGameState(LockCrackerGame.GAME_STATE_EMPTYBOARD)
        self.highlightColumnTemplate = None
        self.highlightColumnOffset = Vec3(0, 0, 0)
        self.highlightColumnExtraHeight = 0
        self.highlightSpringTop = None
        self.highlightSpringTopClipPlaneOffset = None
        self.squeezerLeft = None
        self.squeezerLeftWidth = 0
        self.squeezerRight = None
        self.squeezerOffset = Vec3(0, 0, 0)
        self.squeezerRightWidth = 0
        self.squeezerLeftClipPlaneOffset = None
        self.squeezerRightClipPlaneOffset = None
        self.gridTopClipPlaneOffset = None
        self.highlightSpringBottom = None
        self.highlightSpringBottomClipPlaneOffset = None
        self.setEndAnimWait(0)
        self.setLoseEndAnimSpeed(0)
        self.lastRemovedStoneColor = 0
        SelectionLogicMixin.__init__(self)
        MiniGameBase.__init__(self, configPath, messageDispatcher, scrollingGameTextManager, miniGameUnitFrame)
        self.addVisualEffect('Redye', VisualEffectReDye(self.pop('redyeEffect')))
        self.addVisualEffect('PinUp', VisualEffectPinUp(self.pop('pinupEffect')))
        self.addVisualEffect('PinSaver', VisualEffectPinSaver(self.pop('pinsaverEffect')))
        self.addEffect('redye', EffectReDye(self, lockCrackerReDyeEffectAckMsg))
        self.addEffect('pinup', EffectPinUp(self, lockCrackerPinUpEffectAckMsg))
        self.addEffect('pinsaver', EffectPinSaver(self, lockCrackerPinSaverEffectAckMsg))
        self.lastClickPos = Vec3(0, 0, 0)
        self.initialize()
        self.gridFrame.reparentTo(self.mainWindow, 2)
        self.mainWindow.stash()
        self.protocol = LockCrackerProtocol()
        self.protocol.relaxedMode = True
        self.numCellsNeededForRemove = 2
        self.securityNodes = []
        self.messageDispatcher.registerHandler(lockCrackerInitMsg, Handler(self.initMsgHandler))
        self.messageDispatcher.registerHandler(lockCrackerPlaceSecurityNodeMsg, Handler(self.placeSecurityNodeMsgHandler))
        self.messageDispatcher.registerHandler(lockCrackerRemoveSecurityNodeMsg, Handler(self.removeSecurityNodeMsgHandler))
        self.messageDispatcher.registerHandler(lockCrackerBoardDeltaMsg, Handler(self.boardDeltaMsgHandler))
        self.messageDispatcher.registerHandler(lockCrackerMutateAckMsg, Handler(self.lockCrackerMutateAckHandler))
        self.debugging = False
        self.mouseOverCellIndex = None
        self.mousePollTask = None
        self.dragStartX = None
        self.dragStartY = None
        self.totalMovementX = 0
        self.totalMovementY = 0
        self.dragging = False
        self.minColumn = 0
        self.maxColumn = self.gameDimensionX - 1
        self.highlightColumnFrame = None
        return

    def destroy(self):
        self.__destroy()
        self.__destroyHighlightSprings()
        MiniGameBase.destroy(self)
        return

    def __cleanupMouseTask(self):
        if self.mousePollTask is not None:
            self.mousePollTask = removeTask(self.mousePollTask)
        return

    def __destroyCell(self, cell):
        if cell:
            cell.destroy()
        return

    def __destroyCells(self, cells):
        for cell in cells:
            self.__destroyCell(cell)

        return

    def __destroyHighlightColumnFrame(self):
        if self.highlightColumnFrame is not None:
            self.highlightColumnFrame.destroy()
            self.highlightColumnFrame = None
        return

    def __hideHighlightSprings(self):
        if self.highlightSpringBottom is not None:
            self.highlightSpringBottom.hide()
        if self.highlightSpringTop is not None:
            self.highlightSpringTop.hide()
        return

    def __destroyHighlightSprings(self):
        if self.highlightSpringBottom is not None:
            self.highlightSpringBottom.removeNode()
            self.highlightSpringBottom = None
        if self.highlightSpringTop is not None:
            self.highlightSpringTop.removeNode()
            self.highlightSpringTop = None
        return

    def __destroySqueezers(self):
        if self.squeezerLeft is not None:
            self.squeezerLeft.removeNode()
            self.squeezerLeft = None
        if self.squeezerRight is not None:
            self.squeezerRight.removeNode()
            self.squeezerRight = None
        return

    def __destroy(self):
        self.__cleanupMouseTask()
        finishAllPendingIntervals(self)
        self.__hideHighlightSprings()
        self.__destroyHighlightColumnFrame()
        if self.grid:
            self.grid.destroy()
        if self.boardPins:
            self.boardPins.destroy()
        if self.pinDisplay:
            self.pinDisplay.reset()
        self.__destroyCells(self.securityNodes)
        self.securityNodes = []
        return

    def initialize(self):
        pinDisplayInfo = self.pop('pinDisplay')
        self.pinDisplay = None
        if pinDisplayInfo:
            self.pinDisplay = LockCrackerPins(pinDisplayInfo)
        MiniGameBase.initialize(self)
        if self.pinDisplay:
            self.pinDisplay.reparentTo(self.mainWindow, 3)
        self.grid = LockCrackerGrid(self.gameDimensionX, self.gameDimensionY, self.stoneDimensionX, self.stoneDimensionY, self.cellFactory, self.gridFrame)
        self.boardPins = LockCrackerPinGrid(self.gameDimensionX, self.gameDimensionY, self.stoneDimensionX, self.stoneDimensionY, self.cellFactory, self.gridFrame)
        if self.gridFrame is not None:
            if self.highlightSpringTop is not None:
                clipPlaneTop = self.gridFrame.attachNewNode(PlaneNode('SpringTopClipPlane'))
                if self.highlightSpringTopClipPlaneOffset:
                    clipPlaneTop.node().setPlane(Plane(*self.highlightSpringTopClipPlaneOffset))
                self.highlightSpringTop.setClipPlane(clipPlaneTop)
            if self.highlightSpringBottom is not None:
                clipPlaneBottom = self.gridFrame.attachNewNode(PlaneNode('SpringBottomClipPlane'))
                if self.highlightSpringBottomClipPlaneOffset:
                    clipPlaneBottom.node().setPlane(Plane(*self.highlightSpringBottomClipPlaneOffset))
                self.highlightSpringBottom.setClipPlane(clipPlaneBottom)
            if self.squeezerLeft is not None:
                self.squeezerLeft.reparentTo(self.mainWindow, 3)
                self.squeezerLeft.hide()
                clipPlaneLeft = self.gridFrame.attachNewNode(PlaneNode('SqueezerLeftClipPlane'))
                if self.squeezerLeftClipPlaneOffset:
                    clipPlaneLeft.node().setPlane(Plane(*self.squeezerLeftClipPlaneOffset))
                self.squeezerLeft.setClipPlane(clipPlaneLeft)
            if self.squeezerRight is not None:
                self.squeezerRight.reparentTo(self.mainWindow, 3)
                self.squeezerRight.hide()
                clipPlaneRight = self.gridFrame.attachNewNode(PlaneNode('SqueezerRightClipPlane'))
                if self.squeezerRightClipPlaneOffset:
                    clipPlaneRight.node().setPlane(Plane(*self.squeezerRightClipPlaneOffset))
                self.squeezerRight.setClipPlane(clipPlaneRight)
            self.clipPlaneTopMW = self.gridFrame.attachNewNode(PlaneNode('GridTopClipPlane'))
            if self.gridTopClipPlaneOffset:
                self.clipPlaneTopMW.node().setPlane(Plane(*self.gridTopClipPlaneOffset))
        return

    def enableStoneClipping(self):
        self.gridFrame.setClipPlane(self.clipPlaneTopMW)
        return

    def disableStoneClipping(self):
        self.gridFrame.clearClipPlane()
        return

    def setStoneDimensions(self, data):
        self.stoneDimensionX = int(data.getX())
        self.stoneDimensionY = int(data.getY())
        LockCrackerCellMoveMixin.stoneDimensionX = self.stoneDimensionX
        LockCrackerCellMoveMixin.stoneDimensionY = self.stoneDimensionY
        return

    def setGameDimensions(self, data):
        self.gameDimensionX = int(data.getX())
        self.gameDimensionY = int(data.getY())
        LockCrackerCellMoveMixin.gameDimensionX = self.gameDimensionX
        LockCrackerCellMoveMixin.gameDimensionY = self.gameDimensionY
        self.gameDimensionXRange = list(range(self.gameDimensionX))
        return

    def setDurationStoneRemove(self, data):
        self.durationStoneRemove = data
        return

    def setDurationStoneShift(self, data):
        self.durationStoneShift = data
        return

    def setStones(self, data):
        self.cellFactory = MiniGameCellFactory(data)
        self.pinStoneType = self.cellFactory.getCellIndexByName('stonePin')
        self.pinPenaltyStoneType = self.cellFactory.getCellIndexByName('stonePenalty')
        return

    def setHighlightColumnTemplate(self, configPath):
        self.highlightColumnTemplate = FrameTemplateVertical(configPath)
        return

    def setHighlightColumnOffset(self, offset):
        self.highlightColumnOffset = offset
        return

    def setHighlightColumnExtraHeight(self, height):
        self.highlightColumnExtraHeight = height
        return

    def setHighlightSpringTop(self, configPath):
        self.highlightSpringTop = TextureModel(configPath)
        return

    def setHighlightSpringTopClipPlaneOffset(self, offset):
        self.highlightSpringTopClipPlaneOffset = offset
        return

    def setGridTopClipPlaneOffset(self, offset):
        self.gridTopClipPlaneOffset = offset
        return

    def setHighlightSpringBottom(self, configPath):
        self.highlightSpringBottom = TextureModel(configPath)
        return

    def setHighlightSpringBottomClipPlaneOffset(self, offset):
        self.highlightSpringBottomClipPlaneOffset = offset
        return

    def __getWidth(self, geom):
        if geom is not None:
            bounds = geom.getTightBounds()
            dimensions = bounds[1] - bounds[0]
            return dimensions[0]
        return 0

    def setSqueezerOffset(self, offset):
        self.squeezerOffset = offset
        return

    def setSqueezerLeft(self, configPath):
        self.squeezerLeft = TextureModel(configPath)
        self.squeezerLeftWidth = self.__getWidth(self.squeezerLeft)
        return

    def setSqueezerRight(self, configPath):
        self.squeezerRight = TextureModel(configPath)
        self.squeezerRightWidth = self.__getWidth(self.squeezerRight)
        return

    def setSqueezerRightClipPlaneOffset(self, offset):
        self.squeezerRightClipPlaneOffset = offset
        return

    def setSqueezerLeftClipPlaneOffset(self, offset):
        self.squeezerLeftClipPlaneOffset = offset
        return

    def setEndAnimWait(self, wait):
        self.endAnimWait = wait
        return

    def setLoseEndAnimSpeed(self, speed):
        self.loseEndAnimSpeed = speed
        return

    def loadSecurityIntroIntervalData(self, data):
        self.securityIntroIntervalMaker = SimpleInterval(buildIntervalName(self, 'securityNodeIntro'), data)
        return

    def loadSecurityOutroIntervalData(self, data):
        self.securityOutroIntervalMaker = SimpleInterval(buildIntervalName(self, 'securityNodeOutro'), data)
        return

    def loadSecurityTriggeredIntervalData(self, data):
        self.securityTriggeredIntervalMaker = SimpleInterval(buildIntervalName(self, 'securityNodeTrigger'), data)
        return

    def infoScreenMsgHandler(self, hasSecurityStones, gameDuration, skillLevel, minigameType, initialScore, numPins, numLocks, numCellsNeededForRemove):
        self.numStages = numLocks
        self.numCellsNeededForRemove = numCellsNeededForRemove
        self.pinDisplay.reset()
        self.squeezerLeft.hide()
        self.squeezerRight.hide()
        MiniGameBase.infoScreenMsgHandler(self, hasSecurityStones, gameDuration, skillLevel, minigameType, initialScore, pins=numPins, locks=numLocks, multipleLocks=numLocks > 1, numCellsNeededForRemove=numCellsNeededForRemove)
        if self.scoreEnhancerProgress:
            self.scoreEnhancerProgress.hide()
        self.score.frame.hide()
        self.score.geom.hide()
        return

    def miniGameStageCompleteMsgHandler(self, finishedStageNumber):
        self.gameFinished = True
        self.__cleanupMouseTask()
        self.setGameState(LockCrackerGame.GAME_STATE_REINIT)
        redoStage = MiniGameBase.miniGameStageCompleteMsgHandler(self, finishedStageNumber)
        if redoStage:
            self.displayGameText('game_finish_loose', TextCatalog.getClienttext('lockCrackerBlockedStage', decodeStringEscape=True))
            self.intervalQueue.add(Sequence(self.clearBoardInterval(), Func(self.sendMiniGameStageCompleteAck)))
        else:
            self.removeNonEmptyIndicesLastRow(Func(self.sendMiniGameStageCompleteAck))
        return redoStage

    def clearBoardInterval(self):
        if self.boardFilled:
            self.boardFilled = False
            removeStones = self.removeStones(self.grid.getNonEmptyIndices())
            removePins = self.removeStones(self.boardPins.getNonEmptyIndices(), self.boardPins)
            return Sequence(Func(self.cleanUpAtEnd), Parallel(removeStones, removePins))
        else:
            return Sequence()
        return

    def lockAllStones(self):
        interval = []
        stoneList = self.grid.getNonEmptyIndices()
        random.shuffle(stoneList)
        for stoneIndex in stoneList:
            interval.append(Wait(self.loseEndAnimSpeed))
            cell = self.grid[stoneIndex]
            interval.append(Func(cell.setCellState, 2))

        interval.append(Wait(self.endAnimWait))
        return Sequence(*interval)

    def gameResultMsgHandler(self, result, deltaSkillPoints, timeBonus, ELOPoints, deltaELOPoints, time, level, bestTime, bestLevel, duelRank, isNewRankScore, opponentTime):
        self.gameFinished = True
        self.releaseHandler(None, None)
        if result == GR_Victory:
            self.removeNonEmptyIndicesLastRow(Func(MiniGameBase.gameResultMsgHandler, self, result, deltaSkillPoints, timeBonus, ELOPoints, deltaELOPoints, time, level, bestTime, bestLevel, duelRank, isNewRankScore, opponentTime))
        else:
            self.intervalQueue.add(self.lockAllStones())
            self.intervalQueue.add(self.clearBoardInterval())
            self.intervalQueue.add(Func(MiniGameBase.gameResultMsgHandler, self, result, deltaSkillPoints, timeBonus, ELOPoints, deltaELOPoints, time, level, bestTime, bestLevel, duelRank, isNewRankScore, opponentTime))
        return

    def removeNonEmptyIndicesLastRow(self, callBackWhenEmpty):
        nonEmptyIndicesLastRow = self.grid.getNonEmptyIndicesLastRow()
        if nonEmptyIndicesLastRow and nonEmptyIndicesLastRow != []:
            (_, removeStoneGroupInterval) = self.removeStoneGroup(nonEmptyIndicesLastRow)
            self.intervalQueue.add(Sequence(removeStoneGroupInterval, Wait(self.endAnimWait), Func(self.removeNonEmptyIndicesLastRow, callBackWhenEmpty)))
        else:
            self.cleanUpAtEnd()
            self.intervalQueue.add(callBackWhenEmpty)
        return

    def cleanUpAtEnd(self):
        self.pinDisplay.stash()
        self.squeezerLeft.hide()
        self.squeezerRight.hide()
        return

    def clearBoardVictoryInterval(self, stones):
        interval = []
        for cell in stones:
            interval.append(self.removeStoneGroup([cell.cellIndex]), Wait(0.1))

        return Sequence(*interval)

    def clearBoardDefeatInterval(self, stones):
        interval = []
        for cell in stones:
            interval.append(self.removeStoneGroup([cell.cellIndex]), Wait(0.1))

        return Sequence(*interval)

    def __validatePackedArray(self, packedArray, expectedSize, minimumValue=None):
        unpackedStones = unpack(packedArray)
        expectedSizeInArray = nextEven(expectedSize)
        if len(unpackedStones) == expectedSizeInArray:
            unpackedStones = unpackedStones[:expectedSize]
            if sorted(unpackedStones, reverse=True)[0] > self.maxStoneIndex:
                logging.error('Error in packed stone array, found too big values: %s', unpackedStones)
                unpackedStones = None
            if minimumValue is not None and sorted(unpackedStones, reverse=True)[0] < minimumValue:
                logging.error('Error in packed stone array, found too small values: %s', unpackedStones)
                unpackedStones = None
            return unpackedStones
        else:
            logging.error('Error in packed stone array, got wrong array size. Expected: %d, but got: %d', expectedSizeInArray, len(unpackedStones))
        return

    def __initBoard(self, maxStoneIndex, numPins, pinsPlusStones):
        self.maxStoneIndex = maxStoneIndex
        if numPins < 0 or numPins > self.gameDimensionX:
            logging.error('Pincount invalid')
        elif len(pinsPlusStones) < numPins * 2:
            logging.error('Error in stone array, array to small!')
        else:
            pins = pinsPlusStones[:numPins * 2]
            stones = pinsPlusStones[numPins * 2:]
            unpackedStonesBoard = self.__validatePackedArray(stones, self.gameDimensionX * self.gameDimensionY)
            if unpackedStonesBoard:
                unpackedStonesBoard = unpackedStonesBoard[:self.gameDimensionX * self.gameDimensionY]
                self.initializeBoard(unpackedStonesBoard)
                self.initializePins(pins)
                self.protocol = LockCrackerProtocol()
                self.protocol.relaxedMode = True
                self.lastClickPos = Vec3(0, 0, 0)
                self.highlightedIndices = []
                self.mouseOverCellIndex = None
                logging.debug('initial Board:')
                logging.debug(str(self))
        return

    def initMsgHandler(self, maxStoneIndex, numPins, pinsPlusStones):
        self.__gameStatePlaying()
        self.gameFinished = False
        self._reinitBoard(maxStoneIndex, numPins, pinsPlusStones)
        MiniGameBase.initMsgHandler(self)
        self.squeezerLeft.show()
        self.squeezerRight.show()
        return

    def _reinitBoard(self, maxStoneIndex, numPins, pinsPlusStones):
        self.boardPins.destroy()
        self.grid.destroy()
        self.pinDisplay.reset()
        self.pinDisplay.unstash()
        base.graphicsEngine.renderFrame()
        base.graphicsEngine.renderFrame()
        self.__initBoard(maxStoneIndex, numPins, pinsPlusStones)
        return

    def __indexInRange(self, index):
        return index >= 0 and index < self.gameDimensionX * self.gameDimensionY

    def mapIndex(self, index):
        if self.dragging:
            if self.__indexInRange(index):
                startColumn = self.dragStartX - self.totalMovementX
                endColumn = self.dragStartX
                (x, y) = self.grid.indexToXY(index)
                sign = 1
                if endColumn >= startColumn:
                    sign = -1
                    isWithin = x >= startColumn and x <= endColumn
                else:
                    sign = 1
                    isWithin = x >= endColumn and x <= startColumn
                if isWithin:
                    if x == startColumn:
                        x = endColumn
                        y = y + self.totalMovementY
                    else:
                        x = x + sign
                    return self.grid.xyToIndex(x, y)
            else:
                logging.error('securtiy node cell index out of range')
        return index

    def placeSecurityNodeMsgHandler(self, index):
        cellIndex = self.mapIndex(index)
        if self.__indexInRange(cellIndex):
            self.__placeSecurityNode(cellIndex)
        else:
            logging.error('securtiy node cell index out of range')
        return

    def removeSecurityNodeMsgHandler(self, index):
        cellIndex = self.mapIndex(index)
        if self.__indexInRange(cellIndex):
            if self.boardPins[cellIndex]:
                self.__removeSecurityNode(cellIndex)
            else:
                logging.warning('Tried to remove a security node, but there was none on the board at given index..')
        else:
            logging.error('securtiy node cell index out of range')
        return

    def boardDeltaMsgHandler(self, numStones, numPins, data):
        self.protocol.receiveBoardDelta(numStones, numPins, data)
        return

    def lockCrackerMutateAckHandler(self, md5):
        self.protocol.receiveMD5(md5)
        return

    def shutDown(self):
        self.__destroy()
        MiniGameBase.shutDown(self)
        if self.pinDisplay:
            self.pinDisplay.unstash()
        return

    def stashChildren(self):
        MiniGameBase.stashChildren(self)
        if self.pinDisplay:
            self.pinDisplay.stash()
        return

    def getFirstCellAndCount(self, cells):
        firstCell = None
        numCells = 0
        for cell in cells:
            if cell is not None:
                numCells += 1
                if firstCell is None:
                    firstCell = cell

        return (
         firstCell, numCells)

    def mouseTaskFunc(self, taskdata):
        if base.mouseWatcherNode.hasMouse() and not self.gameFinished:
            render2dPos = Vec3(base.mouseWatcherNode.getMouseX(), 0, base.mouseWatcherNode.getMouseY())
            mousePos = self.gridFrame.getRelativePoint(render2d, render2dPos)
            xIndex = max(self.minColumn, min(int(mousePos[0] / self.stoneDimensionX), self.maxColumn))
            yIndex = max(0, min(int(mousePos[2] / self.stoneDimensionY), self.grid.height - 1))
            if self.dragStartX is not None and self.dragStartY is not None:
                relativeX = xIndex - self.dragStartX
                relativeY = yIndex - self.dragStartY
                if relativeX != 0 or relativeY != 0:
                    if not self.dragging:
                        self.__destroyHighlightColumnFrame()
                        (firstCell, numCells) = self.getFirstCellAndCount(self.grid.getColumnCells(self.dragStartX))
                        if firstCell is not None and numCells > 0:
                            if self.highlightColumnTemplate:
                                height = numCells * self.stoneDimensionY + self.highlightColumnExtraHeight
                                self.highlightColumnFrame = Frame(templateBorder=self.highlightColumnTemplate, relief=None, frameSize=(0, 0, height, 0), parent=firstCell, pos=self.highlightColumnOffset)
                                self.highlightColumnFrame.setBin('gui-popup', 0)
                            if self.highlightSpringTop and self.highlightSpringBottom:
                                lastCell = self.grid[firstCell.cellIndex + (numCells - 1) * self.gameDimensionX]
                                self.highlightSpringTop.reparentTo(firstCell)
                                self.highlightSpringTop.setPos(-firstCell.stoneDimensionX / 2 + firstCell.stoneDimensionX / 2, 0, -firstCell.stoneDimensionY / 2)
                                self.highlightSpringTop.show()
                                self.highlightSpringBottom.reparentTo(lastCell)
                                self.highlightSpringBottom.setPos(-lastCell.stoneDimensionX / 2 + lastCell.stoneDimensionX / 2, 0, lastCell.stoneDimensionY / 2)
                                self.highlightSpringBottom.show()
                    self.dragging = True
                    if self.highlightedIndices:
                        self.grid.foreach(self.highlightedIndices, LockCrackerCell.highlight, False)
                        self.highlightedIndices = []
                    (relativeX, relativeY) = self.grid.moveColumn(self.grid.xyToIndex(self.dragStartX, self.dragStartY), (relativeX, relativeY), self.minColumn, self.maxColumn)
                    self.totalMovementX += relativeX
                    self.totalMovementY += relativeY
                    self.boardPins.moveColumn(self.grid.xyToIndex(self.dragStartX, self.dragStartY), (relativeX, relativeY), self.minColumn, self.maxColumn)
                    self.pinDisplay.pins.moveColumn(self.dragStartX, (relativeX, relativeY), self.minColumn, self.maxColumn)
                    self.dragStartX = xIndex
                    self.dragStartY = yIndex
        return Task.cont

    def clickHandler(self, cell, mouseWatcher):
        if not self.gameFinished:
            if self.protocol.gameState == self.protocol.NORMAL and self.gameState == self.GAME_STATE_PLAYING:
                if cell and self.mousePollTask is None:
                    self.dragStartX = cell.cellIndex % self.gameDimensionX
                    self.dragStartY = cell.cellIndex // self.gameDimensionX
                    self.totalMovementX = 0
                    self.totalMovementY = 0
                    (self.minColumn, self.maxColumn) = self.grid.getMinMaxColumnIndexForMoving()
                    self.__cleanupMouseTask()
                    self.mousePollTask = createTask(self.mouseTaskFunc)
            elif self.gameState == self.GAME_STATE_SELECTION:
                self.__cleanupMouseTask()
                self.selectingCompletedHandler(cell.cellIndex)
        return

    def releaseHandler(self, cell, mouseWatcher):
        if not self.gameFinished:
            if self.gameState == self.GAME_STATE_PLAYING:
                if self.dragging:
                    self.__destroyHighlightColumnFrame()
                    self.__hideHighlightSprings()
                    if self.totalMovementX != 0 or self.totalMovementY != 0:
                        startColumn = self.dragStartX - self.totalMovementX
                        endColumn = self.dragStartX
                        self.logBoard()
                        self.protocol.transmitMoveColumn(startColumn, endColumn, -self.totalMovementY, self.getMd5())
                    cellIndex = self.dragStartY * self.gameDimensionX + self.dragStartX
                    if self.grid[cellIndex] is not None:
                        self.__highLightCells(cellIndex)
                elif cell:
                    if self.mouseOverCellIndex == cell.cellIndex and self.protocol.getState() == LockCrackerProtocol.NORMAL:
                        self.clickIntoGrid(cell.cellIndex)
                    else:
                        logging.warning('losing click, because the client still waits for a server ack')
                self.dragStartX = None
                self.dragStartY = None
                self.totalMovementX = 0
                self.totalMovementY = 0
                self.__cleanupMouseTask()
                self.dragging = False
            elif self.gameState == self.GAME_STATE_EFFECT_FINISHED:
                self.__gameStatePlaying()
            elif self.gameState == self.GAME_STATE_RUNNING_EFFECT:
                self.setGameState(self.GAME_STATE_MOUSE_RELEASED)
        return

    def withinHandler(self, cell, mouseWatcher):
        if not self.gameFinished:
            if cell:
                self.mouseOverCellIndex = cell.cellIndex
            else:
                self.mouseOverCellIndex = None
            if self.gameState == LockCrackerGame.GAME_STATE_PLAYING:
                if not self.dragging:
                    self.__highLightCells(cell.cellIndex)
            else:
                SelectionLogicMixin.enterStoneCallBack(self, cell, mouseWatcher, highLightCells=False)
        return

    def __highLightCells(self, cellIndex):
        indexList = self.findCollapsable(cellIndex)
        indexList.sort()
        self.grid.foreach(self.highlightedIndices, LockCrackerCell.highlight, False)
        self.highlightedIndices = indexList
        if indexList:
            self.grid.foreach(indexList, LockCrackerCell.highlight, True)
        return

    def withoutHandler(self, cell, mouseWatcher):
        if self.gameState == LockCrackerGame.GAME_STATE_PLAYING:
            if not self.dragging:
                indexList = self.findCollapsable(cell.cellIndex)
                indexList.sort()
                if indexList != self.highlightedIndices:
                    self.grid.foreach(indexList, LockCrackerCell.highlight, False)
                elif cell.cellIndex == self.mouseOverCellIndex:
                    self.grid.foreach(self.highlightedIndices, LockCrackerCell.highlight, False)
                    self.highlightedIndices = []
            self.mouseOverCellIndex = None
        else:
            SelectionLogicMixin.leaveStoneCallBack(self, cell, mouseWatcher)
        return

    def __startInterval(self, cells, intervalMaker):
        for cell in cells:
            intervalMaker.interval(cell).start()

        return

    def __placeSecurityNode(self, cellIndex):
        if self.boardPins[cellIndex]:
            logging.warning('Placing a security node on top of another pin!')
            self.boardPins[cellIndex].destroy()
        if not self.grid[cellIndex]:
            logging.warning('Placing a security node on an empty cell!')
        self.boardPins.addNewCell(self.pinPenaltyStoneType, cellIndex)
        self.__startInterval([self.boardPins[cellIndex]], self.securityIntroIntervalMaker)
        self.playSound('securityStoneAppears')
        return

    def __removeSecurityNode(self, cellIndex):
        self.__startInterval([self.boardPins[cellIndex]], self.securityOutroIntervalMaker)
        self.boardPins[cellIndex] = None
        return

    def initializeBoard(self, stones):
        for (index, stoneIndex) in enumerate(stones):
            if stoneIndex > 0:
                self.grid.addNewCell(stoneIndex, index, clickCallback=self.clickHandler, releaseCallback=self.releaseHandler, withinCallback=self.withinHandler, withoutCallback=self.withoutHandler)
            else:
                self.grid[index] = None

        self.updateSqueezers()
        return

    def initializePins(self, pins):
        stoneIndex = 7
        for cellIndex in pins[0:len(pins):2]:
            self.boardPins.addNewCell(self.pinStoneType, cellIndex)

        self.updatePinDisplay()
        return

    def updatePinDisplay(self):
        self.intervalQueue.add(self.pinDisplay.setUnusedPins(self.boardPins.findColumnsWithoutPinOfType(self.pinStoneType)))
        return

    def updateSqueezers(self):
        (minColumn, maxColumn) = self.grid.getMinMaxColumnIndexForMoving()
        minColumn = min(minColumn, int(self.grid.width // 2) + 1)
        maxColumn = max(maxColumn, int(self.grid.width // 2))
        if self.squeezerLeft:
            self.squeezerLeft.setPos(Vec3(-self.squeezerLeftWidth + minColumn * self.grid.cellSizeX, 0, 0) + self.squeezerOffset)
        if self.squeezerRight:
            self.squeezerRight.setPos(Vec3(self.squeezerRightWidth + (maxColumn + 1) * self.grid.cellSizeX, 0, 0) + self.squeezerOffset)
        return

    def __findRecursive(self, index, collapseColor):
        cell = self.grid[index]
        if cell and not cell.found and cell.stoneType == collapseColor:
            cell.found = True
            self.foundList.append(index)
            for offset in [Vec2(1, 0), Vec2(-1, 0), Vec2(0, 1), Vec2(0, -1)]:
                neighborIndex = self.grid.neighbor(index, offset)
                if neighborIndex is not None:
                    self.__findRecursive(neighborIndex, collapseColor)

        return

    def findCollapsable(self, index):
        self.foundList = []
        cell = self.grid[index]
        if cell:
            collapseColor = cell.stoneType
            self.__findRecursive(index, collapseColor)
        for cell in self.foundList:
            self.grid[cell].found = False

        if len(self.foundList) < self.numCellsNeededForRemove:
            self.foundList = []
        return self.foundList

    def removeStones(self, indexList, grid=None):
        if not grid:
            grid = self.grid
        removeIntervals = []
        for cellIndex in indexList:
            cell = grid[cellIndex]
            self.lastRemovedStoneColor = cell.stoneType
            removeIntervals.append(cell.removeInterval(self.durationStoneRemove))
            grid[cellIndex] = None

        return Parallel(*removeIntervals)

    def removeFreePins(self):
        freedPinIndices = []
        freedPins = []
        for (index, pin) in enumerate(self.boardPins):
            if pin:
                if not self.grid[index]:
                    freedPinIndices.append(index)
                    freedPins.append(self.boardPins[index])
                    self.boardPins[index] = None

        return (
         freedPins, freedPinIndices)

    def removeSecurityPins(self, freePins):
        intervals = []
        for pin in reversed(freePins):
            if pin.stoneType == self.pinPenaltyStoneType:
                intervals.append(self.securityTriggeredIntervalMaker.interval(pin))

        if len(freePins) > 0:
            intervals.append(Func(self.playSound, 'solvePin'))
        return Parallel(*intervals)

    def removeStoneGroup(self, stoneGroup):
        dropHeights = [i for i in range(self.grid.width)]
        dropPinInterval = self.boardPins.dropColumns(self.durationStoneShift, dropHeights)
        removeInterval = self.removeStones(stoneGroup)
        dropInterval = self.grid.dropStones(self.durationStoneShift)
        (freePins, freePinIndices) = self.removeFreePins()
        removeSecurityPinsInterval = self.removeSecurityPins(freePins)
        shiftIntervals = []
        emptyColumns = self.grid.findEmptyColumns()
        if emptyColumns != []:
            shiftIntervals = [
             Func(self.playSound, 'fieldSolved'),
             self.grid.shiftStonesRight(emptyColumns, self.durationStoneShift),
             self.grid.shiftStonesLeft(emptyColumns, self.durationStoneShift),
             self.boardPins.shiftStonesRight(emptyColumns, self.durationStoneShift),
             self.boardPins.shiftStonesLeft(emptyColumns, self.durationStoneShift)]
        removeStoneGroupInterval = Sequence(Func(self.playSound, 'solveColor'), Parallel(removeInterval, removeSecurityPinsInterval), Parallel(dropInterval, dropPinInterval, self.pinDisplay.updateSolvedPins(freePins, self.pinStoneType)), Parallel(*shiftIntervals), Func(self.updatePinDisplay), Func(self.__gameStatePlaying), Func(self.updateSqueezers))
        return (
         freePinIndices, removeStoneGroupInterval)

    def clickIntoGrid(self, index):
        if not self.gameFinished:
            if index >= 0 and index < self.gameDimensionX * self.gameDimensionY:
                stones = self.findCollapsable(index)
                if stones != []:
                    self.highlightedIndices = []
                    self.lastClickPos = Vec3(*index2Pos(index, self.gameDimensionX, self.stoneDimensionX, self.stoneDimensionY)) + Vec3(self.stoneDimensionX / 2.0, 0, self.stoneDimensionY / 2.0)
                    self.setGameState(LockCrackerGame.GAME_STATE_RUNNING_EFFECT)
                    (freePinIndices, removeStoneGroupInterval) = self.removeStoneGroup(stones)
                    self.intervalQueue.add(removeStoneGroupInterval)
                    self.logBoard()
                    self.protocol.transmitClick(index, stones, freePinIndices, self.getMd5())
                    if self.debugging == True:
                        print(str(self) + '\n\n')
                else:
                    self.playSound('notSolveAble')
            else:
                logging.error('index passed in was out of range - ignoring')
        return

    def getMd5(self):
        array = ''
        for cell in self.grid:
            if cell is None:
                array += chr(0)
            else:
                array += chr(cell.stoneType)

        pinArray = ''
        securityPinArray = ''
        for cell in self.boardPins:
            if cell is not None:
                if cell.stoneType == self.pinStoneType:
                    pinArray += chr(cell.cellIndex)
                else:
                    securityPinArray += chr(cell.cellIndex)

        return MD5(array + pinArray + securityPinArray)

    def logBoard(self):
        array = []
        for cell in self.grid:
            if cell is None:
                array.append(0)
            else:
                array.append(cell.stoneType)

        pinArray = []
        securityPinArray = []
        for cell in self.boardPins:
            if cell is not None:
                if cell.stoneType == self.pinStoneType:
                    pinArray.append(cell.cellIndex)
                else:
                    securityPinArray.append(cell.cellIndex)

        logging.debug('boardstate: %s  pins: %s  securityPins: %s ', str(array), str(pinArray), str(securityPinArray))
        return

    def startSelecting(self, callBack=None, selectionCallBack=None, effectName=None, markingColorScaleCallback=None):
        self.__cleanupMouseTask()
        if self.protocol.getState() == LockCrackerProtocol.NORMAL:
            self.setGameState(LockCrackerGame.GAME_STATE_SELECTION)
            SelectionLogicMixin.startMarking(self, 0, callBack=callBack, selectionCallBack=selectionCallBack, effectName=effectName, markingColorScaleCallback=markingColorScaleCallback)
        return

    def stopSelecting(self):
        SelectionLogicMixin.stopMarking(self)
        if self.gameState == LockCrackerGame.GAME_STATE_SELECTION:
            self.__gameStatePlaying()
        return

    def selectingCompletedHandler(self, index):
        ret = self.markingCompletedHandler(index)
        if ret:
            self.setGameState(self.GAME_STATE_RUNNING_EFFECT)
        return

    def setGameStateAfterEffect(self):
        if self.gameState == self.GAME_STATE_MOUSE_RELEASED:
            self.__gameStatePlaying()
        else:
            self.setGameState(self.GAME_STATE_EFFECT_FINISHED)
        return

    def finishRunningEffect(self):
        return

    def __gameStatePlaying(self):
        self.setGameState(self.GAME_STATE_PLAYING)
        if not self.dragging and self.mouseOverCellIndex is not None:
            self.__highLightCells(self.mouseOverCellIndex)
        return

    def setGameState(self, state):
        self.gameState = state
        return

    def rejectEffectCallback(self, effect):
        self.__gameStatePlaying()
        return


# return  # was bare module-level return

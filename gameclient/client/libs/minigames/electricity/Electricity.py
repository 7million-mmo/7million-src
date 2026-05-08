# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\electricity\Electricity.pyo
# Compiled at: 2009-12-01 03:22:36
import logging
from direct.interval.IntervalGlobal import Sequence, Parallel, Func, Wait
from panda3d.core import Vec2
from panda3d.core import Texture
from proto.framework.pcast import cast
from proto.framework.TextCatalog import TextCatalog
from proto.framework.Service import Command
from proto.gui.OrderedGeom import OrderedGeom
from client.libs.network.MessageDispatcher import MessageDispatcher
from client.libs.network.Protocol import electricityInitMsg, electricityInfoScreenMsg, electricityChipCurrentMsg
from client.libs.network.Protocol import electricityMoveChipRejectMsg, electricityDeadEndMsg
from client.libs.network.Protocol import electricityMoveChipMsg, electricityTurnerEffectAckMsg, electricityRemoveFuseEffectAckMsg, electricitySlowdownEffectAckMsg
from client.libs.network.ProtocolDatatypes import Byte
from client.libs.network.Message import MessageOut
from client.libs.network.Handler import Handler
from client.libs.minigames.core.MiniGameBase import MiniGameBase
from client.libs.minigames.core.SelectionLogicMixin import SelectionLogicMixin
from client.libs.minigames.core.MiniGameDisplay import MiniGameDisplay
from client.libs.minigames.core.ProgressBar import ProgressBar
from client.libs.minigames.core.SimpleInterval import SimpleInterval, finishAllPendingIntervals, buildIntervalName
from client.libs.minigames.core.MiniGameCellFactory import MiniGameCellFactory
from client.libs.minigames.effects.VisualEffectTesla import VisualEffectTesla
from client.libs.minigames.electricity.ElectricityGrid import ElectricityGrid
from client.libs.minigames.electricity.ElectricityCell import ElectricityCell
from client.libs.minigames.effects.EffectTurner import EffectTurner
from client.libs.minigames.effects.EffectSlowdown import EffectSlowdown
from client.libs.minigames.effects.EffectRemoveFuse import EffectRemoveFuse
from client.libs.minigames.effects.VisualEffectTurner import VisualEffectTurner
from client.libs.minigames.effects.VisualEffectSlowdown import VisualEffectSlowdown
from client.libs.minigames.effects.VisualEffectRemoveFuse import VisualEffectRemoveFuse

class ElectricityGame(MiniGameBase, SelectionLogicMixin):
    GAME_STATE_EMPTYBOARD = 0
    GAME_STATE_PLAYING = 1
    GAME_STATE_SELECTION = 2
    GAME_STATE_RUNING_EFFECT = 4
    GAME_STATE_REINIT = 5

    def __init__(self, configPath, messageDispatcher, scrollingGameTextManager, miniGameUnitFrame):
        self.gameState = ElectricityGame.GAME_STATE_EMPTYBOARD
        self.backGroundImages = []
        self.gridFrame = None
        self.grid = None
        self.__moveKeyPressed = False
        self.__isDragging = False
        self.__currentCell = None
        self.__withinCellIndex = []
        self.__moveToCellIndex = None
        self.__dragStartCellIndex = None
        self.moveAnimationTime = 0.1
        self.progressBar = None
        self.progressTexture = ''
        self.progressPos = Vec2(0, 0)
        self.flowStartTime = None
        self.flowDuration = 0
        self.gameDuration = None
        self.pauseDuration = None
        self.maskCurve = None
        self.maskCurveFull = None
        self.maskCurveAnims = 16
        self.maskStraight = None
        self.maskStraightFull = None
        self.maskStraightAnims = 16
        self.maskFuseCurve = None
        self.maskFuseCurveFull = None
        self.maskFuseCurveAnims = 16
        self.maskFuseStraight = None
        self.maskFuseStraightFull = None
        self.maskFuseStraightAnims = 16
        self.maskStart = None
        self.maskStartFull = None
        self.maskStartAnims = 8
        self.maskEnd = None
        self.maskEndAnims = 2
        self.maskEndFull = None
        self.flowOutAnimationTime = 0.2
        self.deadEndAnimInterval = None
        self.boardFadeOutAnimationIntervalMaker = None
        self.startFlowPositions = None
        self.endFlowPositions = None
        self.chipFlowPositions = None
        self.fuseFlowPositions = None
        self.currentFlowStartTime = None
        SelectionLogicMixin.__init__(self)
        MiniGameBase.__init__(self, configPath, messageDispatcher, scrollingGameTextManager, miniGameUnitFrame)
        self.addVisualEffect('Tesla', VisualEffectTesla(self.pop('teslaEffect')))
        self.addVisualEffect('Turner', VisualEffectTurner(self.pop('turnerEffect')))
        self.addVisualEffect('RemoveFuse', VisualEffectRemoveFuse(self.pop('scramblerEffect')))
        self.addVisualEffect('Slowdown', VisualEffectSlowdown(self.pop('slowdownEffect')))
        self.addEffect('turner', EffectTurner(self, electricityTurnerEffectAckMsg))
        self.addEffect('removefuse', EffectRemoveFuse(self, electricityRemoveFuseEffectAckMsg))
        self.addEffect('slowdown', EffectSlowdown(self, electricitySlowdownEffectAckMsg))
        self.initialize()
        self.messageDispatcher.registerHandler(electricityInitMsg, Handler(self.initMsgHandler))
        self.messageDispatcher.registerHandler(electricityInfoScreenMsg, Handler(self.infoScreenMsgHandler))
        self.messageDispatcher.registerHandler(electricityChipCurrentMsg, Handler(self.electricityChipCurrentMsgHandler))
        self.messageDispatcher.registerHandler(electricityMoveChipRejectMsg, Handler(self.electricityMoveChipRejectMsgHandler))
        self.messageDispatcher.registerHandler(electricityDeadEndMsg, Handler(self.electricityDeadEndMsgHandler))
        self.messageDispatcher.registerHandler(electricitySlowdownEffectAckMsg, Handler(self.doSlowdown))
        self.addCommand(Command('moveKeyDown', self.__moveKeyDown))
        self.addCommand(Command('moveKeyUp', self.__moveKeyUp))
        self.clearBoard()
        return

    def destroy(self):
        finishAllPendingIntervals(self)
        self.__finishDeadEndAnimInterval()
        self.clearBoard()
        MiniGameBase.destroy(self)
        return

    def initialize(self):
        self.cellFactory = MiniGameCellFactory(self.pop('stones'))
        MiniGameBase.initialize(self)
        self.progressBar = ProgressBar(self.progressTexture, self.progressPos, self.progressLength, parent=self.mainWindow)
        self.progressBar.reparentTo(self.mainWindow, 4)
        self.progressBar.frame.hide()
        return

    def doSlowdown(self, serial, speed, duration, progress, cellIndex):
        cell = self.grid[cellIndex]
        cell.changeFlowTime(speed, duration / 1000.0)
        self.applyVisualEffect('Slowdown', self, speed, None, cellIndex)
        return

    def __loadMaskTexture(self, texturePath):
        try:
            texture = loader.loadTexture(texturePath, texturePath)
            if texture:
                texture.setMagfilter(Texture.FTLinear)
                texture.setMinfilter(Texture.FTLinearMipmapLinear)
            else:
                logging.warning("%s.__loadMaskTexture texture '%s' not available", self.__class__.__name__, texturePath)
        except IOError:
            texture = None
            logging.warning("%s.__loadMaskTexture texture '%s' not available", self.__class__.__name__, texturePath)

        return texture

    def setMoveAnimationTime(self, data):
        self.moveAnimationTime = data
        return

    def setCellSize(self, data):
        self.cellSizeX = int(data.getX())
        self.cellSizeY = int(data.getY())
        return

    def setProgressPos(self, pos):
        self.progressPos = pos
        return

    def setProgressLength(self, length):
        self.progressLength = length
        return

    def setProgressTexture(self, texture):
        self.progressTexture = texture
        return

    def setMaskCurve(self, texturePath):
        self.maskCurve = self.__loadMaskTexture(texturePath)
        return

    def setMaskCurveFull(self, texturePath):
        self.maskCurveFull = self.__loadMaskTexture(texturePath)
        return

    def setMaskCurveAnims(self, value):
        self.maskCurveAnims = value
        return

    def setMaskStraight(self, texturePath):
        self.maskStraight = self.__loadMaskTexture(texturePath)
        return

    def setMaskStraightFull(self, texturePath):
        self.maskStraightFull = self.__loadMaskTexture(texturePath)
        return

    def setMaskStraightAnims(self, value):
        self.maskCurveAnims = value
        return

    def setMaskFuseCurve(self, texturePath):
        self.maskFuseCurve = self.__loadMaskTexture(texturePath)
        return

    def setMaskFuseCurveFull(self, texturePath):
        self.maskFuseCurveFull = self.__loadMaskTexture(texturePath)
        return

    def setMaskFuseCurveAnims(self, value):
        self.maskFuseCurveAnims = value
        return

    def setMaskFuseStraight(self, texturePath):
        self.maskFuseStraight = self.__loadMaskTexture(texturePath)
        return

    def setMaskFuseStraightFull(self, texturePath):
        self.maskFuseStraightFull = self.__loadMaskTexture(texturePath)
        return

    def setMaskFuseStraightAnims(self, value):
        self.maskFuseCurveAnims = value
        return

    def setMaskStart(self, texturePath):
        self.maskStart = self.__loadMaskTexture(texturePath)
        return

    def setMaskStartFull(self, texturePath):
        self.maskStartFull = self.__loadMaskTexture(texturePath)
        return

    def setMaskStartAnims(self, value):
        self.maskStartAnims = value
        return

    def setMaskEnd(self, texturePath):
        self.maskEnd = self.__loadMaskTexture(texturePath)
        return

    def setMaskEndAnims(self, value):
        self.maskEndAnims = value
        return

    def setMaskEndFull(self, texturePath):
        self.maskEndFull = self.__loadMaskTexture(texturePath)
        return

    def loadChipFlowPositionsData(self, data):
        self.chipFlowPositions = {}
        for (key, value) in list(data.items()):
            castedKey = cast(key)
            self.chipFlowPositions[castedKey] = cast(value)

        return

    def loadFuseFlowPositionsData(self, data):
        self.fuseFlowPositions = {}
        for (key, value) in list(data.items()):
            castedKey = cast(key)
            self.fuseFlowPositions[castedKey] = cast(value)

        return

    def loadStartFlowPositionsData(self, data):
        self.startFlowPositions = {}
        for (key, value) in list(data.items()):
            castedKey = cast(key)
            self.startFlowPositions[castedKey] = cast(value)

        return

    def loadEndFlowPositionsData(self, data):
        self.endFlowPositions = {}
        for (key, value) in list(data.items()):
            castedKey = cast(key)
            self.endFlowPositions[castedKey] = cast(value)

        return

    def setFlowOutAnimationTime(self, value):
        self.flowOutAnimationTime = value
        return

    def setFlowHeadGeom(self, data):
        if data:
            self.flowHeadGeom = OrderedGeom(data).geom
            self.flowHeadGeom.setBin('gui-popup', 0)
        return

    def loadBoardFadeOutAnimationData(self, data):
        self.boardFadeOutAnimationIntervalMaker = SimpleInterval(buildIntervalName(self, 'boardFadeOut'), data)
        return

    def infoScreenMsgHandler(self, hasSecurityStones, gameDuration, skillLevel, minigameType, initialScore, numStages, flowStartTime, pauseDuration, flowDuration, numFuses):
        self.numStages = numStages
        self.gameDuration = gameDuration
        self.numFuses = numFuses
        self.pauseDuration = pauseDuration
        self.flowStartTime = flowStartTime
        self.flowDuration = flowDuration / 1000.0
        MiniGameBase.infoScreenMsgHandler(self, hasSecurityStones, gameDuration, skillLevel, minigameType, initialScore, numFuses=numFuses, flowDuration=self.flowDuration, pauseDuration=pauseDuration, numLevels=numStages, fuseStones=numFuses > 0)
        return

    def timeLeftMsgHandler(self, time):
        if self.progressBar:
            progressToFlow = 0
            if self.flowStartTime and self.currentFlowStartTime and self.currentFlowStartTime >= 0:
                progressToFlow = float(self.currentFlowStartTime) / float(self.flowStartTime)
                self.currentFlowStartTime -= 1
            self.progressBar.update(progressToFlow)
        MiniGameBase.timeLeftMsgHandler(self, time)
        return

    def initMsgHandler(self, width, height, initialData):
        self.clearBoard()
        self.buildBoard(width, height, initialData)
        MiniGameBase.initMsgHandler(self)
        startCell = self.grid.getStartCell()
        if startCell and not startCell.isEmpty():
            startCell.setCellState(1)
        if self.progressBar:
            self.progressBar.update(1.0)
            self.progressBar.frame.show()
        self.currentFlowStartTime = self.flowStartTime
        self.gameState = ElectricityGame.GAME_STATE_PLAYING
        return

    def electricityChipCurrentMsgHandler(self, cellIndex, pins, flowDuration):
        startPin = pins & 15
        endPin = pins >> 4 & 15
        self.__doFlowAnim(cellIndex, startPin, endPin, flowDuration / 1000.0)
        if self.__isDragging:
            flowRelevant1 = self.grid.isCellFlowRelevant(self.__currentCell.cellIndex)
            flowRelevant2 = self.grid.isCellFlowRelevant(self.__dragStartCellIndex)
            if (flowRelevant1 or flowRelevant2) and self.__dragStartCellIndex != self.__currentCell.cellIndex:
                MessageOut(electricityMoveChipMsg, Byte(self.__dragStartCellIndex), Byte(self.__currentCell.cellIndex))
                self.__dragStartCellIndex = self.__currentCell.cellIndex
        return

    def __doFlowAnim(self, cellIndex, startPin, endPin, flowDuration, playSound=True):
        self.__finishDeadEndAnimInterval(True)
        if self.__isDragging and cellIndex == self.__dragStartCellIndex:
            self.__moveToCellIndex = cellIndex
            self.__moveCell()
        if self.__currentCell is not None and self.__currentCell.cellIndex == cellIndex:
            self.__currentCell.highlight(False)
            self.__currentCell = None
            if self.__isDragging:
                self.__isDragging = False
        flowGeoms = self.cellFactory.getCellByName('flow')
        if self.lastFlowCellIndex is not None:
            lastFlowCell = self.grid[self.lastFlowCellIndex]
            if lastFlowCell and not lastFlowCell.isEmpty():
                if lastFlowCell.flowGeom is None:
                    lastFlowCell.startFlow(startPin, endPin, flowDuration, flowGeoms[0], self.maskCurve, self.maskCurveAnims, self.maskStraight, self.maskStraightAnims, self.maskFuseCurve, self.maskFuseCurveAnims, self.maskFuseStraight, self.maskFuseStraightAnims, self.maskStart, self.maskStartAnims, self.maskEnd, self.maskEndAnims, self.chipFlowPositions, self.fuseFlowPositions, self.startFlowPositions, self.endFlowPositions, self.flowHeadGeom, self.__flowAnimFinish)
                lastFlowCell.setEndAnim(self.maskCurveFull, self.maskStraightFull, self.maskFuseCurveFull, self.maskFuseStraightFull, self.maskStartFull, self.maskEndFull)
        cell = self.grid[cellIndex]
        self.lastFlowCellIndex = cellIndex
        if cell.isEmpty() or flowGeoms is None or len(flowGeoms) < 1 or self.maskCurve is None or self.maskStraight is None:
            logging.warning('flowGeom not loaded correctly')
        else:
            if playSound:
                if cell.isStart():
                    cell.setCellState(0)
                    self.playSound('startFlow')
                elif cell.isFuse():
                    if self.__allFusesFlown():
                        self.playSound('allfusesFlown')
                        endCell = self.grig.getEndCell()
                        if endCell:
                            if not startCell.isEmpty():
                                endCell.setCellState(1)
                        else:
                            self.playSound('allfusesFlown')
                        cell.highlight(True)
                cell.startFlow(startPin, endPin, flowDuration, flowGeoms[0], self.maskCurve, self.maskCurveAnims, self.maskStraight, self.maskStraightAnims, self.maskFuseCurve, self.maskFuseCurveAnims, self.maskFuseStraight, self.maskFuseStraightAnims, self.maskStart, self.maskStartAnims, self.maskEnd, self.maskEndAnims, self.chipFlowPositions, self.fuseFlowPositions, self.startFlowPositions, self.endFlowPositions, self.flowHeadGeom, self.__flowAnimFinish)
            else:
                logging.warning('electricityChipCurrentMsgHandler, got wrong cellIndex %s (race condition!!!)', cellIndex)
                logging.warning('Grid board: %s', str(self.grid.getAllStoneTypes()))
            return

    def __flowAnimFinish(self, currentCell, startPin):
        if currentCell.isEnd():
            currentCell.setEndAnim(self.maskCurveFull, self.maskStraightFull, self.maskFuseCurveFull, self.maskFuseStraightFull, self.maskStartFull, self.maskEndFull)
            self.applyVisualEffect('Tesla', currentCell)
        return

    def __allFusesFlown(self):
        ret = True
        idx = 0
        while ret and idx < len(self.grid):
            cell = self.grid[idx]
            if cell and not cell.isEmpty() and cell.isFuse():
                ret = ret & cell.isFlown()
            idx += 1

        return ret

    def scoreMsgHandler(self, score):
        MiniGameBase.scoreMsgHandler(self, score)
        self.score.update(score)
        self.playSound('score')
        return

    def gameResultMsgHandler(self, result, deltaSkillPoints, timeBonus, ELOPoints, deltaELOPoints, time, level, bestTime, bestLevel, duelRank, isNewRankScore, opponentTime):
        self.progressBar.frame.hide()
        MiniGameBase.gameResultMsgHandler(self, result, deltaSkillPoints, timeBonus, ELOPoints, deltaELOPoints, time, level, bestTime, bestLevel, duelRank, isNewRankScore, opponentTime)
        return

    def addCellFromCellCode(self, idx, cellCode):
        (stoneType, stoneGroupID, stonePins, flown) = self.__decodeCellParams(cellCode)
        if self.__currentCell is not None and self.__currentCell.cellIndex == idx:
            self.__currentCell = None
            if self.__isDragging:
                self.__isDragging = False
        self.grid.addNewCell(stoneType, stoneGroupID, stonePins, idx, clickCallback=self.selectStoneCallBack, withinCallback=self.enterStoneCallBack, withoutCallback=self.leaveStoneCallBack)
        if flown:
            return idx
        return

    def electricityMoveChipRejectMsgHandler(self, currentData):
        self.lastFlowCellIndex = None
        flow = []
        for (idx, cellCode) in enumerate(currentData):
            if cellCode != self.grid[idx].getEncoding():
                self.grid.removeCell(idx)
                flowIdx = self.addCellFromCellCode(idx, cellCode)
                if flowIdx:
                    flow.append(idx)

        cell = self.grid.getStartCell()
        flowCell = None
        while cell is not None:
            if cell.cellIndex in flow:
                flow.remove(cell.cellIndex)
                flowCell = None
                if cell.isStart():
                    startPin = 0
                    endPin = {1: 0, 2: 1, 4: 2, 8: 3}[cell.stonePins]
                    flowCell = cell
                elif cell.isEnd():
                    startPin = 0
                    endPin = {1: 0, 2: 1, 4: 2, 8: 3}[cell.stonePins]
                    flowCell = cell
                elif not cell.isEmpty():
                    outPins = cell.stonePins ^ 1 << startPin
                    endPin = {1: 0, 2: 1, 4: 2, 8: 3}[outPins]
                    flowCell = cell
                else:
                    logging.error('%s.electricityMoveChipRejectMsgHandler there is an empty flow cell (index: %s).', self.__class__.__name__, cell.cellIndex)
                if flowCell:
                    isLastTime = len(flow) < 1
                    self.__doFlowAnim(flowCell.cellIndex, startPin, endPin, self.flowDuration, isLastTime)
                    if not isLastTime:
                        flowCell.setEndAnim(self.maskCurveFull, self.maskStraightFull, self.maskFuseCurveFull, self.maskFuseCurveFull, self.maskStartFull, self.maskEndFull)
            elif flowCell is not None and len(flow) < 1:
                flowCell.setEndAnim(self.maskCurveFull, self.maskStraightFull, self.maskFuseCurveFull, self.maskFuseCurveFull, self.maskStartFull, self.maskEndFull)
                flowCell = None
            endPin = cell.getEndPin()
            if not cell.isFlown():
                cell = None
            if not (cell is None or cell.isEmpty() or cell.isEnd()):
                startPin = {0: 2, 1: 3, 2: 0, 3: 1}[endPin]
                cell = self.grid.getNextFlowCell(cell, endPin, forceFlown=False)

        if len(flow) > 0:
            logging.error('%s.electricityMoveChipRejectMsgHandler there are cells with a flow standing outside. (%s)', self.__class__.__name__, str(flow))
        return

    def electricityDeadEndMsgHandler(self):
        cell = self.grid.getStartCell()
        if cell:
            deltaTime = (cell.numFlowTypes - 2) / (self.pauseDuration / 1000.0)
            anims = []
            anims.append(Parallel(Func(self.grid.changeFlowAnimType, 1), Func(self.playSound, 'deadEnd')))
            for i in range(2, cell.numFlowTypes):
                anims.append(Wait(deltaTime))
                anims.append(Func(self.grid.changeFlowAnimType, i))

            anims.append(Func(self.__finishDeadEndAnimInterval))
            self.deadEndAnimInterval = Sequence(*anims)
            self.deadEndAnimInterval.start()
        return

    def __finishDeadEndAnimInterval(self, reset=False):
        if self.deadEndAnimInterval:
            if self.deadEndAnimInterval.isPlaying() and self.grid:
                cell = self.grid.getStartCell()
                if not reset:
                    currentgetAnimType = cell.getCurrentFlowAnimType()
                self.deadEndAnimInterval.finish()
                if not reset:
                    self.grid.changeFlowAnimType(currentgetAnimType)
            self.deadEndAnimInterval = None
        if reset:
            self.grid.changeFlowAnimType(0)
        return

    def miniGameStageCompleteMsgHandler(self, finishedStageNumber):
        self.gameState = ElectricityGame.GAME_STATE_REINIT
        self.progressBar.frame.hide()
        MiniGameBase.miniGameStageCompleteMsgHandler(self, finishedStageNumber)
        self.intervalQueue.add(Sequence(self.generateClearBoardInterval(), Func(self.sendMiniGameStageCompleteAck)))
        return

    def _generateClearBoardInterval(self):
        if self.boardFadeOutAnimationIntervalMaker:
            return Sequence(self.boardFadeOutAnimationIntervalMaker.interval(self.gridFrame), Func(self.clearBoard))
        else:
            return Func(self.clearBoard)
        return

    def __decodeCellParams(self, cellCode):
        prefixMapping = {1: 'chip', 2: 'fuse', 3: 'start', 4: 'end', 5: 'blocker'}
        stoneGroupID = cellCode >> 4 & 7
        flown = cellCode >> 7 & 1
        stonePins = cellCode & 15
        stonePrefix = prefixMapping.get(stoneGroupID, None)
        stoneType = 0
        if stonePrefix:
            stoneName = stonePrefix + '%02d' % stonePins
            stoneType = self.cellFactory.getCellIndexByName(stoneName)
        return (
         stoneType, stoneGroupID, stonePins, flown)

    def buildBoard(self, width, height, initialData):
        self.grid = ElectricityGrid(width, height, self.cellSizeX, self.cellSizeY, self.cellFactory, self.gridFrame)
        for (idx, cellCode) in enumerate(initialData):
            (stoneType, stoneGroupID, stonePins, flown) = self.__decodeCellParams(cellCode)
            if flown:
                logging.error('%s.buildBoard cell at index %d is flown.', self.__class__.__name__, idx)
            self.grid.addNewCell(stoneType, stoneGroupID, stonePins, idx, clickCallback=self.selectStoneCallBack, withinCallback=self.enterStoneCallBack, withoutCallback=self.leaveStoneCallBack)

        self.lastFlowCellIndex = None
        return

    def shutDown(self):
        self.__finishDeadEndAnimInterval()
        self.clearBoard()
        MiniGameBase.shutDown(self)
        return

    def sendMiniGameStageCompleteAck(self):
        self.clearBoard()
        MiniGameBase.sendMiniGameStageCompleteAck(self)
        return

    def clearBoard(self):
        self.gameState = ElectricityGame.GAME_STATE_EMPTYBOARD
        self.__resetMoveCell()
        if self.grid:
            self.grid.destroy()
            self.grid = None
        return

    def isGameRunning(self):
        return self.gameState == ElectricityGame.GAME_STATE_PLAYING or self.gameState == ElectricityGame.GAME_STATE_SELECTION

    def closeGame(self):
        MiniGameBase.closeGame(self)
        return

    def __resetMoveCell(self):
        self.__currentCell = None
        self.__dragStartCellIndex = None
        self.__isDragging = None
        self.__moveKeyPressed = False
        self.__withinCellIndex = []
        return

    def enterStoneCallBack(self, cell, mouseWatcher):
        if self.gameState == ElectricityGame.GAME_STATE_PLAYING:
            if cell.cellIndex not in self.__withinCellIndex:
                self.__withinCellIndex.append(cell.cellIndex)
            if cell.isMovable() and not self.__isDragging and not self.__moveKeyPressed:
                cell.highlight(True)
                self.__currentCell = cell
                self.__dragStartCellIndex = cell.cellIndex
            elif self.__isDragging and cell.isEmpty():
                self.__moveToCellIndex = cell.cellIndex
                self.__moveCell()
            elif not self.__isDragging:
                self.__currentCell = None
                self.__dragStartCellIndex = None
        else:
            highLightCells = False
            SelectionLogicMixin.enterStoneCallBack(self, cell, mouseWatcher, highLightCells=highLightCells)
        return

    def __moveCell(self):
        if self.__isDragging and self.__currentCell and self.__currentCell.cellIndex != self.__moveToCellIndex:
            fromIdx = self.__currentCell.cellIndex
            toIdx = self.grid.getMoveToIdxBresen(fromIdx, self.__moveToCellIndex)
            if toIdx is not None:
                moveToPos = self.grid.getCellPosition(toIdx)
                flowRelevant1 = self.grid.isCellFlowRelevant(fromIdx)
                self.grid.swapCells(fromIdx, toIdx)
                flowRelevant2 = self.grid.isCellFlowRelevant(toIdx)
                self.grid[fromIdx].setPos(self.grid.getCellPosition(fromIdx))
                self.grid[toIdx].setPos(self.grid.getCellPosition(toIdx))
                self.playSound('move')
                if (flowRelevant1 or flowRelevant2) and self.__dragStartCellIndex != toIdx:
                    MessageOut(electricityMoveChipMsg, Byte(self.__dragStartCellIndex), Byte(toIdx))
                    self.__dragStartCellIndex = toIdx
        return

    def leaveStoneCallBack(self, cell, mouseWatcher):
        if self.gameState == ElectricityGame.GAME_STATE_PLAYING:
            if cell.cellIndex in self.__withinCellIndex:
                self.__withinCellIndex.remove(cell.cellIndex)
            if cell.isMovable() and not self.__isDragging:
                cell.highlight(False)
        else:
            SelectionLogicMixin.leaveStoneCallBack(self, cell, mouseWatcher)
        return

    def selectStoneCallBack(self, cell, mouseWatcher):
        if self.gameFinished:
            return
        if self.gameState == ElectricityGame.GAME_STATE_SELECTION:
            self.selectingCompletedHandler(cell.cellIndex)
        return

    def __moveKeyDown(self):
        self.__moveKeyPressed = True
        if self.__currentCell:
            self.__isDragging = True
        return

    def __moveKeyUp(self):
        self.__moveKeyPressed = False
        if self.__isDragging:
            if self.__dragStartCellIndex != self.__currentCell.cellIndex:
                MessageOut(electricityMoveChipMsg, Byte(self.__dragStartCellIndex), Byte(self.__currentCell.cellIndex))
                self.__dragStartCellIndex = self.__currentCell.cellIndex
            if self.__currentCell.cellIndex not in self.__withinCellIndex:
                self.__currentCell.highlight(False)
                self.__currentCell = None
                if len(self.__withinCellIndex) == 1:
                    self.enterStoneCallBack(self.grid[self.__withinCellIndex[0]], None)
            self.__isDragging = False
        return

    def startSelecting(self, callBack=None, selectionCallBack=None, effectName=None, markingColorScaleCallback=None):
        self.gameState = ElectricityGame.GAME_STATE_SELECTION
        SelectionLogicMixin.startMarking(self, 0, callBack=callBack, selectionCallBack=selectionCallBack, effectName=effectName, markingColorScaleCallback=markingColorScaleCallback)
        return

    def stopSelecting(self):
        SelectionLogicMixin.stopMarking(self)
        if self.gameState == ElectricityGame.GAME_STATE_SELECTION:
            self.gameState = ElectricityGame.GAME_STATE_PLAYING
        return

    def selectingCompletedHandler(self, index):
        ret = self.markingCompletedHandler(index)
        if ret:
            self.gameState = ElectricityGame.GAME_STATE_RUNING_EFFECT
        return

    def finishRunningEffect(self):
        self.gameState = ElectricityGame.GAME_STATE_PLAYING
        return

    def rejectEffectCallback(self, effect):
        self.gameState = SecurityHackerGame.GAME_STATE_PLAYING
        return


# return  # was bare module-level return

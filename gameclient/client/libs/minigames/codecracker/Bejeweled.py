# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\codecracker\Bejeweled.pyo
# Compiled at: 2009-12-01 03:22:36
import logging, random
from direct.gui.DirectGui import *
from direct.gui.OnscreenText import OnscreenText
from direct.interval.IntervalGlobal import *
import direct.gui.DirectGuiGlobals as DGG
from panda3d.core import Vec3, Vec4, MouseButton, TextNode, NodePath, PlaneNode, Plane
from proto.framework.Configurable import Configurable
from proto.framework.TextCatalog import TextCatalog
from proto.engine.TextureModel import TextureModel
from proto.gui.Graphics2D import *
from client.libs.network.MessageDispatcher import MessageDispatcher
from client.libs.network.Protocol import codeCrackerInitMsg, codeCrackerBoardDeltaMsg, codeCrackerSwapRejectMsg
from client.libs.network.Protocol import codeCrackerSwapRequestMsg, codeCrackerBlockingStoneMsg
from client.libs.network.Protocol import codeCrackerHintEffectAckMsg, codeCrackerSwapperEffectAckMsg, codeCrackerUnblockerEffectAckMsg, codeCrackerShortCircuitEffectAckMsg
from client.libs.network.Protocol import MT_Duel, GR_Victory
from client.libs.network.ProtocolDatatypes import String, Array, Byte, Short
from client.libs.network.Message import MessageOut
from client.libs.network.Handler import Handler
from client.libs.minigames.codecracker.BejeweledCell import BejeweledCell
from client.libs.minigames.core.SelectionLogicMixin import SelectionLogicMixin
from client.libs.minigames.core.MiniGameBase import MiniGameBase
from client.libs.minigames.core.MiniGameCellFactory import MiniGameCellFactory
from client.libs.minigames.core.InfoScreen import InfoScreen
from client.libs.minigames.codecracker.CodeCrackerCodes import CodeCrackerCodes
from client.libs.minigames.codecracker.BejeweledGrid import BejeweledGrid
from client.libs.minigames.core.SimpleTextInterval import SimpleTextInterval
from client.libs.minigames.core.SimpleInterval import finishAllPendingIntervals
from client.libs.minigames.effects.VisualEffectHint import VisualEffectHint
from client.libs.minigames.effects.VisualEffectSwapper import VisualEffectSwapper
from client.libs.minigames.effects.VisualEffectShortCircuit import VisualEffectShortCircuit
from client.libs.minigames.effects.VisualEffectUnblocker import VisualEffectUnblocker
from client.libs.minigames.effects.EffectHint import EffectHint
from client.libs.minigames.effects.EffectUnblocker import EffectUnblocker
from client.libs.minigames.effects.EffectShortCircuit import EffectShortCircuit
from client.libs.minigames.effects.EffectSwapper import EffectSwapper
from client.libs.minigames.core.utilities import unpack

class BejeweledGame(MiniGameBase, SelectionLogicMixin):
    EVENT_COOL_SWAP = 1
    EVENT_EXCELLENT_SWAP = 2
    EVENT_GRAND_SWAP = 3
    EVENT_LUCKY_STRIKE = 4
    GAME_STATE_EMPTYBOARD = 0
    GAME_STATE_SELECTION = 1
    GAME_STATE_SWAPPING = 2
    GAME_STATE_SWAPPINGREJECTED = 3
    GAME_STATE_FALLING = 4
    GAME_STATE_REINIT = 5

    def __init__(self, configPath, messageDispatcher, scrollingGameTextManager, miniGameUnitFrame):
        self.selection = []
        self.selectionFinishedCallback = None
        self.gameState = BejeweledGame.GAME_STATE_EMPTYBOARD
        self.swapStones = None
        self.eventPos = Vec3(0, 0, 0)
        self.scorePos = Vec3(0, 0, 0)
        self.blockingStoneDelayed = []
        SelectionLogicMixin.__init__(self)
        MiniGameBase.__init__(self, configPath, messageDispatcher, scrollingGameTextManager, miniGameUnitFrame)
        self.cursorFile = self.pop('cursor', None)
        self.markerFile = self.pop('marker', None)
        self.removeWaitMax = 0.0
        self.removeScale = 1.0
        self.removeEndPosZ = 0
        self.removeSortOrder = 0
        self.fallingSpeed = 0.125
        self.fallingWait = 0
        self.fallingClearance = 0
        self.removeDuration = self.pop('removeDuration', 0.5)
        self.flyDuration = self.pop('flyDuration', 0.75)
        self.grid = None
        self.blockingStoneID = 9
        self.securityStoneID = 8
        self.cursorModel = TextureModel(self.cursorFile)
        self.cellFactory = MiniGameCellFactory(self.pop('stones'))
        self.addVisualEffect('Hint', VisualEffectHint(self.pop('hintEffect')))
        self.addVisualEffect('Swapper', VisualEffectSwapper(self.pop('swapperEffect')))
        self.addVisualEffect('SwapStone', VisualEffectSwapper(self.pop('swapStone')))
        self.addVisualEffect('ShortCircuit', VisualEffectShortCircuit(self.pop('shortCircuitEffect')))
        self.addVisualEffect('Unblocker', VisualEffectUnblocker(self.pop('unblockerEffect')))
        self.addEffect('hint', EffectHint(self, codeCrackerHintEffectAckMsg))
        self.addEffect('swapper', EffectSwapper(self, codeCrackerSwapperEffectAckMsg))
        self.addEffect('unblocker', EffectUnblocker(self, codeCrackerUnblockerEffectAckMsg))
        self.addEffect('shortcircuit', EffectShortCircuit(self, codeCrackerShortCircuitEffectAckMsg))
        self.initialize()
        self.messageDispatcher.registerHandler(codeCrackerInitMsg, Handler(self.initMsgHandler))
        self.messageDispatcher.registerHandler(codeCrackerBoardDeltaMsg, Handler(self.boardDeltaMsgHandler))
        self.messageDispatcher.registerHandler(codeCrackerSwapRejectMsg, Handler(self.swapRejectedHandler))
        self.messageDispatcher.registerHandler(codeCrackerBlockingStoneMsg, Handler(self.blockingStoneHandler))
        self.clearBoard()
        self.scoreList = []
        self.lastScore = 0
        return

    def destroy(self):
        finishAllPendingIntervals(self)
        self.shutDown()
        self.codes.destroy()
        MiniGameBase.destroy(self)
        return

    def initialize(self):
        self.codes = CodeCrackerCodes(self.pop('codes'))
        MiniGameBase.initialize(self)
        self.codes.reparentTo(self.mainWindow, 1)
        return

    def setDurationStoneCrumble(self, data):
        self.durationStoneCrumble = data
        return

    def setDurationBetweenCrumbles(self, data):
        self.durationBetweenCrumbles = data
        return

    def setCellSize(self, data):
        self.cellSizeX = int(data.getX())
        self.cellSizeY = int(data.getY())
        return

    def setFallingSpeed(self, fallingSpeed):
        self.fallingSpeed = fallingSpeed
        return

    def setFallingWait(self, fallingWait):
        self.fallingWait = fallingWait
        return

    def setFallingClearance(self, fallingClearance):
        self.fallingClearance = fallingClearance
        return

    def setRemoveWaitMax(self, removeWaitMax):
        self.removeWaitMax = removeWaitMax
        return

    def setRemoveScale(self, removeScale):
        self.removeScale = removeScale
        return

    def setRemoveEndPosZ(self, removeEndPosZ):
        self.removeEndPosZ = removeEndPosZ
        return

    def setRemoveSortOrder(self, removeSortOrder):
        self.removeSortOrder = removeSortOrder
        return

    def setEventPos(self, eventPos):
        self.eventPos = eventPos
        return

    def setScorePos(self, scorePos):
        self.scorePos = scorePos
        return

    def setGridFrame(self, data):
        MiniGameBase.setGridFrame(self, data)
        clipPlane = self.gridFrame.attachNewNode(PlaneNode('MiniGameClipPlane'))
        clipPlane.node().setPlane(Plane(0, 0, 100, 100))
        self.gridFrame.setClipPlane(clipPlane)
        return

    def __nextToEachOther(self, index1, index2):
        (x1, y1) = self.grid.indexToXY(index1)
        (x2, y2) = self.grid.indexToXY(index2)
        xdiff = abs(x1 - x2)
        ydiff = abs(y1 - y2)
        return xdiff + ydiff == 1

    def selectStoneCallBack(self, cell, mouseWatcher):
        if self.gameFinished:
            return
        if self.currentMarkType >= 0:
            if len(self.areaSelection) > 0 and self.gameState == BejeweledGame.GAME_STATE_SELECTION:
                SelectionLogicMixin.selectStoneCallBack(self, cell, mouseWatcher)
        elif cell.stoneType == self.blockingStoneID:
            pass
        elif self.gameState == BejeweledGame.GAME_STATE_SELECTION:
            # Clicking the already-selected stone (in a non-restricted, no-effect
            # mode) is the deselect gesture. The decompile lost the parens
            # around the `or`, making this branch fire on every click.
            if (not self.isEffectActive() or not self.selectionRestrictedToNeighbours()) and len(self.selection) == 1 and self.selection[0] == cell.cellIndex:
                self.unselectSelection()
            else:
                if self.selectionRestrictedToNeighbours() and len(self.selection) == 1 and not self.__nextToEachOther(self.selection[0], cell.cellIndex):
                    self.unselectSelection()
                self.selectSelection(cell.cellIndex)
                if len(self.selection) == 2:
                    self.doSelectionAction()
        return

    def selectArea(self, areaTypeId, rootIndex, highLightCells=True):
        if not self.gameFinished:
            SelectionLogicMixin.selectArea(self, areaTypeId, rootIndex, doNewSelection=self.gameState == BejeweledGame.GAME_STATE_SELECTION, highLightCells=highLightCells)
        return

    def unselectArea(self):
        SelectionLogicMixin.unselectArea(self)
        if self.grid and self.mouseOverCellIndex != None and self.grid[self.mouseOverCellIndex]:
            self.grid[self.mouseOverCellIndex].highlight(True)
        return

    def _isMouseDown(self):
        return base.mouseWatcherNode.isButtonDown(MouseButton.one())

    def enterStoneCallBack(self, cell, mouseWatcher):
        if self.mouseOverCellIndex is not None and self.grid[self.mouseOverCellIndex] is not None:
            self.grid[self.mouseOverCellIndex].highlight(False)
            cell.highlight(True)
        if self.gameFinished:
            return
        if self.currentMarkType >= 0:
            SelectionLogicMixin.enterStoneCallBack(self, cell, mouseWatcher)
        elif cell.stoneType == self.blockingStoneID:
            pass
        elif self.gameState == BejeweledGame.GAME_STATE_SELECTION:
            if not self.isEffectActive() and self.selectionRestrictedToNeighbours() and len(self.selection) == 1 and self._isMouseDown():
                if self.__nextToEachOther(self.selection[0], cell.cellIndex):
                    self.selectSelection(cell.cellIndex)
                    self.doSelectionAction()
        self.mouseOverCellIndex = cell.cellIndex
        return

    def leaveStoneCallBack(self, cell, mouseWatcher):
        if self.currentMarkType >= 0:
            SelectionLogicMixin.leaveStoneCallBack(self, cell, mouseWatcher)
        else:
            cell.highlight(False)
        return

    def startSelecting(self, numElementsToSelect, callBack):
        self.selectionFinishedCallback = callBack
        self.setToolMouseCursor(True)
        return

    def stopSelecting(self):
        self.setToolMouseCursor(False)
        self.unselectSelection()
        self.selectionFinishedCallback = None
        return

    def doSwap(self, index1, index2):
        self.swapStones = (index1, index2)
        self.gameState = BejeweledGame.GAME_STATE_SWAPPING
        cell1 = self.grid[index1]
        cell2 = self.grid[index2]
        self.grid.swapCells(index1, index2)
        self.playSound('swap')
        self.applyVisualEffect('SwapStone', self, None, cell1, cell2, False)
        self.sendSwapRequestMsg(self.selection[0], self.selection[1])
        return

    def swapRejectedHandler(self, md5):
        if self.swapStones and len(self.swapStones) == 2 and self.gameState == BejeweledGame.GAME_STATE_SWAPPING:
            self.grid.swapCells(self.swapStones[0], self.swapStones[1])
            cell1 = self.grid[self.swapStones[0]]
            cell2 = self.grid[self.swapStones[1]]
            self.intervalQueue.add(Func(self.applyVisualEffect, 'SwapStone', self, Func(self.swapFinish), cell1, cell2, False))
            self.swapStones = None
            if md5 is not None:
                self.__checkBoard(md5)
            self.gameState == BejeweledGame.GAME_STATE_FALLING
        elif self.gameState == BejeweledGame.GAME_STATE_SWAPPINGREJECTED:
            pass
        else:
            logging.error('swapRejectedHandler called but no active swap')
        return

    def swapFinish(self):
        if (self.gameState == BejeweledGame.GAME_STATE_SWAPPINGREJECTED or self.gameState == BejeweledGame.GAME_STATE_FALLING) and self.blockingStoneDelayed:
            for blockingStoneIdx in self.blockingStoneDelayed:
                self.gameState = BejeweledGame.GAME_STATE_SELECTION
                self.blockingStoneHandler(blockingStoneIdx)

            self.blockingStoneDelayed = []
        self.stopSelecting()
        self.gameState = BejeweledGame.GAME_STATE_SELECTION
        return

    def unselectSelection(self):
        for index in self.selection:
            self.grid[index].unselect()

        self.selection = []
        return

    def selectSelection(self, index):
        self.selection.append(index)
        self.grid[index].select(self.cursorModel)
        return

    def doSelectionAction(self):
        if self.selectionFinishedCallback:
            selectionFinishedCallback = self.selectionFinishedCallback
            selection = self.selection
            self.stopSelecting()
            selectionFinishedCallback(selection)
        else:
            self.playSound('select')
            self.doSwap(self.selection[0], self.selection[1])
        return

    def selectionRestrictedToNeighbours(self):
        return self.selectionFinishedCallback == None

    def buildBoard(self, packedData, width, height):
        unpackedStones = unpack(packedData)
        unpackedRotatedStones = [
         None] * width * height
        for x in range(width):
            for y in range(height):
                unpackedRotatedStones[width - x - 1 + y * width] = unpackedStones[y + x * width]

        self.grid = BejeweledGrid(width, height, self.cellSizeX, self.cellSizeY, self.cellFactory, self.gridFrame)
        self.intervalQueue.add(self.__processFallingCells(unpackedRotatedStones))
        self.intervalQueue.add(Func(self.buildFinish))
        self.gameState = BejeweledGame.GAME_STATE_FALLING
        return

    def buildFinish(self):
        for blockingStoneIdx in self.blockingStoneDelayed:
            self.gameState = BejeweledGame.GAME_STATE_SELECTION
            self.blockingStoneHandler(blockingStoneIdx)

        self.blockingStoneDelayed = []
        self.gameState = BejeweledGame.GAME_STATE_SELECTION
        return

    def shutDown(self):
        self.stopRunningVisualEffect()
        self.intervalQueue.destroy(True)
        self.clearBoard()
        self.codes.unstash()
        MiniGameBase.shutDown(self)
        return

    def stashChildren(self):
        MiniGameBase.stashChildren(self)
        self.codes.stash()
        return

    def infoScreenMsgHandler(self, hasSecurityStones, gameDuration, skillLevel, minigameType, initialScore, scorePerDigit, numDigits, hasBlockingStones):
        self.numStages = numDigits
        self.codes.stash()
        MiniGameBase.infoScreenMsgHandler(self, hasSecurityStones, gameDuration, skillLevel, minigameType, initialScore, digits=numDigits, points=scorePerDigit)
        self.score.update(self.getScore())
        self.scoreList = []
        self.lastScore = self.getScore()
        self.scoreDelta = 0
        return

    def initMsgHandler(self, width, height, numStoneTypes, numDigits, packedData):
        while len(self.scoreList) > 0:
            self.updateScore()

        self.scoreList = []
        self.scoreDelta = 0
        self.stopRunningVisualEffect()
        self.clearBoard()
        self.numStoneTypes = numStoneTypes
        self.replacementList = []
        self.gameState = BejeweledGame.GAME_STATE_SELECTION
        self.blockingStoneDelayed = []
        self.buildBoard(packedData, width, height)
        MiniGameBase.initMsgHandler(self)
        self.codes.unstash()
        self.codes.reset()
        self.codes.createCode(self.codes.numberOfDigitsToDisplay)
        self.codes.update()
        self.blockingStoneDelayed = []
        return

    def miniGameStageCompleteMsgHandler(self, finishedStageNumber):
        if self.gameFinished:
            self.doMiniGameStageComplete(finishedStageNumber)
        else:
            self.intervalQueue.add(Func(self.doMiniGameStageComplete, finishedStageNumber))
        return

    def doMiniGameStageComplete(self, finishedStageNumber):
        if len(self.areaSelection) > 0:
            self.unselectArea()
        if len(self.selection) > 0:
            self.unselectSelection()
        if self.isEffectActive():
            ret = self.cancelEffect()
        self.gameState = BejeweledGame.GAME_STATE_REINIT
        if finishedStageNumber != self.finishedStage:
            self.displayGameText('special_event', TextCatalog.getClienttext('SpecialEventDigitUnlocked'), pos=(200,
                                                                                                               100))
            np = self.progressMessageManager.getAnimatedProgressMessage('codeCrackerWinGame', textCatalog=TextCatalog.getClienttext)
            np.reparentTo(self.mainWindow)
        redoStage = MiniGameBase.miniGameStageCompleteMsgHandler(self, finishedStageNumber)
        if redoStage:
            self.displayGameText('game_finish_loose', TextCatalog.getClienttext('codeCrackerBlockedStage', decodeStringEscape=True))
            self.intervalQueue.add(Sequence(self.generateClearBoardInterval(), Func(self.sendMiniGameStageCompleteAck)))
        else:
            self.intervalQueue.add(Sequence(self.generateClearBoardInterval(), Func(self.sendMiniGameStageCompleteAck)))
        return

    def _generateClearBoardInterval(self):
        if self.grid:
            seqList = [
             Func(self.codes.stash)]
            for cell in self.grid:
                if self.gameResult == GR_Victory or self.gameState == BejeweledGame.GAME_STATE_REINIT:
                    seqList.append(cell.getDeleteInterval(True))
                else:
                    seqList.append(Func(cell.destroy))

            return Parallel(*seqList)
        else:
            return Func(self.codes.stash)
        return

    def blockingStoneHandler(self, index):
        if self.gameState == BejeweledGame.GAME_STATE_REINIT:
            return
        if self.gameState == BejeweledGame.GAME_STATE_SWAPPING:
            if self.swapStones and len(self.swapStones) == 2:
                if self.swapStones[0] == index or self.swapStones[1] == index:
                    self.swapRejectedHandler(None)
                    self.gameState = BejeweledGame.GAME_STATE_SWAPPINGREJECTED
                    self.blockingStoneDelayed.append(index)
                    return
        if self.gameState == BejeweledGame.GAME_STATE_FALLING:
            self.blockingStoneDelayed.append(index)
            return
        if len(self.areaSelection) > 0 and index in self.areaSelection:
            self.unselectArea()
        if len(self.selection) > 0 and index in self.selection:
            self.unselectSelection()
        if self.mouseOverCellIndex == index:
            self.mouseOverCellIndex = None
        oldCell = self.__deleteCell(index, False)
        oldCell.reparentTo(self.gridFrame, 4)
        self.intervalQueue.add(oldCell.getDeleteInterval(animStartFunc=Func(self.playSound, 'blockerStoneAppears')))
        self.grid.addNewCell(self.blockingStoneID, index, clickCallback=self.selectStoneCallBack, withinCallback=self.enterStoneCallBack, withoutCallback=self.leaveStoneCallBack)
        return

    def __deleteCell(self, index, destroy):
        if self.mouseOverCellIndex != None and self.mouseOverCellIndex == index:
            self.mouseOverCellIndex = None
        return self.grid.removeCell(index, destroy)

    def __processFallingCells(self, replacementList):
        if self.grid == None or len(self.grid) == 0:
            logging.error('grid is empty - should not be')
            return
        hasSecurityStone = False
        fallingIntervals = []
        for x in range(self.grid.width):
            self.numWaits = 0
            y = self.grid.height - 1
            numNew = 0
            while y > -1:
                y = self.grid.findNextHoleY(x, y)
                if y > -1:
                    currIndex = self.grid.xyToIndex(x, y)
                    existingCellY = self.grid.findNextAboveStoneY(x, y)
                    if existingCellY != -1:
                        fromIndex = self.grid.xyToIndex(x, existingCellY)
                        if self.mouseOverCellIndex != None and self.mouseOverCellIndex == fromIndex:
                            self.mouseOverCellIndex = None
                        cell = self.grid.moveCellTo(fromIndex, currIndex)
                        newPos = self.grid.getCellPosition(currIndex)
                        fallspeed = (existingCellY - y) * -self.fallingSpeed
                        fallingIntervals.append(self.__getNextFallingInterval(cell, fallspeed, newPos))
                    else:
                        numNew = numNew + 1
                        stoneType = replacementList.pop(0)
                        hasSecurityStone = stoneType == self.securityStoneID
                        cell = self.grid.addNewCell(stoneType, currIndex, clickCallback=self.selectStoneCallBack, withinCallback=self.enterStoneCallBack, withoutCallback=self.leaveStoneCallBack)
                        oldPos = self.grid.getCellPosition(currIndex) - Vec3(0, 0, self.cellSizeY * (numNew + y))
                        fallspeed = (y + numNew) * self.fallingSpeed
                        fallingIntervals.append(self.__getNextFallingInterval(cell, fallspeed, oldPos, False))

        if hasSecurityStone:
            fallingIntervals.append(Func(self.playSound, 'securityStoneAppears'))
        allFallIntervals = [Parallel(*fallingIntervals)]
        if len(fallingIntervals) > 0:
            allFallIntervals.append(Func(self.playSound, 'fallingCells'))
        return Sequence(*allFallIntervals)

    def __getNextFallingInterval(self, cell, *args):
        self.numWaits += 1
        return Sequence(Wait(self.fallingClearance * self.numWaits), cell.getFallingInterval(*args))

    def boardDeltaMsgHandler(self, deltaList, md5):
        if self.gameState != BejeweledGame.GAME_STATE_SWAPPING:
            logging.error('got delta Message on wrong state %d', self.gameState)
            return
        if len(self.areaSelection) > 0:
            self.unselectArea()
        if len(self.selection) > 0:
            self.unselectSelection()
        self.gameState = BejeweledGame.GAME_STATE_FALLING
        currentScore = self.getScore()
        intervals = []
        for delta in deltaList:
            (deleteList, replacementList, score, eventType, ingameProgress) = delta
            replacementList = unpack(replacementList)
            intervals.append(Func(self.scoreMsgHandler, score))
            if len(deleteList) > 0:
                deleteIntervals = self.__processDeleteCells(deleteList, score - currentScore, eventType)
                fallIntervals = self.__processFallingCells(replacementList)
                intervals.append(Parallel(deleteIntervals, Sequence(Wait(self.fallingWait), fallIntervals)))
            intervals.append(Func(self.updateInGameProgress, ingameProgress))
            currentScore = score

        if len(intervals) > 0:
            intervals.append(Func(self.__checkBoard, md5))
            intervals.append(Func(self.swapFinish))
            self.intervalQueue.add(Sequence(*intervals))
        else:
            self.__checkBoard(md5)
            self.swapFinish()
        return

    def __processDeleteCells(self, deleteList, scoreDelta, eventType):
        if len(self.selection) > 1:
            displayPos = self.grid.getCellPosition(self.swapStones[0])
        else:
            displayPos = self.grid.getAvgPos(deleteList)
        intervals = []
        scoreDelta = abs(scoreDelta)
        stoneTypes = self.grid.getStoneTypes(deleteList)
        isMulti = len(set(stoneTypes)) > 1
        if isMulti:
            color = self.stoneColors.get(8, None)
            intervals.append(Func(self.displayGameText, 'special_score', str(scoreDelta), self.scorePos + displayPos, None, color))
        else:
            color = self.stoneColors.get(stoneTypes[0], None)
            intervals.append(Func(self.displayGameText, 'normal_score', str(scoreDelta), self.scorePos + displayPos, None, color))
        if eventType != 0:
            intervals.append(Func(self.displayEventType, eventType, self.eventPos + displayPos))
        groupIDsToBreak = []
        cellList = []
        for idx in deleteList:
            cell = self.grid.removeCell(idx, False)
            if cell is None:
                logging.error('cell at idx %d is empty!', idx)
            else:
                cellList.append(cell)

        intervals.extend(self.__getDeleteIntervals(cellList))
        return Parallel(*intervals)

    def __getDeleteIntervals(self, cellList):
        deleteIntervals = []
        for cell in cellList:
            sound = 'deleteCell'
            if cell.celltype == BejeweledCell.CELLTYPE_SPECIAL:
                sound = 'deleteSpecialCell'
            deleteIntervals.append(cell.getDeleteInterval(animStartFunc=Func(self.playSound, sound)))

        return deleteIntervals

    def displayEventType(self, eventType, displayPos):
        if eventType == BejeweledGame.EVENT_COOL_SWAP:
            self.displayGameText('special_event', TextCatalog.getClienttext('SpecialEventCoolSwap'), displayPos)
            self.playSound('specialEventCoolSwap')
        elif eventType == BejeweledGame.EVENT_EXCELLENT_SWAP:
            self.displayGameText('special_event', TextCatalog.getClienttext('SpecialEventExcellentSwap'), displayPos)
            self.playSound('specialEventExcellentSwap')
        elif eventType == BejeweledGame.EVENT_GRAND_SWAP:
            self.displayGameText('special_event', TextCatalog.getClienttext('SpecialEventGrandSwap'), displayPos)
            self.playSound('specialEventGrandSwap')
        elif eventType == BejeweledGame.EVENT_LUCKY_STRIKE:
            self.displayGameText('special_event', TextCatalog.getClienttext('SpecialEventLuckyStrike'), displayPos)
            self.playSound('specialEventLuckyStrike')
        return

    def scoreMsgHandler(self, score):
        MiniGameBase.scoreMsgHandler(self, score)
        self.score.update(score)
        self.playSound('score')
        return

    def timeLeftMsgHandler(self, time):
        MiniGameBase.timeLeftMsgHandler(self, time)
        return

    def clearBoard(self):
        self.selection = []
        self.sentItemUse = False
        self.gameState = BejeweledGame.GAME_STATE_EMPTYBOARD
        SelectionLogicMixin.resetSelectionLogic(self)
        finishAllPendingIntervals(self)
        if self.grid:
            self.grid.destroy()
        if self.gridFrame and self.gridFrame.getNumChildren() > 1:
            for element in range(self.gridFrame.getNumChildren() - 1, 0, -1):
                self.gridFrame.getChild(element).removeNode()

        self.grid = None
        return

    def __checkBoard(self, md5):
        if self.grid:
            self.grid.checkMd5(md5)
        return

    def sendSwapRequestMsg(self, index1, index2):
        (x1, y1) = self.grid.indexToXY(index1)
        (x2, y2) = self.grid.indexToXY(index2)
        MessageOut(codeCrackerSwapRequestMsg, Byte(y1 + x1 * 16), Byte(y2 + x2 * 16), self.grid.getMd5())
        return

    def isGameRunning(self):
        return self.gameState == BejeweledGame.GAME_STATE_SELECTION

    def closeGame(self):
        self.unselectArea()
        MiniGameBase.closeGame(self)
        return

    def activateEffectCallback(self, effect):
        self.gameState = BejeweledGame.GAME_STATE_SWAPPING
        return

    def rejectEffectCallback(self, effect):
        self.gameState = BejeweledGame.GAME_STATE_SELECTION
        return

    def updateInGameProgress(self, ingameProgress):
        if self.codes:
            newCode = int(ingameProgress * self.codes.numberOfDigitsToDisplay)
            if newCode != self.codes.currentCode:
                self.codes.update()
        return


# return  # was bare module-level return

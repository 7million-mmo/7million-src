# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\interfacehacker\InterfaceHacker.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from direct.interval.IntervalGlobal import Sequence, Parallel, Func, Wait, LerpPosInterval, LerpPosHprInterval, LerpHprInterval
from panda3d.core import Vec3, Vec4, NodePath
from proto.framework.TextCatalog import TextCatalog
from proto.framework.Service import Command
from proto.gui.Graphics2D import emptyFrameFromVec4
import direct.gui.DirectGuiGlobals as DGG
from client.libs.network.MessageDispatcher import MessageDispatcher
from client.libs.network.Protocol import interfaceHackerInitMsg, interfaceHackerInfoScreenMsg, interfaceHackerDeltaMsg
from client.libs.network.Protocol import interfaceHackerPlaceStoneMsg
from client.libs.network.Protocol import interfaceHackerRecolorEffectAckMsg, interfaceHackerScramblerEffectAckMsg, interfaceHackerDeepScanEffectAckMsg
from client.libs.network.Protocol import MT_Duel, MT_Normal, GR_Defeat, GR_Draw, GR_Victory
from client.libs.network.ProtocolDatatypes import Byte
from client.libs.network.Message import MessageOut
from client.libs.network.Handler import Handler
from client.libs.minigames.core.MiniGameBase import MiniGameBase
from client.libs.minigames.core.MiniGameDisplay import MiniGameDisplay
from client.libs.minigames.core.SimpleInterval import finishAllPendingIntervals
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName, finishAllPendingIntervals
from client.libs.minigames.core.MiniGameCellFactory import MiniGameCellFactory
from client.libs.minigames.interfacehacker.InterfaceHackerGrid import InterfaceHackerGrid
from client.libs.minigames.interfacehacker.InterfaceHackerCell import InterfaceHackerCell
from client.libs.minigames.interfacehacker.InterfaceHackerCellGroup import InterfaceHackerCellGroup
from client.libs.minigames.interfacehacker.InterfaceHackerCharacterAnimations import InterfaceHackerCharacterAnimations
from client.libs.minigames.core.Grid import Grid
from client.libs.minigames.core.SelectionLogicMixin import SelectionLogicMixin
from client.libs.minigames.core.utilities import unpack
from client.libs.minigames.effects.VisualEffectRecolor import VisualEffectRecolor
from client.libs.minigames.effects.VisualEffectScrambler import VisualEffectScrambler
from client.libs.minigames.effects.VisualEffectDeepScan import VisualEffectDeepScan
from client.libs.minigames.effects.EffectShortCircuit import EffectShortCircuit
from client.libs.minigames.effects.EffectScrambler import EffectScrambler
from client.libs.minigames.effects.EffectDeepScan import EffectDeepScan

class InterfaceHackerGame(MiniGameBase, SelectionLogicMixin):
    EVENT_COOL = 1
    EVENT_GREAT = 2
    EVENT_IMPRESSIVE = 3
    EVENT_SOPHISTICATED = 4
    EVENT_EXCELLENT = 5
    GAME_STATE_EMPTYBOARD = 0
    GAME_STATE_PLAYING = 1
    GAME_STATE_SELECTION = 2
    GAME_STATE_RUNING_EFFECT = 3
    GAME_STATE_REINIT = 5

    def __init__(self, configPath, messageDispatcher, scrollingGameTextManager, miniGameUnitFrame):
        self.backGroundImages = []
        self.gridFrame = None
        self.movingStoneFrame = None
        self.gameState = InterfaceHackerGame.GAME_STATE_EMPTYBOARD
        self.fallingSpeed = 0.125
        self.currentGroupID = 0
        self.downKeyTime = 0.02
        self.downKeyTime2 = 0.0002
        self.mouseCheckTime = 0.02
        self.scorePerStage = 0
        self.grid = None
        self.movingStone = None
        self.nextMovingStone = None
        self.nextMovingStoneData = None
        self.nextMovingStonePosition = None
        self.movingDownInterval = None
        self.movingInterval = None
        self.downKeyStateInterval = None
        self.mouseCheckInterval = None
        self.oldMousePos = None
        self.wasMouseDrag = False
        self.backgroundGridPos = None
        self.backgroundGrid = None
        self.eventPos = Vec3(0, 0, 0)
        self.scorePos = Vec3(0, 0, 0)
        self.commandPromptCursorPosition = 0
        self.commandPromptBlinkInterval = None
        self.commandPromptBlinkSpeed = 0.5
        SelectionLogicMixin.__init__(self)
        MiniGameBase.__init__(self, configPath, messageDispatcher, scrollingGameTextManager, miniGameUnitFrame)
        self.clearBoard()
        self.clearBackgroundBoard()
        self.addVisualEffect('ShortCircuit', VisualEffectRecolor(self.pop('recolorEffect')))
        self.addVisualEffect('Scrambler', VisualEffectScrambler(self.pop('scramblerEffect')))
        self.addVisualEffect('DeepScan', VisualEffectDeepScan(self.pop('deepscanEffect')))
        self.addEffect('recolor', EffectShortCircuit(self, interfaceHackerRecolorEffectAckMsg))
        self.addEffect('scrambler', EffectScrambler(self, interfaceHackerScramblerEffectAckMsg))
        self.addEffect('deepscan', EffectDeepScan(self, interfaceHackerDeepScanEffectAckMsg))
        self.initialize()
        self.messageDispatcher.registerHandler(interfaceHackerInitMsg, Handler(self.initMsgHandler))
        self.messageDispatcher.registerHandler(interfaceHackerInfoScreenMsg, Handler(self.infoScreenMsgHandler))
        self.messageDispatcher.registerHandler(interfaceHackerDeltaMsg, Handler(self.deltaMsgHandler))
        self.addCommand(Command('leftKeyDown', self.leftKeyDown))
        self.addCommand(Command('rightKeyDown', self.rightKeyDown))
        self.addCommand(Command('rotateKeyDown', self.rotateKeyDown))
        self.addCommand(Command('downKeyDown', self.downKeyDown))
        self.addCommand(Command('downKeyUp', self.downKeyDownUp))
        self.addCommand(Command('placeKeyDown', self.placeKeyDown))
        return

    def destroy(self):
        self.intervalQueue.destroy(True)
        finishAllPendingIntervals(self)
        self.clearMovingStone()
        self.__destroyNextMovingStone()
        self.stopMarking()
        self.clearBoard()
        self.clearBackgroundBoard()
        MiniGameBase.destroy(self)
        self.mouseCheckInterval = None
        return

    def initialize(self):
        self.cellFactory = MiniGameCellFactory(self.pop('stones'))
        self.cellFactoryChars = MiniGameCellFactory(self.pop('chars'))
        self.characterAnimations = InterfaceHackerCharacterAnimations(self.pop('characterAnimations'))
        self.removeDuration = self.pop('removeDuration', 0.5)
        self.removeGridDuration = self.pop('removeGridDuration', 0.2)
        MiniGameBase.initialize(self)
        self.movingStonePositionNodePath = NodePath('interfaceHacker')
        self.movingStoneToRotatePath = NodePath('interfaceHacker')
        self.movingStoneAnimNodePath = NodePath('interfaceHacker')
        self.movingStoneFromRotatePath = NodePath('interfaceHacker')
        self.movingStoneDownAnimNodePath = NodePath('interfaceHacker')
        self.movingStoneNodePath = NodePath('interfaceHacker')
        self.backgroundGridNodePath = NodePath('backgroundGrid')
        if self.movingStoneFrame:
            self.movingStoneFrame.reparentTo(self.mainWindow, 3)
            self.movingStonePositionNodePath.reparentTo(self.movingStoneFrame)
            self.movingStoneDownAnimNodePath.reparentTo(self.movingStonePositionNodePath)
            self.movingStoneToRotatePath.reparentTo(self.movingStoneDownAnimNodePath)
            self.movingStoneAnimNodePath.reparentTo(self.movingStoneToRotatePath)
            self.movingStoneFromRotatePath.reparentTo(self.movingStoneAnimNodePath)
            self.movingStoneNodePath.reparentTo(self.movingStoneFromRotatePath)
        if self.gameField:
            self.backgroundGridNodePath.reparentTo(self.gameField)
            if self.backgroundGridNodePath:
                self.backgroundGridNodePath.setPos(self.backgroundGridPos[0], 0, self.backgroundGridPos[1])
        self.initBackgroundGrid(12, 20)
        self.characterAnimations.initializeAnimations(self.backgroundGrid)
        self.nextMovingStonePositionNodePath = NodePath('interfaceHacker')
        self.nextMovingStoneNodePath = NodePath('interfaceHacker')
        if self.nextMovingStonePosition:
            self.nextMovingStoneNodePath.setPos(self.nextMovingStonePosition)
        self.nextMovingStonePositionNodePath.reparentTo(self.gameField)
        self.nextMovingStoneNodePath.reparentTo(self.nextMovingStonePositionNodePath)
        self.mouseCheckInterval = Sequence(Func(self.__movingStoneMouseLogic), Wait(self.mouseCheckTime))
        return

    def setBackgroundGridPos(self, data):
        self.backgroundGridPos = data
        return

    def setCellSize(self, data):
        self.cellSizeX = int(data.getX())
        self.cellSizeY = int(data.getY())
        return

    def setNextMovingStonePosition(self, data):
        self.nextMovingStonePosition = Vec3(data.getX(), 0, data.getY())
        return

    def setFallingSpeed(self, fallingSpeed):
        self.fallingSpeed = fallingSpeed
        return

    def setDownKeyTime(self, downKeyTime):
        self.downKeyTime = downKeyTime
        return

    def setDownKeyTime2(self, downKeyTime2):
        self.downKeyTime2 = downKeyTime2
        return

    def setMouseCheckTime(self, mouseCheckTime):
        self.mouseCheckTime = mouseCheckTime
        return

    def setEventPos(self, eventPos):
        self.eventPos = eventPos
        return

    def setScorePos(self, scorePos):
        self.scorePos = scorePos
        return

    def setGridFrame(self, data):
        MiniGameBase.setGridFrame(self, data)
        self.movingStoneFrame = emptyFrameFromVec4(data)
        return

    def buildBoard(self, width, height, initialData):
        self.grid = InterfaceHackerGrid(width, height, self.cellSizeX, self.cellSizeY, self.cellFactory, self.gridFrame, self.selectStoneCallBack, None, self.enterStoneCallBack, self.leaveStoneCallBack)
        l = len(initialData)
        for (idx, stoneType) in zip(initialData[0:l:2], initialData[1:l:2]):
            self.grid.addNewCell(stoneType, 0, idx, clickCallback=self.selectStoneCallBack, withinCallback=self.enterStoneCallBack, withoutCallback=self.leaveStoneCallBack)

        return

    def shutDown(self):
        self.clearMovingStone()
        self.stopMarking()
        self.clearBoard()
        self.clearBackgroundBoard()
        MiniGameBase.shutDown(self)
        return

    def infoScreenMsgHandler(self, hasSecurityStones, gameDuration, skillLevel, minigameType, initialScore, numStages, scorePerStage):
        self.numStages = numStages
        self.__destroyNextMovingStone()
        self.clearMovingStone()
        self.stopMarking()
        MiniGameBase.infoScreenMsgHandler(self, hasSecurityStones, gameDuration, skillLevel, minigameType, initialScore, numLevels=numStages, points=scorePerStage)
        self.score.update(self.getScore())
        self.scorePerStage = scorePerStage
        return

    def initMsgHandler(self, width, height, initialData, currentFallSpeed, currentStartPositionX, currentWidthHeight, currentStoneData, nextWidthHeight, nextStoneData):
        self.clearBoard()
        self.clearMovingStone()
        self.stopMarking()
        if self.gameField:
            self.gameField.unstash()
        self.intervalQueue.add(Sequence(Sequence(*self.characterAnimations.characterAnimationIntervals['anim_intro']), Func(self.initMsgHandlerPostProcessing, width, height, initialData, currentFallSpeed, currentStartPositionX, currentWidthHeight, currentStoneData, nextWidthHeight, nextStoneData)))
        return

    def initBackgroundGrid(self, width, height):
        self.backgroundGrid = Grid(width, height, self.cellSizeX, self.cellSizeY, self.cellFactoryChars, self.backgroundGridNodePath)
        for i in range(0, width * height):
            self.backgroundGrid.addNewCell(1, i, suppressMouse=1, state=DGG.DISABLED)

        return

    def initMsgHandlerPostProcessing(self, width, height, initialData, currentFallSpeed, currentStartPositionX, currentWidthHeight, currentStoneData, nextWidthHeight, nextStoneData):
        self.buildBoard(width, height, initialData)
        self.__createNextMovingStone(currentWidthHeight, currentStoneData)
        self.__setupMovingStone(currentFallSpeed, currentStartPositionX, nextWidthHeight, nextStoneData)
        self.commandPromptCursorPosition = 4
        if not self.commandPromptBlinkInterval:
            self.commandPromptBlinkInterval = Sequence(Wait(self.commandPromptBlinkSpeed), Func(self.blinkCommandPrompt))
        if not self.commandPromptBlinkInterval.isPlaying():
            self.commandPromptBlinkInterval.loop()
        MiniGameBase.initMsgHandler(self)
        return

    def updateCommandPrompt(self):
        numStars = 8
        startPos = 4
        if self.scorePerStage > 0:
            currStars = int((self.scorePerStage - self.getScore()) / (self.scorePerStage / 8.0))
            currStars = min(numStars, currStars)
            if currStars == numStars:
                self.stopBlinkCommandPrompt()
            elif currStars <= numStars:
                self.changeCommandPromptCursorPosition(startPos + currStars)
            for i in range(currStars):
                self.backgroundGrid[startPos + i].setCellState(self.characterAnimations.characterMappings['*'])

        return

    def changeCommandPromptCursorPosition(self, newPos):
        self.commandPromptCursorPosition = newPos
        return

    def blinkCommandPrompt(self):
        blinkCharOn = self.characterAnimations.characterMappings['@']
        blinkCharOff = self.characterAnimations.characterMappings['-']
        if self.backgroundGrid[self.commandPromptCursorPosition].getCellState() == blinkCharOn:
            newBlinkChar = blinkCharOff
        else:
            newBlinkChar = blinkCharOn
        self.backgroundGrid[self.commandPromptCursorPosition].setCellState(newBlinkChar)
        return

    def stopBlinkCommandPrompt(self):
        if self.backgroundGrid:
            self.backgroundGrid[self.commandPromptCursorPosition].setCellState(self.characterAnimations.characterMappings['='])
        if self.commandPromptBlinkInterval:
            self.commandPromptBlinkInterval.finish()
        return

    def deltaMsgHandler(self, deltaList, currentFallSpeed, currentStartPositionX, nextWidthHeight, nextStoneData, md5):
        intervals = []
        for delta in deltaList:
            (splitList, deleteList, fallList, score, eventType) = delta
            intervals.append(Func(self.scoreMsgHandler, score))
            self.__processBreakConnections(splitList)
            if len(deleteList) > 0:
                intervals.append(self.__processDeleteCells(deleteList, score, eventType))
            if len(fallList) > 0:
                intervals.append(self.__processFallingCells(fallList))

        intervals.append(Func(self.__checkBoard, md5))
        intervals.append(Func(self.__startGame))
        if len(nextStoneData) > 0:
            intervals.append(Func(self.__setupMovingStone, currentFallSpeed, currentStartPositionX, nextWidthHeight, nextStoneData))
        self.intervalQueue.add(Sequence(*intervals))
        return

    def __startGame(self):
        self.gameState = InterfaceHackerGame.GAME_STATE_PLAYING
        return

    def __checkBoard(self, md5):
        if self.grid:
            self.grid.checkMd5(md5)
        return

    def __processDeleteCells(self, deleteList, score, eventType):
        intervals = []
        deleteList.sort()
        displayPos = self.grid.getAvgPos(deleteList)
        scoreDelta = abs(score - self.getScore())
        stoneTypes = self.grid.getStoneTypes(deleteList)
        isMulti = len(set(stoneTypes)) > 1
        if isMulti:
            color = self.stoneColors.get(10, None)
            intervals.append(Func(self.displayGameText, 'special_score', str(scoreDelta), self.scorePos + displayPos, None, color))
        else:
            color = self.stoneColors.get(stoneTypes[0], None)
            intervals.append(Func(self.displayGameText, 'normal_score', str(scoreDelta), self.scorePos + displayPos, None, color))
        if eventType != 0:
            intervals.append(Func(self.displayEventType, eventType, self.eventPos + displayPos))
        groupIDsToBreak = []
        cellList = []
        for idx in deleteList:
            cellList.append(self.grid.removeCell(idx, False))

        intervals.extend(self.__getDeleteIntervals(cellList))
        return Parallel(*intervals)

    def __getDeleteIntervals(self, cellList):
        deleteIntervals = []
        for cell in cellList:
            deleteIntervals.append(cell.getDeleteInterval(Func(self.playSound, 'deleteSpecialCell')))

        if len(deleteIntervals) > 0:
            deleteIntervals.append(Func(self.playSound, 'deleteCells'))
        return deleteIntervals

    def __processFallingCells(self, fallList):
        fallingIntervals = []
        for (fromIdx, toIdx) in zip(fallList[0::2], fallList[1::2]):
            if fromIdx != toIdx:
                cell = self.grid.moveCellTo(fromIdx, toIdx)
                (fromX, fromY) = self.grid.indexToXY(fromIdx)
                (toX, toY) = self.grid.indexToXY(toIdx)
                newPos = self.grid.getCellPosition(toIdx)
                fallspeed = abs(toY - fromY) * self.fallingSpeed
                fallingIntervals.append(cell.getFallingInterval(fallspeed, newPos))

        if len(fallingIntervals) > 0:
            fallingIntervals.append(Func(self.playSound, 'fallingCells'))
        return Parallel(*fallingIntervals)

    def __processBreakConnections(self, breakIdxList):
        groupIDsToBreak = []
        for idx in breakIdxList:
            cell = self.grid[idx]
            if cell and not cell.isEmpty():
                groupID = cell.groupID
                if groupID not in groupIDsToBreak:
                    groupIDsToBreak.append(groupID)
            else:
                logging.warning('InterfaceHacker.__processBreakConnections: empty cell at %d ', idx)

        self.grid.breakConnections(groupIDsToBreak)
        return

    def displayEventType(self, eventType, displayPos):
        eventMap = {(InterfaceHackerGame.EVENT_COOL): 'Cool', (InterfaceHackerGame.EVENT_GREAT): 'Great', 
           (InterfaceHackerGame.EVENT_IMPRESSIVE): 'Impressive', 
           (InterfaceHackerGame.EVENT_SOPHISTICATED): 'Sophisticated', 
           (InterfaceHackerGame.EVENT_EXCELLENT): 'Excellent'}
        eventText = eventMap.get(eventType, None)
        if eventText:
            self.displayGameText('special_event', TextCatalog.getClienttext('SpecialEvent' + eventText), displayPos)
            self.playSound('specialEvent' + eventText)
        else:
            logging.error('displayEventType: unknown eventType %d', eventType)
        return

    def scoreMsgHandler(self, score):
        MiniGameBase.scoreMsgHandler(self, score)
        self.score.update(score)
        self.updateCommandPrompt()
        self.playSound('score')
        return

    def miniGameStageCompleteMsgHandler(self, finishedStageNumber):
        if self.isEffectActive():
            ret = self.cancelEffect()
        self.gameState = InterfaceHackerGame.GAME_STATE_REINIT
        MiniGameBase.miniGameStageCompleteMsgHandler(self, finishedStageNumber)
        self.stopMarking()
        self.clearMovingStone()
        self.intervalQueue.add(Sequence(self.generateClearBoardInterval(), Func(self.sendMiniGameStageCompleteAck)))
        return

    def gameResultMsgHandler(self, *args):
        self.clearMovingStone()
        self.stopMarking()
        MiniGameBase.gameResultMsgHandler(self, *args)
        return

    def _generateClearBoardInterval(self):
        seqList = []
        if self.grid:
            for cell in self.grid:
                if cell and not cell.isEmpty():
                    seqList.append(cell.getDeleteInterval())

        return Parallel(*seqList)

    def __destroyNextMovingStone(self):
        if self.nextMovingStone:
            self.nextMovingStone.destroy()
            self.nextMovingStone = None
        return

    def __createNextMovingStone(self, nextWidthHeight, nextStoneData):
        self.__destroyNextMovingStone()
        nextWidth = nextWidthHeight & 15
        nextHeight = nextWidthHeight >> 4
        if nextWidth > 0 and nextHeight > 0:
            unpackedNextStoneData = unpack(nextStoneData, nextHeight * nextWidth & 1 == 0)
            self.nextMovingStoneData = (nextWidth, nextHeight, unpackedNextStoneData)
            nextMovingStoneShowX = 2 - self.nextMovingStoneData[0] // 2
            nextMovingStoneShowY = 2 - self.nextMovingStoneData[1] // 2
            self.nextMovingStone = InterfaceHackerCellGroup(self.grid, self.nextMovingStoneData[0], self.nextMovingStoneData[1], 0, self.nextMovingStonePositionNodePath, self.nextMovingStoneNodePath, nextMovingStoneShowX, nextMovingStoneShowY, self.nextMovingStoneData[2])
        else:
            self.nextMovingStoneData = None
        return

    def __setupMovingStone(self, currentFallSpeed, currentStartPositionX, nextWidthHeight, nextStoneData):
        if self.grid is None:
            logging.error('setupMovingStone is called before the board has been initialized!!')
            return
        if self.nextMovingStoneData is None:
            logging.error('setupMovingStone is called before the first movingstone has been initialized')
            return
        if self.movingStone is not None:
            logging.error('setupMovingStone is called but there is still a moving stone active')
            return
        self.currentGroupID = self.currentGroupID + 1
        self.movingStone = InterfaceHackerCellGroup(self.grid, self.nextMovingStoneData[0], self.nextMovingStoneData[1], self.currentGroupID, self.movingStonePositionNodePath, self.movingStoneNodePath, currentStartPositionX, 0, self.nextMovingStoneData[2], self.__movingStoneLeftPressCallback, self.__movingStoneLeftReleaseCallback, None)
        if self.movingStone.canBePlaced():
            self.__createNextMovingStone(nextWidthHeight, nextStoneData)
            self.movingStoneToRotatePath.setPos(self.movingStone.getMid())
            self.movingStoneFromRotatePath.setPos(-self.movingStone.getMid())
            self.movingDownInterval = Sequence(Wait(currentFallSpeed), Func(self.doMoveDown))
            self.movingDownInterval.loop()
            self.gameState = InterfaceHackerGame.GAME_STATE_PLAYING
        return

    def clearBoard(self):
        self.gameState = InterfaceHackerGame.GAME_STATE_EMPTYBOARD
        SelectionLogicMixin.resetSelectionLogic(self)
        self.currentGroupID = 0
        if self.grid:
            self.grid.destroy()
            self.grid = None
        return

    def clearBackgroundBoard(self):
        if self.commandPromptBlinkInterval:
            commandPromptBlinkInterval = self.commandPromptBlinkInterval
            self.commandPromptBlinkInterval = None
            commandPromptBlinkInterval.finish()
        return

    def clearMovingStone(self):
        if self.movingStone:
            self.movingStone.destroy()
            self.movingStone = None
        if self.movingDownInterval:
            movingDownInterval = self.movingDownInterval
            self.movingDownInterval = None
            movingDownInterval.finish()
        self.__movingStoneLeftReleaseCallback(None, None)
        return

    def __addRotateAnimation(self, deltaVec):
        toPos = self.movingStoneAnimNodePath.getPos()
        fromPos = toPos
        self.movingStoneToRotatePath.setPos(self.movingStone.getMid())
        self.movingStoneFromRotatePath.setPos(-self.movingStone.getMid())
        return

    def moveLeft(self):
        isOk = False
        if self.movingStone:
            isOk = self.movingStone.moveLeft()
            if isOk:
                self.playSound('move')
        return isOk

    def moveRight(self):
        isOk = False
        if self.movingStone:
            isOk = self.movingStone.moveRight()
            if isOk:
                self.playSound('move')
        return isOk

    def moveRotate(self):
        if self.movingStone:
            oldPos = self.movingStonePositionNodePath.getPos()
            if self.movingStone.moveRotate():
                self.playSound('rotate')
                newPos = self.movingStonePositionNodePath.getPos()
                diffPos = newPos - oldPos
                self.__addRotateAnimation(diffPos)
        return

    def moveDown(self):
        if self.movingDownInterval:
            self.doMoveDown()
        return

    def doMoveDown(self):
        isOk = False
        if self.grid is not None:
            if self.movingStone:
                if self.movingDownInterval and (self.gameState == InterfaceHackerGame.GAME_STATE_PLAYING or self.gameState == InterfaceHackerGame.GAME_STATE_SELECTION):
                    isOk = self.movingStone.moveDown()
                    isOk or self.playSound('placeStone')
                    placeIndex = self.movingStone.getIndexInGrid()
                    numRightRotations = self.movingStone.getNumRightRotations()
                    movingDownInterval = self.movingDownInterval
                    self.movingDownInterval = None
                    self.movingStone.placeIntoGrid(self.selectStoneCallBack, None, self.enterStoneCallBack, self.leaveStoneCallBack)
                    self.clearMovingStone()
                    self.downKeyDownUp()
                    MessageOut(interfaceHackerPlaceStoneMsg, Byte(placeIndex), Byte(numRightRotations), self.grid.getMd5())
                    movingDownInterval.finish()
                    SelectionLogicMixin.updateCurrentSelection(self)
        else:
            self.clearMovingStone()
        return isOk

    def isGameRunning(self):
        return self.gameState == InterfaceHackerGame.GAME_STATE_PLAYING or self.gameState == InterfaceHackerGame.GAME_STATE_SELECTION

    def closeGame(self):
        MiniGameBase.closeGame(self)
        self.clearMovingStone()
        self.stopMarking()
        self.downKeyDownUp()
        return

    def leftKeyDown(self):
        if self.gameState == InterfaceHackerGame.GAME_STATE_PLAYING or self.gameState == InterfaceHackerGame.GAME_STATE_SELECTION:
            self.moveLeft()
        return

    def rightKeyDown(self):
        if self.gameState == InterfaceHackerGame.GAME_STATE_PLAYING or self.gameState == InterfaceHackerGame.GAME_STATE_SELECTION:
            self.moveRight()
        return

    def rotateKeyDown(self):
        if self.gameState == InterfaceHackerGame.GAME_STATE_PLAYING or self.gameState == InterfaceHackerGame.GAME_STATE_SELECTION:
            self.moveRotate()
        return

    def placeKeyDown(self):
        if self.gameState == InterfaceHackerGame.GAME_STATE_PLAYING or self.gameState == InterfaceHackerGame.GAME_STATE_SELECTION:
            self.downKeyDownUp()
            self.downKeyStateInterval = Sequence(Func(self.__moveDownRepeat), Wait(self.downKeyTime2))
            self.downKeyStateInterval.loop()
        return

    def __moveDownRepeat(self):
        if self.downKeyStateInterval:
            self.moveDown()
        return

    def downKeyDown(self):
        if self.gameState == InterfaceHackerGame.GAME_STATE_PLAYING or self.gameState == InterfaceHackerGame.GAME_STATE_SELECTION:
            self.downKeyDownUp()
            self.downKeyStateInterval = Sequence(Func(self.__moveDownRepeat), Wait(self.downKeyTime))
            self.downKeyStateInterval.loop()
        return

    def downKeyDownUp(self):
        if self.downKeyStateInterval:
            interval = self.downKeyStateInterval
            self.downKeyStateInterval = None
            interval.finish()
        return

    def __getMousePos(self):
        if base.mouseWatcherNode and base.mouseWatcherNode.hasMouse():
            mouseX = base.mouseWatcherNode.getMouseX()
            mouseY = base.mouseWatcherNode.getMouseY()
            mousePos = self.gridFrame.getRelativePoint(render2d, Vec3(mouseX, 0, mouseY))
            mousePos -= Vec3(self.cellSizeX / 2, 0, self.cellSizeY / 2)
            return (int(mousePos[0] / self.cellSizeX), int(mousePos[2] / self.cellSizeY))
        return

    def __movingStoneLeftPressCallback(self, cell, mouseparams):
        self.oldMousePos = self.__getMousePos()
        self.wasMouseDrag = False
        if self.mouseCheckInterval is not None:
            self.mouseCheckInterval.loop()
        return

    def __movingStoneLeftReleaseCallback(self, cell, mouseparams):
        if self.mouseCheckInterval is not None:
            self.mouseCheckInterval.finish()
        if not self.wasMouseDrag and self.currentMarkType < 0:
            self.moveRotate()
        return

    def __movingStoneMouseLogic(self):
        if self.oldMousePos and self.grid and self.movingStone and self.gameState == InterfaceHackerGame.GAME_STATE_PLAYING:
            newMousePos = self.__getMousePos()
            if newMousePos:
                if self.currentMarkType < 0:
                    if newMousePos[1] > self.oldMousePos[1]:
                        self.wasMouseDrag = True
                        while self.movingStone.positionY < newMousePos[1] and self.moveDown():
                            pass

                    elif newMousePos[0] < self.oldMousePos[0]:
                        self.wasMouseDrag = True
                        while self.movingStone.positionX > newMousePos[0] and self.moveLeft():
                            pass

                    elif newMousePos[0] > self.oldMousePos[0]:
                        self.wasMouseDrag = True
                        while self.movingStone.positionX < newMousePos[0] and self.moveRight():
                            pass

                self.oldMousePos = newMousePos
        return

    def startMarking(self, areaTypeId, callBack=None, selectionCallBack=None, effectName=None, markingColorScaleCallback=None, startCellIndex=None):
        self.gameState = InterfaceHackerGame.GAME_STATE_SELECTION
        SelectionLogicMixin.startMarking(self, areaTypeId, callBack, selectionCallBack, effectName, markingColorScaleCallback, startCellIndex=startCellIndex)
        return

    def selectStoneCallBack(self, cell, mouseWatcher):
        if self.gameFinished:
            return
        if self.gameState == InterfaceHackerGame.GAME_STATE_SELECTION:
            self.selectingCompletedHandler(cell.cellIndex)
        return

    def selectingCompletedHandler(self, index):
        ret = self.markingCompletedHandler(index)
        if ret:
            self.gameState = InterfaceHackerGame.GAME_STATE_RUNING_EFFECT
        return

    def showEndScreen(self):
        self.__destroyNextMovingStone()
        self.clearMovingStone()
        self.stopMarking()
        self.clearBoard()
        self.stopBlinkCommandPrompt()
        self.intervalQueue.add(Sequence(Func(self.clearBackgroundBoard)))
        if self.gameResult == GR_Victory:
            self.intervalQueue.add(Sequence(*self.characterAnimations.characterAnimationIntervals['anim_end_win']))
        else:
            self.intervalQueue.add(Sequence(*self.characterAnimations.characterAnimationIntervals['anim_end_lose']))
        self.intervalQueue.add(Sequence(Func(self.gameField.stash), Func(MiniGameBase.showEndScreen, self)))
        return

    def rejectEffectCallback(self, effect):
        self.gameState = InterfaceHackerGame.GAME_STATE_PLAYING
        return


# return  # was bare module-level return

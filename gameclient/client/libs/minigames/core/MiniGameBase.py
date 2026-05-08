# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\MiniGameBase.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from panda3d.core import Vec2, Vec3, Vec4, TextNode, PlaneNode, Plane
from direct.interval.IntervalGlobal import *
from direct.interval.FunctionInterval import Func
from direct.interval.FunctionInterval import Wait
from direct.interval.MetaInterval import Sequence
from direct.gui.DirectGui import DirectButton
import direct.gui.DirectGuiGlobals as DGG
from proto.framework.Service import Service, handle, Command
from proto.framework.TextCatalog import TextCatalog
from proto.framework.Configurable import Configurable
from proto.engine.MouseCursor import MouseCursor
from proto.engine.SoundSource import SoundSource
from proto.gui.OrderedGeom import OrderedGeom
from proto.gui.Graphics2D import emptyFrameFromVec4, v2t3, v3t2, textureFrame
from client.libs.network.Protocol import miniGameTimeLeftMsg, miniGameScoreMsg, miniGameResultMsg
from client.libs.network.Protocol import miniGameAbortMsg, miniGameInitAckMsg, miniGameInfoScreenAckMsg
from client.libs.network.Protocol import useToolbagItemMsg, rejectedMsg, miniGameStageAckMsg, miniGameStageCompleteMsg
from client.libs.network.Protocol import miniGameProgressTextMsg, miniGameOpponentProgressMsg, miniGameScoreEnhancerProgressMsg
from client.libs.network.Protocol import MT_Duel, MT_Normal, GR_Defeat, GR_Draw, GR_Victory, GR_Cancel
from client.libs.network.Message import MessageOut
from client.libs.network.Handler import Handler
from client.libs.network.MessageDispatcher import MessageDispatcher
from client.libs.network.AnswerDispatcher import AnswerDispatcher
from client.libs.PlayerCharacterRegistry import getOwnPlayer
from client.libs.OwnPlayerCharacter import OwnPlayerCharacter
from client.libs.gui.gamegui.GameGUI import GameGUI
from client.libs.TutorialLogic import isTutorialEnabled
from client.libs.minigames.core.IntervalQueue import IntervalQueue
from client.libs.minigames.core.OutroMasked import OutroMasked
from client.libs.minigames.core.InfoScreen import InfoScreen
from client.libs.minigames.core.ParabolicCurve import ParabolicCurve
from client.libs.minigames.core.Timer import Timer
from client.libs.minigames.core.Score import Score
from client.libs.minigames.core.WinLoose import WinLoose
from client.libs.minigames.core.GameProgress import GameProgress
from client.libs.minigames.core.InGameProgress import InGameProgress
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName, finishAllPendingIntervals
from client.libs.minigames.core.IntervalQueue import IntervalQueue
from client.libs.minigames.core.GameProgressMessageManager import GameProgressMessageManager
from client.libs.minigames.effects.EffectWinGame import EffectWinGame
from client.libs.minigames.effects.EffectTimeBonus import EffectTimeBonus
from client.libs.minigames.effects.EffectScoreEnhancer import EffectScoreEnhancer
from client.libs.minigames.effects.EffectAlarmLevelManipulator import EffectAlarmLevelManipulator
from client.libs.minigames.effects.EffectMasterAlarmLevelManipulator import EffectMasterAlarmLevelManipulator
from client.libs.minigames.effects.EffectLifeSaver import EffectLifeSaver
from client.libs.minigames.effects.VisualEffectTimeBonus import VisualEffectTimeBonus
from client.libs.minigames.effects.VisualEffectScoreEnhancer import VisualEffectScoreEnhancer
from client.libs.minigames.effects.VisualEffectAlarmLevelManipulator import VisualEffectAlarmLevelManipulator
from client.libs.minigames.effects.VisualEffectMasterAlarmLevelManipulator import VisualEffectMasterAlarmLevelManipulator
from client.libs.minigames.effects.VisualEffectLifeSaver import VisualEffectLifeSaver
from client.libs.minigames.core.ScoreEnhancerProgressBarWidget import ScoreEnhancerProgressBarWidget
from client.libs.gui.gamegui.utilities import getRankName
from client.libs.gui.gamegui.DialogFactory import DialogFactory
import client.libs.globalObjects as globalObjects

class MiniGameBase(Configurable, Service, SoundSource):

    def __init__(self, configPath, messageDispatcher, scrollingGameTextManager, miniGameUnitFrame):
        self.gameName = ''
        self.gameTextID = None
        self.scrollingGameTextManager = scrollingGameTextManager
        self.miniGameUnitFrame = miniGameUnitFrame
        self.mainWindow = None
        self.mainWindowPos = Vec2(0, 0)
        self.mainWindowWhite = None
        self.scoreEnhancerProgress = None
        self.gridFrame = None
        self.gameField = None
        self.gameFieldPos = Vec2(0, 0)
        self.cellFactory = None
        self.closeCancelButton = None
        self.closeButtonGeom = None
        self.cancelButtonGeom = None
        self.closeButtonPos = Vec2(0, 0)
        self.trigger = None
        self.scoreEnhancerProgressBarPosition = Vec2(0, 0)
        self.toolbarPosition = Vec3(323, 0, 546)
        self.leftUnitFramePosition = Vec3(0, 0, 0)
        self.rightUnitFramePosition = Vec3(0, 0, 0)
        self.minigameUnitFramePosition = Vec2(0, 0)
        self.__effects = {}
        self.__currentUsedEffect = None
        self.__visualEffects = {}
        self.__currentEffectInterval = None
        self.__score = 0
        self.__state = 0
        self.intervalQueue = IntervalQueue()
        self.sentItemUse = False
        self.outroSeq = None
        self.progressMessageManagerConfig = ''
        self.infoScreen = None
        self.endScreen = None
        self.gameResult = 0
        self.sendMessage = None
        self.stoneColors = {}
        Configurable.__init__(self, configPath)
        Service.__init__(self, self.__class__.__name__)
        self.deactivate()
        self.parentMessageDispatcher = messageDispatcher
        self.messageDispatcher = MessageDispatcher()
        self.answerDispatcher = AnswerDispatcher()
        self.answerDispatcher.next = self.messageDispatcher
        self.messageDispatcher.registerHandler(miniGameTimeLeftMsg, Handler(self.timeLeftMsgHandler))
        self.messageDispatcher.registerHandler(miniGameScoreMsg, Handler(self.scoreMsgHandler))
        self.messageDispatcher.registerHandler(miniGameResultMsg, Handler(self.gameResultMsgHandler))
        self.messageDispatcher.registerHandler(miniGameStageCompleteMsg, Handler(self.miniGameStageCompleteMsgHandler))
        self.messageDispatcher.registerHandler(miniGameProgressTextMsg, Handler(self.miniGameProgressTextMsgHandler))
        self.messageDispatcher.registerHandler(miniGameOpponentProgressMsg, Handler(self.opponentProgressMsgHandler))
        self.messageDispatcher.registerHandler(miniGameScoreEnhancerProgressMsg, Handler(self.scoreEnhancerProgressMsgHandler))
        self.answerDispatcher.registerAnswerHandler(useToolbagItemMsg, Handler(self.handleEffectAnswer))
        self.outro = OutroMasked(configPath)
        self.parabola = ParabolicCurve(configPath)
        self.skipIntro = False
        self.hasBeenClosed = False
        self.winGameMsgId = 0
        self.drawGameMsgId = 0
        self.looseGameMsgId = 0
        self.looseGameTimeOutMsgId = 0
        self.finishGameWaitTime = 5
        self.startGameWaitTime = 0
        self.finishedStage = 0
        self.currentStage = 0
        self.numStages = 0
        self.minigameType = MT_Normal
        self.msgBoxDialog = None
        self.gameResult = None
        self.gameFinished = False
        self.infoScreenActive = False
        self.endScreenActive = False
        self.boardFilled = False
        self.addEffect('win', EffectWinGame(self))
        self.addEffect('timebonus', EffectTimeBonus(self))
        self.addEffect('scoreenhancer', EffectScoreEnhancer(self))
        self.addEffect('alarmlevelmanipulator', EffectAlarmLevelManipulator(self))
        self.addEffect('masteralarmmanipulator', EffectMasterAlarmLevelManipulator(self))
        self.addEffect('lifesaver', EffectLifeSaver(self))
        self.addVisualEffect('TimeBonus', VisualEffectTimeBonus(self.pop('timeBonusEffect')))
        self.addVisualEffect('ScoreEnhancer', VisualEffectScoreEnhancer(self.pop('scoreEnhancerEffect')))
        self.addVisualEffect('AlarmLevelManipulator', VisualEffectAlarmLevelManipulator(self.pop('alarmLevelManipulatorEffect')))
        self.addVisualEffect('MasterAlarmLevelManipulator', VisualEffectMasterAlarmLevelManipulator(self.pop('masterAlarmLevelManipulatorEffect')))
        self.addVisualEffect('LifeSaver', VisualEffectLifeSaver(self.pop('lifeSaverEffect')))
        return

    def activate(self):
        result = Service.activate(self)
        messenger.send('minigame-activate', [self])
        return result

    def deactivate(self):
        result = Service.deactivate(self)
        messenger.send('minigame-deactivate', [self])
        return result

    def setWinGameMsgId(self, winGameMsgId):
        self.winGameMsgId = winGameMsgId
        return

    def setLooseGameMsgId(self, looseGameMsgId):
        self.looseGameMsgId = looseGameMsgId
        if self.looseGameTimeOutMsgId == 0:
            self.setLooseGameTimeOutMsgId(self.looseGameMsgId)
        return

    def setLooseGameTimeOutMsgId(self, value):
        self.looseGameTimeOutMsgId = value
        return

    def setDrawGameMsgId(self, drawGameMsgId):
        self.drawGameMsgId = drawGameMsgId
        return

    def setFinishGameWaitTime(self, finishGameWaitTime):
        self.finishGameWaitTime = finishGameWaitTime
        return

    def setGameName(self, gameName):
        self.gameName = gameName
        return

    def getGameName(self):
        return self.gameName

    def setGameTextID(self, gameTextID):
        self.gameTextID = gameTextID
        return

    def getGameTextID(self):
        return self.gameTextID

    def destroy(self):
        self.messageDispatcher.reset()
        self.messageDispatcher = None
        self.answerDispatcher = None
        self.parentMessageDispatcher = None
        self.sendMessage = None
        self.infoScreenActive = False
        if self.infoScreen is not None:
            self.infoScreen.destroy()
            self.infoScreen = None
        if self.endScreen is not None:
            self.endScreen.destroy()
            self.endScreen = None
        self.endScreenActive = False
        if self.outroSeq:
            self.outroSeq.finish()
            self.outroSeq = None
        self.scrollingGameTextManager.finishAllPendingIntervals()
        finishAllPendingIntervals(self)
        Service.destroy(self)
        for destroyable in [self.timer, self.score, self.playerGameProgress, self.opponentGameProgress, self.inGameProgress, self.winLoose, self.intervalQueue, self.mainWindow, self.infoScreen]:
            if destroyable:
                destroyable.destroy()

        self.timer = None
        self.mainWindow = None
        self.gridFrame = None
        self.gameField = None
        if self.scoreEnhancerProgress is not None:
            self.scoreEnhancerProgress.destroy()
            self.scoreEnhancerProgress = None
        for effect in list(self.__visualEffects.values()):
            effect.destroy()

        self.__visualEffects = {}
        for effect in list(self.__effects.values()):
            effect.destroy()

        self.__effects = {}
        return

    def daisychainMessageDispatcher(self):
        if self.parentMessageDispatcher and self.parentMessageDispatcher.next != self.answerDispatcher:
            self.messageDispatcher.next = self.parentMessageDispatcher.next
            self.parentMessageDispatcher.next = self.answerDispatcher
        else:
            logging.warning('Could not chain own messageDispatcher')
        return

    def unchainMessageDispatcher(self):
        if self.parentMessageDispatcher:
            if self.messageDispatcher:
                if self.parentMessageDispatcher.next == self.answerDispatcher:
                    self.parentMessageDispatcher.next = self.messageDispatcher.next
                    self.messageDispatcher.next = None
            else:
                self.parentMessageDispatcher.next = None
        return

    def initialize(self):
        self.timer = Timer(self.pop('timer'))
        scorePath = self.pop('score', None)
        self.score = None
        if scorePath:
            self.score = Score(scorePath)
        winLooseInfo = self.pop('winLoose', None)
        playerGameProgressInfo = self.pop('playerGameProgress', None)
        opponentGameProgressInfo = self.pop('opponentGameProgress', None)
        inGameProgressInfo = self.pop('inGameProgress', None)
        infoScreenInfo = self.pop('infoScreen', None)
        endScreenInfo = self.pop('endScreen', None)
        Configurable.initialize(self)
        self.playerGameProgress = None
        if playerGameProgressInfo:
            self.playerGameProgress = GameProgress(playerGameProgressInfo)
        self.opponentGameProgress = None
        if opponentGameProgressInfo:
            self.opponentGameProgress = GameProgress(opponentGameProgressInfo)
        self.inGameProgress = None
        if inGameProgressInfo:
            self.inGameProgress = InGameProgress(inGameProgressInfo)
        self.winLoose = None
        if winLooseInfo:
            self.winLoose = WinLoose(winLooseInfo)
        self.endScreen = None
        if endScreenInfo:
            self.endScreen = InfoScreen(endScreenInfo, self.closeEndScreen)
        if not self.mainWindow:
            self.setMainWindow(None)
            logging.error('No main window frame texture set. We create a default main window without graphics!')
        self.mainWindow.setPos(self.mainWindowPos[0], 0, self.mainWindowPos[1])
        self.mainWindow.stash()
        if self.mainWindowWhite:
            self.mainWindowWhite.reparentTo(self.mainWindow, 4)
            self.mainWindowWhite.stash()
        if self.gameField:
            self.gameField.setPos(self.gameFieldPos[0], 0, self.gameFieldPos[1])
            self.gameField.reparentTo(self.mainWindow, 0)
            self.gameField.stash()
        if self.gridFrame:
            self.gridFrame.reparentTo(self.mainWindow, 2)
        if self.endScreen:
            self.endScreen.reparentTo(self.mainWindow, 2)
            self.endScreen.stash()
        self.timer.reparentTo(self.mainWindow, 1)
        if self.score:
            self.score.reparentTo(self.mainWindow, 1)
        if self.playerGameProgress:
            self.playerGameProgress.reparentTo(self.mainWindow, 1)
        if self.opponentGameProgress:
            self.opponentGameProgress.reparentTo(self.mainWindow, 1)
        if self.inGameProgress:
            self.inGameProgress.reparentTo(self.mainWindow, 1)
        if self.winLoose:
            self.winLoose.reparentTo(self.mainWindow, 2)
        self.progressMessageManager = GameProgressMessageManager(self.progressMessageManagerConfig)
        if infoScreenInfo:
            self.infoScreen = self.createInfoScreen(infoScreenInfo)
        if self.infoScreen:
            self.infoScreen.reparentTo(self.mainWindow, 2)
            self.infoScreen.stash()
        self.scoreEnhancerProgress = ScoreEnhancerProgressBarWidget('data/config/minigames/Generic/score_enhancer_progress_bar.ini')
        if self.scoreEnhancerProgress:
            self.scoreEnhancerProgress.reparentTo(self.mainWindow, 2)
            self.scoreEnhancerProgress.setPos(self.scoreEnhancerProgressBarPosition)
        return

    def shutDown(self):
        self.stopRunningVisualEffect()
        self.intervalQueue.destroy(True)
        self.closeGame()
        if self.progressMessageManager:
            self.progressMessageManager.destroy()
        if self.mainWindow:
            self.mainWindow.stash()
            self.mainWindow.setColorOff()
        if self.mainWindowWhite:
            self.mainWindowWhite.stash()
        if self.gameField:
            self.gameField.unstash(0)
        if self.gridFrame:
            self.gridFrame.unstash(2)
        if self.timer is not None:
            self.timer.unstash()
        if self.score:
            self.score.unstash()
        if self.playerGameProgress:
            self.playerGameProgress.unstash()
        if self.opponentGameProgress:
            self.opponentGameProgress.unstash()
        if self.inGameProgress:
            self.inGameProgress.unstash()
        if self.winLoose:
            self.winLoose.unstash()
        self.deactivate()
        return

    def stash(self):
        self.mainWindow.stash()
        return

    def unstash(self):
        self.mainWindow.unstash()
        return

    def stashChildren(self):
        for node in [self.gridFrame, self.gameField, self.timer, self.score, self.playerGameProgress, self.opponentGameProgress, self.inGameProgress, self.winLoose, self.infoScreen]:
            if node:
                node.stash()

        return

    def switchCloseCancelButtonState(self, enabled):
        buttonGeom = None
        if enabled:
            if self.closeButtonGeom is not None:
                buttonGeom = self.closeButtonGeom.geom
        elif self.cancelButtonGeom is not None:
            buttonGeom = self.cancelButtonGeom.geom
        if buttonGeom is not None:
            if self.closeCancelButton is not None:
                self.closeCancelButton['geom'] = buttonGeom
            else:
                self.closeCancelButton = DirectButton(pos=v2t3(self.closeButtonPos), pressEffect=0, relief=None, parent=self.mainWindow, geom=buttonGeom, sortOrder=1, command=self.closeButtonClickedHandler)
        return

    def setMainWindow(self, data):
        self.mainWindow = textureFrame(data, parent=globalObjects.getMiniGameParent(), sortOrder=3)
        w = self.mainWindow.getWidth()
        h = self.mainWindow.getHeight()
        self.parabola.setFrameWidth(w)
        self.parabola.setFrameHeight(h)
        self.outro.setFrameWidth(w)
        self.outro.setFrameHeight(h)
        return

    def setMainWindowWhite(self, data):
        return

    def setMainWindowPos(self, data):
        self.mainWindowPos = data
        return

    def setGridFrame(self, data):
        self.gridFrame = emptyFrameFromVec4(data)
        return

    def setGameFieldPos(self, data):
        self.gameFieldPos = data
        return

    def setGameField(self, data):
        self.gameField = textureFrame(data, parent=self.mainWindow, sortOrder=0)
        return

    def setIntroDuration(self, data):
        self.introDuration = data
        return

    def setToolbarPosition(self, data):
        self.toolbarPosition = Vec3(*v2t3(data))
        return

    def setLeftUnitFramePosition(self, data):
        self.leftUnitFramePosition = Vec3(*v2t3(data))
        return

    def setRightUnitFramePosition(self, data):
        self.rightUnitFramePosition = Vec3(*v2t3(data))
        return

    def setMinigameUnitFramePosition(self, data):
        self.minigameUnitFramePosition = data
        return

    def setCloseButton(self, data):
        if data:
            self.closeButtonGeom = OrderedGeom(data, {'MO': 2, 'pressed': 1})
        return

    def setCancelButton(self, data):
        if data:
            self.cancelButtonGeom = OrderedGeom(data, {'MO': 2, 'pressed': 1})
        return

    def setCloseButtonPos(self, data):
        self.closeButtonPos = data
        return

    def setProgressMessageManagerConfig(self, data):
        self.progressMessageManagerConfig = data
        return

    def showCloseCancelButton(self, enabled):
        if self.closeCancelButton:
            if enabled:
                self.closeCancelButton.show()
            else:
                self.closeCancelButton.hide()
        return

    def setScoreEnhancerProgressBarPosition(self, value):
        self.scoreEnhancerProgressBarPosition = Vec3(*v2t3(value))
        return

    def infoScreenMsgHandler(self, hasSecurityStones, gameDuration, skillLevel, minigameType, initialScore, **kwds):
        self.sendMessage = None
        self.showCloseCancelButton(True)
        self.switchCloseCancelButtonState(True)
        self.minigameType = minigameType
        self.startGame()
        if self.gameField:
            self.gameField.stash()
        if self.miniGameUnitFrame:
            self.miniGameUnitFrame.reparentTo(self.mainWindow, 5)
            self.miniGameUnitFrame.update(skillLevel)
        self.__score = initialScore
        self.timer.update(gameDuration)
        if self.scoreEnhancerProgress:
            self.scoreEnhancerProgress.updateCountdown(0, 0, 0)
            self.scoreEnhancerProgress.show()
            self.scoreEnhancerProgress.resetBgFrameColor()
        if self.infoScreen:
            self.infoScreen.update(gameType=(minigameType == MT_Duel), securityStones=hasSecurityStones, skill=skillLevel, **kwds)
        if self.winLoose:
            self.winLoose.update(WinLoose.STATE_NO_WINNER)
        if self.numStages > 0:
            if self.playerGameProgress:
                self.playerGameProgress.setMaxProgress(self.numStages)
            if self.opponentGameProgress and self.minigameType == MT_Duel:
                self.opponentGameProgress.setMaxProgress(self.numStages)
        elif self.playerGameProgress:
            self.playerGameProgress.setMaxProgress(0)
        if self.opponentGameProgress:
            self.opponentGameProgress.setMaxProgress(0)
        if self.opponentGameProgress:
            self.opponentGameProgress.update(0)
        self.updateInGameProgress(0)
        if self.inGameProgress:
            self.inGameProgress.update(0)
        if self.minigameType == MT_Duel:
            self.gridFrame.unbind(DGG.B1PRESS)
            if self.winLoose:
                self.winLoose.setHasOpponent(True)
        elif self.winLoose:
            self.winLoose.setHasOpponent(False)
        self.switchCloseCancelButtonState(False)
        self.playSound('start')
        self.showInfoScreen()
        return

    def createInfoScreen(self, infoScreenInfo):
        ret = None
        if infoScreenInfo:
            ret = InfoScreen(infoScreenInfo, self.closeInfoScreen, self)
        return ret

    def showInfoScreen(self):
        self.closeEndScreen(doFinish=False)
        if not self.infoScreenActive:
            if self.infoScreen:
                self.infoScreen.unstash()
            self.infoScreenActive = True
        if self.infoScreen:
            self.infoScreen.startBlink(self.minigameType == MT_Duel)
        return

    def closeInfoScreen(self, dockToolbar=True):
        if self.infoScreenActive:
            if self.infoScreen:
                self.infoScreen.stash()
            self.infoScreenActive = False
            MessageOut(miniGameInfoScreenAckMsg)
            if dockToolbar:
                self.dockToolBar()
        return

    def showEndScreen(self):
        if not self.endScreenActive:
            self.endScreenActive = True
            self.gameField.stash()
            if self.endScreen:
                self.endScreen.unstash()
                self.showCloseCancelButton(False)
            else:
                self.closeEndScreen()
            if self.gameResult == GR_Victory:
                self.playSound('won')
            elif self.gameResult == GR_Draw:
                self.playSound('loose')
                if self.winLoose:
                    self.winLoose.update(WinLoose.STATE_WINNER_OPPONENT)
            elif self.gameResult == GR_Defeat:
                if not self.hasBeenClosed:
                    self.playSound('loose')
                else:
                    self.playSound('cancel')
        return

    def closeEndScreen(self, doFinish=True):
        if self.endScreenActive:
            if self.endScreen:
                self.endScreen.stash()
            self.endScreenActive = False
            if self.sendMessage is not None:
                messenger.send(*self.sendMessage)
                self.sendMessage = None
        if doFinish:
            self.finishGame()
        return

    def initMsgHandler(self):
        if self.gameField:
            self.gameField.unstash(0)
        MessageOut(miniGameInitAckMsg)
        self.boardFilled = True
        return

    def closeButtonClickedHandler(self):
        self.hasBeenClosed = True
        MessageOut(miniGameAbortMsg)
        return

    def timeLeftMsgHandler(self, time):
        self.timer.update(time)
        return

    def scoreMsgHandler(self, score):
        self.__score = score
        return

    def gameResultMsgHandler(self, result, deltaSkillPoints, timeBonus, ELOPoints, deltaELOPoints, time, level, bestTime, bestLevel, duelRank, isNewRankScore, opponentTime):
        self.gameFinished = True
        self.gameResult = result
        if self.trigger is not None:
            if self.gameResult == GR_Victory:
                self.sendMessage = (
                 'miniGameWon', [self.trigger.getOriginalObjectID()])
            elif self.gameResult == GR_Draw:
                self.sendMessage = (
                 'miniGameDraw', [self.trigger.getOriginalObjectID()])
            elif self.gameResult == GR_Defeat:
                self.sendMessage = (
                 'miniGameLost', [self.trigger.getOriginalObjectID()])
        self.closeInfoScreen(dockToolbar=False)
        self.intervalQueue.add(self.generateClearBoardInterval())
        if self.endScreen:
            newRankScore = False
            if isTutorialEnabled():
                gameType = 2
            else:
                gameType = int(self.minigameType == MT_Duel)
            self.endScreen.update(gameType=gameType, won=result == GR_Victory, newRankScore=isNewRankScore, deltaSkillPoints=deltaSkillPoints, timeBonus=timeBonus, time=Timer.getFormatedTimeString(time), level=level, ELO=ELOPoints, deltaELOPoints=abs(deltaELOPoints), bestTime=Timer.getFormatedTimeString(bestTime), bestLevel=bestLevel, opponentTime=Timer.getFormatedTimeString(opponentTime), duelRank=getRankName('Duellist', duelRank), description=TextCatalog.getClienttext(self.getGameTextID()))
            self.endScreen.stash()
        self.unchainMessageDispatcher()
        if self.gameResult == GR_Cancel:
            self.intervalQueue.add(Func(self.closeEndScreen))
        else:
            self.intervalQueue.add(Func(self.showEndScreen))
        if self.scoreEnhancerProgress:
            self.intervalQueue.add(Func(self.scoreEnhancerProgress.hide))
        self.intervalQueue.add(Func(self.undockToolBar))
        return

    def miniGameStageCompleteMsgHandler(self, finishedStageNumber):
        if finishedStageNumber == self.finishedStage:
            redoStage = True
        else:
            redoStage = False
        self.finishedStage = finishedStageNumber
        if not redoStage:
            if self.numStages == self.finishedStage:
                self.playSound('finishLastLevel')
            else:
                self.playSound('finishLevel')
        return redoStage

    def sendMiniGameStageCompleteAck(self):
        MessageOut(miniGameStageAckMsg)
        self.currentStage = self.finishedStage
        if self.playerGameProgress:
            self.playerGameProgress.update(self.currentStage, enableBlinkProgress=True)
        if self.inGameProgress:
            self.inGameProgress.update(1)
        return

    def miniGameProgressTextMsgHandler(self, textID):
        np = self.progressMessageManager.getAnimatedProgressMessage(textID)
        np.reparentTo(self.mainWindow)
        return

    def opponentProgressMsgHandler(self, progress):
        if self.minigameType == MT_Duel:
            if self.opponentGameProgress:
                if self.playerGameProgress:
                    self.playerGameProgress.update(self.currentStage)
                self.opponentGameProgress.update(int(progress.toFloat() * self.opponentGameProgress.maxProgress))
            else:
                logging.error('opponentProgressMsgHandler: got an opponentProgressMsg but no opponentGameProgress defined in ini file')
        else:
            logging.error('opponentProgressMsgHandler: got an opponentProgressMsg but this game is no duel')
        return

    def scoreEnhancerProgressMsgHandler(self, bonus, remain, total):
        if self.scoreEnhancerProgress:
            self.scoreEnhancerProgress.updateCountdown(bonus, remain, total)
        return

    def getScore(self):
        return self.__score

    def __switchInputToMinigames(self):
        gui = GameGUI.getSingleton()
        if gui:
            gui.enableMainGameInput(False, GameGUI.LB_MINIGAME)
        return

    def __switchInputToMaingame(self):
        gui = GameGUI.getSingleton()
        if gui:
            gui.enableMainGameInput(True, GameGUI.LB_MINIGAME)
        return

    def startGame(self):
        self.gameFinished = False
        self.finishedStage = 0
        self.currentStage = 0
        self.hasBeenClosed = False
        if self.score:
            self.score.update(self.__score)
        if not self.isActivated():
            self.__switchInputToMinigames()
            self.daisychainMessageDispatcher()
            self.finalizeStartGame()
            self.activate()
        return

    def introAnimation(self, mouseX, mouseY):
        self.startPos = globalObjects.getTopLeft4by3().getRelativePoint(render2d, Vec3(mouseX, 0, mouseY))
        self.endPos = Vec3(self.mainWindowPos[0], 0, self.mainWindowPos[1])
        deltaPos = Vec3(self.endPos[0] - self.startPos[0], 0, self.endPos[2] - self.startPos[2])
        self.outro.setPositions(self.startPos, self.endPos)
        self.mainWindow.setPos(self.startPos)
        self.mainWindow.setScale(0)
        self.dockUnitFrames()
        intro = Sequence(Wait(0.4), Parallel(LerpScaleInterval(self.mainWindow, self.introDuration, 1), LerpFunc(self.parabola.parabolaFuncScale, self.introDuration, extraArgs=[self.mainWindow, self.startPos, deltaPos])))
        self.intervalQueue.add(intro)
        if self.skipIntro:
            self.intervalQueue.destroy(completeAllIntervals=True)
        self.mainWindow.unstash()
        return

    def finalizeStartGame(self):
        mouseX = 0
        mouseY = 0
        if base.mouseWatcherNode and base.mouseWatcherNode.hasMouse():
            mouseX = base.mouseWatcherNode.getMouseX()
            mouseY = base.mouseWatcherNode.getMouseY()
        self.introAnimation(mouseX, mouseY)
        return

    def dockToolBar(self):
        gui = GameGUI.getSingleton()
        if gui:
            if gui.toolBar and gui.toolBar:
                gui.toolBar.dock(self.toolbarPosition, globalObjects.getMiniGameParent())
        return

    def dockUnitFrames(self):
        gui = GameGUI.getSingleton()
        if gui:
            if self.minigameType == MT_Duel:
                if gui.targetUnitFrame:
                    gui.targetUnitFrame.dock(self.rightUnitFramePosition, globalObjects.getMiniGameParent(), True)
                    if self.miniGameUnitFrame:
                        self.miniGameUnitFrame.hide()
                else:
                    logging.error('no target unitframe selected in duel mode')
            if self.minigameType != MT_Duel:
                gui.deselectCurrentCharacter()
                if self.miniGameUnitFrame:
                    self.miniGameUnitFrame.setPos(self.minigameUnitFramePosition[0], 0, self.minigameUnitFramePosition[1])
                    self.miniGameUnitFrame.show()
            if gui.playerCharUnitFrame:
                gui.playerCharUnitFrame.dock(self.leftUnitFramePosition, globalObjects.getMiniGameParent(), True)
        return

    def undockToolBar(self):
        gui = GameGUI.getSingleton()
        if gui and gui.toolBar:
            gui.toolBar.undock()
        return

    def undockUnitFrames(self):
        gui = GameGUI.getSingleton()
        if gui:
            if gui.targetUnitFrame and self.minigameType == MT_Duel:
                gui.targetUnitFrame.undock()
            if gui.playerCharUnitFrame:
                gui.playerCharUnitFrame.undock()
        if self.winLoose:
            self.winLoose.update(WinLoose.STATE_NO_WINNER, False)
        return

    def _generateClearBoardInterval(self):
        return Sequence()

    def generateClearBoardInterval(self):
        if self.boardFilled:
            self.boardFilled = False
            return self._generateClearBoardInterval()
        else:
            return Sequence()
        return

    def finishGame(self):
        self.trigger = None
        waitTime = self.finishGameWaitTime
        self.switchCloseCancelButtonState(True)
        textID = 0
        self.__switchInputToMaingame()
        if self.gameResult == GR_Victory:
            textID = self.winGameMsgId
            outro = self.outro.doSuccess(self.mainWindow, self.mainWindowWhite, self.stashChildren, self.shutDown)
        elif self.gameResult == GR_Draw:
            textID = self.drawGameMsgId
            outro = self.outro.doFail(self.mainWindow, self.mainWindowWhite, self.shutDown)
        elif self.gameResult == GR_Defeat:
            if not self.hasBeenClosed:
                if self.timer and self.timer.currentTime <= 0:
                    textID = self.looseGameTimeOutMsgId
                else:
                    textID = self.looseGameMsgId
            else:
                waitTime = 0
            outro = self.outro.doFail(self.mainWindow, self.mainWindowWhite, self.shutDown)
        elif self.gameResult == GR_Cancel:
            waitTime = 0
            outro = self.outro.doFail(self.mainWindow, self.mainWindowWhite, self.shutDown)
        else:
            waitTime = 0
            outro = self.outro.doFail(self.mainWindow, self.mainWindowWhite, self.shutDown)
            logging.error('The game ended in an unknown state: %s', self.gameResult)
        if self.skipIntro:
            self.undockUnitFrames()
        else:
            self.outroSeq = Sequence(Wait(waitTime), Parallel(outro, Func(self.undockUnitFrames)), name=buildIntervalName(self, 'finishGameOutro'))
            self.outroSeq.start()
        return

    def closeGame(self):
        self.intervalQueue.destroy(True)
        self.__currentUsedEffect = None
        return

    @handle('toolbar-item-click')
    def toolbarItemClick(self, slot, itemIndex):
        if slot:
            toolItem = slot._getItemSilent()
            if toolItem:
                if toolItem.isUsable():
                    effect = toolItem.getEffectForGame(self.getGameName())
                    if effect:
                        justCancelEffect = False
                        if self.__currentUsedEffect:
                            if self.__currentUsedEffect.canBeCanceled():
                                justCancelEffect = self.__currentUsedEffect.activationIndex == itemIndex
                                self.cancelEffect()
                        if not justCancelEffect and not self.isEffectActive():
                            self.applyEffect(effect.effectName, effect.parameters, toolItem, slot, itemIndex)
                    else:
                        logging.error('no effect found in game %s', self.getGameName())
        else:
            logging.error('toolbarItemClick got None Slot.')
        return

    def addEffect(self, effectName, effect):
        if effectName in self.__effects:
            logging.warning("MiniGameBase.addEffect: effect '%s' already exists.", str(effectName))
        self.__effects[effectName] = effect
        effect.effectName = effectName
        return

    def applyEffect(self, effectName, params, toolItem, slot, itemIndex):
        if not self.hasBeenClosed:
            if self.isGameRunning() and self.isEffectActive():
                logging.error('applyEffect called with but there is still an effect active! (%s)', str(effectName))
            else:
                self.__currentUsedEffect = self.__effects.get(effectName)
                if self.__currentUsedEffect:
                    self.__currentUsedEffect.activateEffect(toolItem, slot, params, itemIndex)
                else:
                    logging.error("MiniGameBase.applyEffect: unknown effect '%s' applied. (%s)", str(effectName), str(list(self.__effects.keys())))
        return

    def isGameRunning(self):
        return True

    def isEffectActive(self):
        return self.__currentUsedEffect is not None or self.intervalQueue.hasInterval(self.__currentEffectInterval)

    def getCurrentEffect(self):
        return self.__currentUsedEffect

    def cancelEffect(self):
        ret = False
        if self.isEffectActive():
            if self.__currentUsedEffect:
                ret = self.__currentUsedEffect.cancelEffect()
            if ret:
                self.__currentUsedEffect = None
                self.stopRunningVisualEffect()
        return ret

    def handleEffectAnswer(self, question, answer):
        if answer.getID() == rejectedMsg:
            self.__currentUsedEffect.rejectEffect(question, answer)
        else:
            self.__currentUsedEffect.acknowledge(question, answer)
        self.__currentUsedEffect = None
        return

    def addVisualEffect(self, effectId, visualEffect):
        if effectId in self.__visualEffects:
            logging.warning("MiniGameBase.addVisualEffect: effect '%s' already exists.", str(effectId))
        self.__visualEffects[effectId] = visualEffect
        return

    def getVisualEffect(self, effectId):
        return self.__visualEffects.get(effectId, None)

    def applyVisualEffect(self, effectId, *args, **kw):
        if not self.hasBeenClosed:
            effect = self.__visualEffects.get(effectId, None)
            if effect:
                self.stopRunningVisualEffect()
                self.__currentEffectInterval = effect.apply(*args, **kw)
                if self.__currentEffectInterval:
                    self.__currentEffectInterval = Sequence(self.__currentEffectInterval, Func(self.stopRunningVisualEffect))
                    self.__currentEffectInterval = (
                     self.intervalQueue.add(self.__currentEffectInterval), effectId)
            else:
                logging.error("MiniGameBase.applyVisualEffect: unknwon effect '%s' applied.", str(effectId))
        return

    def _replaceVisualEffect(self, effectId, *args, **kw):
        effect = self.__visualEffects.get(effectId, None)
        if effect:
            replaceSeq = effect.apply(*args, **kw)
            replaceSeq = Sequence(replaceSeq, Func(self.stopRunningVisualEffect))
            self.__currentEffectInterval = (self.intervalQueue.replaceRunningInterval(self.__currentEffectInterval, replaceSeq), self.__currentEffectInterval[1])
        return

    def stopRunningVisualEffect(self):
        if self.__currentEffectInterval:
            self.intervalQueue.remove(self.__currentEffectInterval[0])
            self.__currentEffectInterval = None
        return

    def getRunningVisualEffectId(self):
        ret = None
        if self.__currentEffectInterval:
            ret = self.__currentEffectInterval[1]
        return ret

    def displayGameText(self, animName, text, pos=None, parent=None, color=None):
        if type(pos) == tuple and len(pos) == 2:
            pos = Vec3(pos[0], 0, pos[1])
        if not parent:
            parent = self.gridFrame
        if pos is None:
            scrollGameText = self.scrollingGameTextManager.getScrollingGameText(animName)
            if scrollGameText is not None:
                pos = scrollGameText.getPos()
                pos = Vec3(pos[0], 0, pos[1])
        if pos is None:
            mainWindowPos = None
        else:
            mainWindowPos = v3t2(self.mainWindow.getRelativePoint(parent, pos))
        self.scrollingGameTextManager.display(animName, text, self.mainWindow, 3, mainWindowPos, color=color)
        return

    def updateInGameProgress(self, ingameProgress):
        if self.inGameProgress:
            self.inGameProgress.update(ingameProgress)
        return

    def activateEffectCallback(self, effect):
        return

    def rejectEffectCallback(self, effect):
        return

    @handle('playerMiniGameChanged')
    def updateMinigameUnitFrame(self, player):
        if self.miniGameUnitFrame and self.minigameType == MT_Normal and player == getOwnPlayer():
            trigger = player.getPlayingMinigameTrigger()
            if player and trigger is not None:
                if player == getOwnPlayer():
                    self.trigger = trigger
                self.miniGameUnitFrame.update()
        return

    def loadStoneColorsData(self, data):
        self.stoneColors = dict([(idx, value) for (idx, (key, value)) in enumerate(sorted(data.items()))])
        return


# return  # was bare module-level return

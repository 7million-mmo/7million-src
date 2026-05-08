# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\WinLoose.pyo
# Compiled at: 2009-12-01 03:22:38
from panda3d.core import Vec3
import direct.gui.DirectGuiGlobals as DGG
from direct.gui.DirectGui import DirectFrame
from proto.framework.pcast import cast
from proto.engine.TextureModel import TextureModel
from proto.gui.OrderedGeom import OrderedGeom
from client.libs.gui.gamegui.GameGUI import GameGUI
from client.libs.minigames.core.MiniGameDisplay import MiniGameDisplay

class WinLoose(MiniGameDisplay):
    STATE_NO_WINNER = 0
    STATE_WINNER_PLAYER = 1
    STATE_WINNER_OPPONENT = 2

    def __init__(self, configPath):
        self.playerPos = Vec3(0, 0, 0)
        self.opponentPos = Vec3(0, 0, 0)
        self.playerWinGeom = None
        self.playerLooseGeom = None
        self.winnerFrameGeom = None
        self.__winnerFrameGeom = None
        self.winnerFrame = None
        self.winnerFramePos = None
        self.winnerFrameGeomOrder = None
        self.hasOpponent = False
        MiniGameDisplay.__init__(self, configPath, frameType=MiniGameDisplay.CONTAINER_FRAME)
        self.update(WinLoose.STATE_NO_WINNER)
        return

    def destroy(self):
        if self.playerWinGeom:
            self.playerWinGeom = None
        if self.playerLooseGeom:
            self.playerLooseGeom = None
        if self.winnerFrame:
            self.winnerFrame.destroy()
            self.winnerFrame = None
        MiniGameDisplay.destroy(self)
        return

    def initialize(self):
        MiniGameDisplay.initialize(self)
        if self.winnerFrameGeom:
            self.__winnerFrameGeom = OrderedGeom(self.winnerFrameGeom, self.winnerFrameGeomOrder)
            if self.__winnerFrameGeom and self.__winnerFrameGeom.geom:
                self.winnerFrame = DirectFrame(pos=self.winnerFramePos, relief=None, geom=self.__winnerFrameGeom.geom, numStates=len(self.__winnerFrameGeom.geom), suppressMouse=0, state=DGG.NORMAL)
            if self.frame and self.winnerFrame:
                self.winnerFrame.reparentTo(self.frame)
        return

    def __setWinnerFrameState(self, state):
        if self.__winnerFrameGeom:
            if self.__winnerFrameGeom.geom and self.winnerFrame and len(self.__winnerFrameGeom.geom) > state:
                self.winnerFrame.guiItem.setState(state)
        return

    def update(self, winState, updateFrameState=True):
        gui = GameGUI.getSingleton()
        if gui:
            if winState == WinLoose.STATE_WINNER_PLAYER:
                if self.playerWinGeom and gui.playerCharUnitFrame:
                    self.playerWinGeom.reparentTo(gui.playerCharUnitFrame)
                    self.playerWinGeom.setPos(self.playerPos)
                if self.playerLooseGeom and self.hasOpponent and gui.targetUnitFrame:
                    self.playerLooseGeom.reparentTo(gui.targetUnitFrame)
                    self.playerLooseGeom.setPos(self.opponentPos)
            elif winState == WinLoose.STATE_WINNER_OPPONENT:
                if self.playerWinGeom and self.hasOpponent and gui.targetUnitFrame:
                    self.playerWinGeom.reparentTo(gui.targetUnitFrame)
                    self.playerWinGeom.setPos(self.opponentPos)
                if self.playerLooseGeom and gui.playerCharUnitFrame:
                    self.playerLooseGeom.reparentTo(gui.playerCharUnitFrame)
                    self.playerLooseGeom.setPos(self.playerPos)
            else:
                if self.playerWinGeom:
                    self.playerWinGeom.detachNode()
                if self.playerLooseGeom:
                    self.playerLooseGeom.detachNode()
        if updateFrameState:
            self.__setWinnerFrameState(winState)
        return

    def setHasOpponent(self, hasOpponent):
        self.hasOpponent = hasOpponent
        return

    def setPlayerPos(self, data):
        self.playerPos = data
        return

    def setOpponentPos(self, data):
        self.opponentPos = data
        return

    def setPlayerWinGeom(self, data):
        if data:
            self.playerWinGeom = TextureModel(data)
        return

    def setPlayerLooseGeom(self, data):
        if data:
            self.playerLooseGeom = TextureModel(data)
        return

    def setWinnerFrameGeom(self, data):
        self.winnerFrameGeom = data
        return

    def setWinnerFrameGeomOrder(self, data):
        if data:
            data = cast(data)
            self.winnerFrameGeomOrder = data
        return

    def setWinnerFramePos(self, data):
        if data:
            self.winnerFramePos = data
        return


# return  # was bare module-level return

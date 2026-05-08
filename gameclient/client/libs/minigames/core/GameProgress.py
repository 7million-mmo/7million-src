# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\GameProgress.pyo
# Compiled at: 2009-12-01 03:22:38
from panda3d.core import Vec2
from proto.engine.TextureModel import TextureModel
from proto.gui.OrderedGeom import OrderedGeom
from proto.gui.Graphics2D import *
from direct.interval.IntervalGlobal import Func, Sequence, Wait
from client.libs.minigames.core.MiniGameDisplay import MiniGameDisplay

class GameProgress(MiniGameDisplay):

    def __init__(self, configPath):
        self.progressPlaceHolder = None
        self.progressDone = None
        self.progressBlinkDone = None
        self.progressBackground = None
        self.progressBeginPos = Vec2(0, 0)
        self.progressOffset = Vec2(0, 0)
        self.stageBlinkTimes = 0
        self.stageBlinkSpeed = 0
        self.blinkIntervals = []
        self.instances = []
        self.maxProgress = 0
        MiniGameDisplay.__init__(self, configPath, frameType=MiniGameDisplay.CONTAINER_FRAME)
        self.setMaxProgress(0)
        return

    def destroy(self):
        self.progressPlaceHolder = None
        self.progressDone = None
        self.progressBlinkDone = None
        self.progressBackground = None
        self.removeInstances()
        for interval in self.blinkIntervals:
            interval.finish()

        MiniGameDisplay.destroy(self)
        return

    def initialize(self):
        MiniGameDisplay.initialize(self)
        if self.frame:
            if self.progressBackground:
                self.progressBackground.reparentTo(self.frame)
        return

    def removeInstances(self):
        for instance in self.instances:
            instance.removeNode()

        self.instances = []
        return

    def setMaxProgress(self, maxProgress):
        self.maxProgress = maxProgress
        self.update(0)
        return

    def update(self, newProgress, doneGeom=None, enableBlinkProgress=False):
        self.removeInstances()
        if doneGeom is None:
            doneGeom = self.progressDone
        curPos = Vec2(self.progressBeginPos)
        for i in range(0, self.maxProgress):
            if i >= self.maxProgress - newProgress:
                geom = doneGeom
            else:
                geom = self.progressPlaceHolder
            if geom:
                blink = False
                if geom == doneGeom:
                    blink = True
                newGeom = geom.copyTo(self.frame, 3)
                self.instances.append(newGeom)
                self.instances[-1].setPos(curPos[0], 0, curPos[1])
                curPos += self.progressOffset
                if blink and enableBlinkProgress:
                    self.blinkProgress(self.stageBlinkTimes * 2, self.stageBlinkSpeed, newGeom)

        return

    def blinkProgress(self, times, wait, geom):
        if times > 0:
            if not geom.isEmpty():
                if geom.isHidden():
                    geom.show()
                else:
                    geom.hide()
            blinkInterval = Sequence(Wait(wait), Func(self.blinkProgress, times - 1, wait, geom))
            self.blinkIntervals.append(blinkInterval)
            blinkInterval.start()
        return

    def infoScreenBlinkCallback(self, blinkOn):
        if blinkOn:
            self.update(self.maxProgress, self.progressBlinkDone)
        else:
            self.update(0)
        return

    def infoScreenBlinkStart(self):
        if self.blinkGeom:
            self.blinkGeom.reparentTo(self.frame)
        return

    def infoScreenBlinkReset(self):
        if self.blinkGeom:
            self.blinkGeom.detachNode()
        return

    def setProgressPlaceHolder(self, data):
        if data:
            self.progressPlaceHolder = TextureModel(data)
        return

    def setProgressDone(self, data):
        if data:
            self.progressDone = TextureModel(data)
        return

    def setProgressBlinkDone(self, data):
        if data:
            self.progressBlinkDone = TextureModel(data)
        return

    def setProgressBackground(self, data):
        if data:
            self.progressBackground = TextureModel(data)
        return

    def setProgressBeginPos(self, data):
        self.progressBeginPos = data
        return

    def setProgressOffset(self, data):
        self.progressOffset = data
        return

    def setStageBlinkTimes(self, data):
        self.stageBlinkTimes = data
        return

    def setStageBlinkSpeed(self, data):
        self.stageBlinkSpeed = data
        return


# return  # was bare module-level return

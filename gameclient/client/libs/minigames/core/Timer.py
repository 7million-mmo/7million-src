# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\Timer.pyo
# Compiled at: 2009-12-01 03:22:38
from panda3d.core import Vec3
from proto.gui.Graphics2D import v2t3
from proto.engine.SoundSource import SoundSource
from proto.framework.pcast import cast
from client.libs.minigames.core.MiniGameDisplay import MiniGameDisplay
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName, finishAllPendingIntervals
from client.libs.minigames.core.BlinkerMixin import BlinkerMixin

class Timer(MiniGameDisplay, SoundSource, BlinkerMixin):

    def __init__(self, configPath):
        MiniGameDisplay.__init__(self, configPath)
        BlinkerMixin.__init__(self)
        self.currentTime = 0
        self.oldSec = -1
        self.interval = None
        self.enableWarnBlinking(True)
        self.update(0)
        return

    def destroy(self):
        finishAllPendingIntervals(self)
        MiniGameDisplay.destroy(self)
        BlinkerMixin.destroy(self)
        return

    def _initializeGeom(self):
        return

    def enableWarnBlinking(self, enable):
        self.__enableWarnBlinking = enable
        return

    def reparentTo(self, parent, priority):
        if self.geom:
            self.geom.reparentTo(parent, priority)
            self.geom.setPos(self.frame.getPos())
        BlinkerMixin.reparentTo(self, parent, priority)
        BlinkerMixin.setOverlayPos(self, self.frame.getPos())
        MiniGameDisplay.reparentTo(self, parent, priority)
        return

    @staticmethod
    def getMinutesAndSecondsFromTimeInSeconds(timeInSeconds):
        minutes = timeInSeconds // 60
        seconds = timeInSeconds % 60
        return (minutes, seconds)

    @staticmethod
    def getFormatedTimeString(timeInSeconds):
        (minutes, seconds) = Timer.getMinutesAndSecondsFromTimeInSeconds(timeInSeconds)
        return '%02d:%02d' % (minutes, seconds)

    def update(self, timeInSeconds):
        timeInSeconds = max(timeInSeconds, 0)
        (minutes, seconds) = Timer.getMinutesAndSecondsFromTimeInSeconds(timeInSeconds)
        self.frame['text'] = Timer.getFormatedTimeString(timeInSeconds)
        if timeInSeconds > 0 and timeInSeconds < self.currentTime:
            self.playSound(str(timeInSeconds))
        if self.__enableWarnBlinking:
            secs = [s for s in self.animationIntervalMaker.keys() if type(s) == type(1)]
            secs.sort()
            willBlink = False
            for sec in secs:
                if type(sec) == type(1):
                    if not minutes and seconds < int(sec):
                        self.blinkForever(sec)
                        willBlink = True
                        break

            if not willBlink:
                self.stopBlinking()
        self.currentTime = timeInSeconds
        return

    def _intervalFinish(self):
        self.interval.finish()
        self.interval = None
        return


# return  # was bare module-level return

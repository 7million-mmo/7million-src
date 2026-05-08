# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\BlinkerMixin.pyo
# Compiled at: 2009-12-01 03:22:38
from direct.interval.IntervalGlobal import Func, Wait, Sequence
from proto.framework.pcast import cast
from proto.framework.Configurable import Configurable
from proto.gui.Graphics2D import v2t3
from proto.engine.TextureModel import TextureModel
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName

class BlinkerMixin(Configurable):

    def __init__(self):
        self.blinkerInterval = None
        self.oldgeom = None
        self.animationIntervalMaker = {}
        self.waitBefore = 0
        self.resetBlinkerIntervalName()
        Configurable.__init__(self, 'data/config/minigames/BlinkerMixin.ini')
        self.initialize()
        self.overlay = TextureModel(self.overlay)
        self.overlay.hide()
        self.wasIntervalLooping = False
        return

    def destroy(self):
        self.__finishBlinkerInterval()
        self.oldgeom = None
        self.animationIntervalMaker = {}
        self.overlay = None
        return

    def __finishBlinkerInterval(self):
        if self.blinkerInterval is not None:
            self.blinkerInterval.finish()
            self.blinkerInterval = None
        return

    def setOverlay(self, overlay):
        self.overlay = overlay
        return

    def setOverlayPos(self, pos):
        self.overlay.setPos(pos)
        return

    def reparentTo(self, parent, priority):
        self.overlay.reparentTo(parent, priority)
        return

    def loadAnimationIntervalData(self, data):
        self.animationIntervalMaker = {}
        for (key, value) in sorted(data.items()):
            dataDict = cast(value)
            if dataDict:
                self.animationIntervalMaker[cast(key)] = SimpleInterval(buildIntervalName(self, 'effect' + key), dataDict)

        return

    def _onBlinkerIntervalFinish(self):
        self.resetBlinkerIntervalName()
        if self.blinkerInterval:
            self.blinkerInterval.finish()
            self.overlay.hide()
        if hasattr(self, 'enableWarnBlinking'):
            self.enableWarnBlinking(True)
        return

    def resetBlinkerIntervalName(self):
        self.blinkerIntervalName = ''
        return

    def blinkNow(self, intervalName):
        if self.overlay:
            interval = []
            if hasattr(self, 'enableWarnBlinking'):
                interval.append(Func(self.enableWarnBlinking, False))
            interval.append(Func(self.overlay.hide))
            interval.append(Wait(self.waitBefore))
            interval.append(Func(self.overlay.show))
            if self.animationIntervalMaker:
                if self.blinkerInterval:
                    self.__finishBlinkerInterval()
                interval.append(self.animationIntervalMaker[intervalName].interval(self.overlay))
                interval.append(Func(self._onBlinkerIntervalFinish))
                self.blinkerInterval = Sequence(*interval)
                self.blinkerInterval.start()
        return

    def blinkForever(self, intervalName):
        if self.blinkerIntervalName != intervalName:
            if self.overlay:
                interval = []
                if self.overlay.isHidden():
                    interval.append(Func(self.overlay.show))
                if self.animationIntervalMaker:
                    if self.blinkerInterval:
                        self.__finishBlinkerInterval()
                    interval.append(self.animationIntervalMaker[intervalName].interval(self.overlay))
                    self.blinkerInterval = Sequence(*interval)
                    self.blinkerInterval.loop()
                    self.blinkerIntervalName = intervalName
        return

    def stopBlinking(self):
        self._onBlinkerIntervalFinish()
        return

    def setWaitBefore(self, waitBefore):
        self.waitBefore = waitBefore
        return

    def getWaitBefore(self):
        return self.waitBefore


# return  # was bare module-level return

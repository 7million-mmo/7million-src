# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\VisualEffectRadar.pyo
# Compiled at: 2009-12-01 03:22:36
from direct.interval.FunctionInterval import Func, Wait
from direct.interval.MetaInterval import Sequence, Parallel
from proto.framework.pcast import cast
from proto.engine.TextureModel import TextureModel
from client.libs.minigames.effects.VisualEffectBase import VisualEffectBase
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName

class VisualEffectRadar(VisualEffectBase):

    def __init__(self, configPath):
        self.radarAnimationIntervalMakers = None
        self.radarAnimationNames = None
        self.radarGeom = None
        self.radarInterval = None
        self.goodColor = None
        self.badColor = None
        self.changeColorAt = None
        self.showState = False
        self.visualizeState = None
        self.callback = None
        self.callbackArgs = None
        VisualEffectBase.__init__(self, configPath)
        return

    def setRadarGeom(self, radarGeomIni):
        self.radarGeom = TextureModel(radarGeomIni)
        return

    def setGoodColor(self, color):
        self.goodColor = color
        return

    def setBadColor(self, color):
        self.badColor = color
        return

    def setChangeColorAt(self, data):
        self.changeColorAt = data
        return

    def setVisualizeState(self, state):
        self.visualizeState = state
        if self.showState:
            if self.visualizeState:
                self.radarGeom.setColor(self.goodColor)
            else:
                self.radarGeom.setColor(self.badColor)
        return

    def loadEffectAnimationIntervalData(self, data):
        self.radarAnimationIntervalMakers = []
        self.radarAnimationNames = sorted(data.keys())
        for (key, value) in sorted(data.items()):
            dataDict = cast(value)
            if dataDict:
                self.radarAnimationIntervalMakers.append(SimpleInterval(buildIntervalName(self, 'radar' + key), dataDict))

        return

    def __getRadarIntervals(self, numExcludesFromEnd):
        ret = None
        if self.radarGeom and self.radarAnimationIntervalMakers and self.radarAnimationNames:
            intervals = []
            for idx in range(len(self.radarAnimationIntervalMakers) - numExcludesFromEnd):
                intervalMaker = self.radarAnimationIntervalMakers[idx]
                intervals.append(Func(self.__setCurrentAnimCycle, self.radarAnimationNames[idx]))
                intervals.append(intervalMaker.interval(self.radarGeom))

            ret = Sequence(*intervals)
        return ret

    def __setCurrentAnimCycle(self, animName):
        self.doCallback()
        if not self.showState and animName == self.changeColorAt:
            self.showState = True
            if self.visualizeState is not None:
                self.setVisualizeState(self.visualizeState)
        return

    def doCallback(self):
        if self.callback is not None:
            if self.callbackArgs is None:
                self.callback()
            else:
                self.callback(*self.callbackArgs)
        return

    def startRadar(self, parent):
        self.resetRadar()
        if self.radarGeom:
            self.showState = False
            self.radarGeom.setColor(1, 1, 1, 1)
            self.radarGeom.reparentTo(parent, 2)
            self.radarInterval = self.__getRadarIntervals(0)
            if self.radarInterval:
                self.radarInterval.loop()
        return

    def isRadarRunning(self):
        return self.radarInterval is not None

    def resetRadar(self):
        if self.radarInterval:
            self.radarInterval.finish()
            self.radarInterval = None
        if self.radarGeom:
            self.radarGeom.detachNode()
        self.callback = None
        self.callbackArgs = None
        self.currentAnimCycle = None
        return

    def apply(self, game, func, duration, withSound=True):
        self.visualizeState = None
        intervalList = []
        if duration > 0:
            intervalList.append(Func(self.startRadar, game.gridFrame))
            intervalList.append(Wait(duration))
        elif self.radarGeom:
            self.showState = False
            self.radarGeom.setColor(1, 1, 1, 1)
            self.radarGeom.reparentTo(game.gridFrame, 2)
            if withSound:
                intervalList.append(Func(self.playSound, 'apply'))
            radarInterval = self.__getRadarIntervals(1)
            if radarInterval:
                intervalList.append(radarInterval)
        intervalList.append(Func(self.finished, func, game))
        return Sequence(*intervalList)

    def finished(self, func, game):
        self.resetRadar()
        if func:
            func.start()
        if game:
            game.doEndCheckVisualization()
        return

    def setCallback(self, callback, args):
        self.callback = callback
        self.callbackArgs = args
        return


# return  # was bare module-level return

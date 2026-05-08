# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\VisualEffectTesla.pyo
# Compiled at: 2009-12-01 03:22:36
import random
from direct.interval.FunctionInterval import Func, Wait
from direct.interval.MetaInterval import Sequence, Parallel
from panda3d.core import NodePath
from proto.engine.TextureModel import TextureModel
from client.libs.minigames.core.MiniGameCell import MiniGameCell
from client.libs.minigames.effects.VisualEffectBase import VisualEffectBase

class VisualEffectTesla(VisualEffectBase):

    def __init__(self, configPath):
        self.teslaGeom = None
        self.glowGeom = None
        self.numRays = 5
        self.minDuration = 0.3
        self.maxDuration = 0.5
        self.showTime = 4
        self.angleVariance = 0
        self.__showNodePaths = None
        VisualEffectBase.__init__(self, configPath)
        return

    def apply(self, endCell, withSound=True):
        if self.glowGeom:
            self.glowGeom.reparentTo(endCell)
            self.glowGeom.setBin('gui-popup', 0)
        self.__showNodePaths = []
        intervals = []
        for i in range(self.numRays):
            np = NodePath('TeslaEffect')
            if self.teslaGeom:
                (nodePath, duration) = MiniGameCell.prepareAnimState(self.teslaGeom, np, loop=True, withRandomStart=True)
            np.reparentTo(endCell)
            np.setBin('gui-popup', 0)
            self.__showNodePaths.append(np)
            currentShowTime = 0
            seqIntervals = []
            while currentShowTime < self.showTime:
                currentDuration = random.uniform(self.minDuration, self.maxDuration)
                currentAngle = random.uniform(360 * i / self.numRays - self.angleVariance, 360 * (i + 1) / self.numRays + self.angleVariance)
                seqIntervals.append(Func(np.setR, currentAngle))
                seqIntervals.append(Wait(currentDuration))
                currentShowTime += currentDuration

            intervals.append(Sequence(*seqIntervals))

        intervals.append(Sequence(Wait(self.showTime), Func(self.finished)))
        return Parallel(*intervals)

    def finished(self):
        if self.__showNodePaths:
            for np in self.__showNodePaths:
                np.removeNode()

            self.__showNodePaths = None
        if self.glowGeom:
            self.glowGeom.detachNode()
        return

    def setTeslaGeom(self, data):
        teslaGeom = TextureModel(data)
        if teslaGeom:
            sequenceNodes = teslaGeom.findAllMatches('**/+SequenceNode')
            if sequenceNodes:
                self.teslaGeom = sequenceNodes[0]
        return

    def setGlowGeom(self, data):
        self.glowGeom = TextureModel(data)
        return

    def setNumRays(self, data):
        self.numRays = data
        return

    def setMinDuration(self, data):
        self.minDuration = data
        return

    def setMaxDuration(self, data):
        self.maxDuration = data
        return

    def setShowTime(self, data):
        self.showTime = data
        return

    def setAngleVariance(self, data):
        self.angleVariance = data
        return


# return  # was bare module-level return

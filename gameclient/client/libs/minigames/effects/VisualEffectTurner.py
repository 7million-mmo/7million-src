# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\VisualEffectTurner.pyo
# Compiled at: 2009-12-01 03:22:36
from panda3d.core import Vec3
from direct.interval.FunctionInterval import Func
from direct.interval.FunctionInterval import Wait
from direct.interval.MetaInterval import Sequence
from direct.interval.MetaInterval import Parallel
from direct.interval.LerpInterval import LerpPosInterval
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName
from client.libs.minigames.effects.VisualEffectBase import VisualEffectBase

class VisualEffectTurner(VisualEffectBase):

    def __init__(self, configPath):
        self.setSwapDuration(0.4)
        self.setSwapType('zSwap')
        VisualEffectBase.__init__(self, configPath)
        return

    def setSwapDuration(self, swapDuration):
        self.swapDuration = swapDuration
        return

    def setSwapType(self, swapType):
        self.swapType = swapType
        return

    def getAnimationSequence(self, func, electricityGame, cell1, cell2):
        cell1.reparentTo(cell1.getParent(), 3)
        cell1.setClipPlaneOff(1)
        anim = None
        if self.swapType == 'direct':
            anim = self.__getDirectAnim(cell1, cell2)
        elif self.swapType == 'zSwap':
            anim = self.__getZSwapAnim(cell1, cell2)
        else:
            anim = self.__getNoneAnim(cell1, cell2)
        pos = cell2.getPos()
        index = cell2.cellIndex
        return Sequence(anim, Func(self.finished, func, electricityGame, cell1, pos))

    def __getDirectAnim(self, cell1, cell2):
        pos1 = cell1.getPos()
        pos2 = cell2.getPos()
        return LerpPosInterval(cell1, self.swapDuration, pos2)

    def __getZSwapAnim(self, cell1, cell2):
        pos1 = cell1.getPos()
        pos2 = cell2.getPos()
        xDiff = pos2[0] - pos1[0]
        yDiff = pos2[2] - pos1[2]
        anim = None
        if yDiff == 0 or xDiff == 0:
            return self.__getDirectAnim(cell1, cell2)
        else:
            animLen = abs(xDiff) + abs(yDiff)
            xDiffHalf = xDiff / 2
            durationPart1 = self.swapDuration * abs(xDiffHalf) / animLen
            durationPart2 = self.swapDuration - durationPart1 - durationPart1
            return Sequence(Parallel(LerpPosInterval(cell1, durationPart1, Vec3(pos1[0] + xDiffHalf, pos1[1], pos1[2]))), Parallel(LerpPosInterval(cell1, durationPart2, Vec3(pos1[0] + xDiffHalf, pos1[1], pos2[2]))), Parallel(LerpPosInterval(cell1, durationPart1, pos2)))
        return

    def __getNoneAnim(self, cell1, cell2):
        return Wait(self.swapDuration)

    def apply(self, electricityGame, func, oldCell, newCell, isClockWise, withSound=True):
        anims = []
        newCell.setAlphaScale(0)
        if withSound:
            anims.append(Func(self.playSound, 'apply'))
        anims.append(self.zoomInInterval.interval(oldCell))
        anims.append(Func(oldCell.setBin, 'gui-popup', 0))
        anims.append(Func(newCell.setBin, 'gui-popup', 0))
        if isClockWise:
            anims.append(Parallel(self.rotateIntervalR1.interval(oldCell), self.rotateIntervalR2.interval(newCell)))
        else:
            anims.append(Parallel(self.rotateIntervalL1.interval(oldCell), self.rotateIntervalL2.interval(newCell)))
        anims.append(Func(oldCell.destroy))
        anims.append(self.zoomOutInterval.interval(newCell))
        anims.append(Func(newCell.clearBin))
        anims.append(Func(func))
        return Sequence(*anims)

    def finished(self, func, bejeweledGame, cell, pos):
        if func:
            func.start()
        return

    def loadZoomInIntervalData(self, data):
        self.zoomInInterval = SimpleInterval(buildIntervalName(self, 'zoomin'), data)
        return

    def loadZoomOutIntervalData(self, data):
        self.zoomOutInterval = SimpleInterval(buildIntervalName(self, 'zoomout'), data)
        return

    def loadRotateIntervalR1Data(self, data):
        self.rotateIntervalR1 = SimpleInterval(buildIntervalName(self, 'rotateintervalr1'), data)
        return

    def loadRotateIntervalR2Data(self, data):
        self.rotateIntervalR2 = SimpleInterval(buildIntervalName(self, 'rotateintervalr2'), data)
        return

    def loadRotateIntervalL1Data(self, data):
        self.rotateIntervalL1 = SimpleInterval(buildIntervalName(self, 'rotateintervall1'), data)
        return

    def loadRotateIntervalL2Data(self, data):
        self.rotateIntervalL2 = SimpleInterval(buildIntervalName(self, 'rotateintervall2'), data)
        return


# return  # was bare module-level return

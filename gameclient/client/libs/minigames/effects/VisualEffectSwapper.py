# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\VisualEffectSwapper.pyo
# Compiled at: 2009-12-01 03:22:36
from panda3d.core import Vec3
from direct.interval.FunctionInterval import Func
from direct.interval.FunctionInterval import Wait
from direct.interval.MetaInterval import Sequence
from direct.interval.MetaInterval import Parallel
from direct.interval.LerpInterval import LerpPosInterval
from client.libs.minigames.effects.VisualEffectBase import VisualEffectBase

class VisualEffectSwapper(VisualEffectBase):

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

    def getAnimationSequence(self, func, bejeweledGame, cell1, cell2):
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
        return Sequence(anim, Func(self.finished, func, bejeweledGame, cell1, pos))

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

    def apply(self, bejeweledGame, func, cell1, cell2, withSound=True):
        anims = []
        if withSound:
            anims.append(Func(self.playSound, 'apply'))
        anims.append(self.getAnimationSequence(None, bejeweledGame, cell1, cell2))
        anims.append(self.getAnimationSequence(func, bejeweledGame, cell2, cell1))
        return Parallel(*anims)

    def finished(self, func, bejeweledGame, cell, pos):
        if not cell.isEmpty() and not cell.getParent().isEmpty():
            cell.reparentTo(cell.getParent(), 0)
            cell.setPos(pos)
        if func:
            func.start()
        return


# return  # was bare module-level return

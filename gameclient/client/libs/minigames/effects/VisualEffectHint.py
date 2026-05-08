# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\VisualEffectHint.pyo
# Compiled at: 2009-12-01 03:22:36
from direct.interval.FunctionInterval import Func
from direct.interval.MetaInterval import Sequence
from direct.interval.MetaInterval import Parallel
from client.libs.minigames.effects.VisualEffectBase import VisualEffectBase
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName

class VisualEffectHint(VisualEffectBase):

    def __init__(self, configPath):
        self.hintAnimationIntervalMaker = None
        VisualEffectBase.__init__(self, configPath)
        return

    def loadEffectAnimationIntervalData(self, data):
        self.hintAnimationIntervalMaker = SimpleInterval(buildIntervalName(self, 'effectAnim'), data)
        return

    def apply(self, bejeweledGame, func, indexList, withSound=True):
        anims = []
        cellList = []
        if len(indexList) > 0:
            for index in indexList:
                cell = bejeweledGame.grid[index]
                cell.reparentTo(cell.getParent(), 3)
                cell.setClipPlaneOff(1)
                anims.append(self.hintAnimationIntervalMaker.interval(cell))
                cellList.append(cell)

            if withSound:
                return Sequence(Func(self.playSound, 'apply'), Parallel(*anims), Func(self.finished, cellList, func))
            else:
                return Sequence(Parallel(*anims), Func(self.finished, cellList, func))
        elif func:
            func.start()
        return
        return

    def finished(self, cellList, func):
        for cell in cellList:
            cell.reparentTo(cell.getParent(), 0)

        if func:
            func.start()
        return


# return  # was bare module-level return

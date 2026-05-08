# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\VisualEffectShortCircuit.pyo
# Compiled at: 2009-12-01 03:22:36
from direct.interval.FunctionInterval import Func
from direct.interval.FunctionInterval import Wait
from direct.interval.MetaInterval import Sequence
from direct.interval.MetaInterval import Parallel
from client.libs.minigames.effects.VisualEffectBase import VisualEffectBase
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName

class VisualEffectShortCircuit(VisualEffectBase):

    def __init__(self, configPath):
        self.timeOffset = 0.2
        VisualEffectBase.__init__(self, configPath)
        return

    def setTimeOffset(self, timeOffset):
        self.timeOffset = timeOffset
        return

    def apply(self, bejeweledGame, func, changeList, withSound=True):
        cellList = []
        sequenceList = []
        for (cellIndex, newType) in zip(changeList[0::2], changeList[1::2]):
            (x, y) = bejeweledGame.grid.indexToXY(cellIndex)
            cell = bejeweledGame.grid[cellIndex]
            if cell:
                cellList.append(cell)
                waitTime = (x + y) * self.timeOffset
                self.changeCell(bejeweledGame, cell, newType)
                (squNode, duration) = cell.switchToAnimState(3, False, False)
                sequenceList.append(Sequence(Wait(waitTime + duration), Func(squNode.removeNode)))

        if withSound:
            return Sequence(Func(self.playSound, 'apply'), Parallel(*sequenceList), Func(self.finished, func, cellList))
        else:
            return Sequence(Parallel(*sequenceList), Func(self.finished, func, cellList))
        return

    def changeCell(self, bejeweledGame, cell, newType):
        cell.changeType(newType, bejeweledGame.grid.cellFactory.cells[newType])
        return

    def finished(self, func, cellList):
        if func:
            func.start()
        return


# return  # was bare module-level return

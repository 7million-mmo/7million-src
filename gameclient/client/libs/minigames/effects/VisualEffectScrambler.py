# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\VisualEffectScrambler.pyo
# Compiled at: 2009-12-01 03:22:36
import random
from direct.interval.FunctionInterval import Func
from direct.interval.FunctionInterval import Wait
from direct.interval.MetaInterval import Sequence
from direct.interval.MetaInterval import Parallel
from client.libs.minigames.effects.VisualEffectBase import VisualEffectBase
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName
from client.libs.minigames.core.MiniGameCell import MiniGameCell

class VisualEffectScrambler(VisualEffectBase):

    def __init__(self, configPath):
        self.timeOffset = 0
        self.timeRange = 0
        VisualEffectBase.__init__(self, configPath)
        return

    def setTimeOffset(self, timeOffset):
        self.timeOffset = timeOffset
        return

    def setTimeRange(self, timeRange):
        self.timeRange = timeRange
        return

    def apply(self, game, func, changeList, withSound=True):
        cellList = []
        sequenceList = []
        for (cellIndex, newType) in zip(changeList[0::2], changeList[1::2]):
            (x, y) = game.grid.indexToXY(cellIndex)
            cell = game.grid[cellIndex]
            if cell:
                waitTime = random.random() * self.timeRange + self.timeOffset
                squNode = None
                if cell.isEmpty():
                    geom = game.grid.cellFactory.getCellByName('scramblerAnim')
                    if geom:
                        (squNode, duration) = MiniGameCell.prepareAnimState(geom[0], cell, True, True)
                else:
                    (squNode, duration) = cell.switchToAnimState(19, True, False, True)
                if squNode is not None:
                    sequenceList.append(Sequence(Wait(waitTime + duration), Func(squNode.removeNode)))
                    cellList.append(cell)

        if withSound:
            return Sequence(Func(self.playSound, 'apply'), Parallel(*sequenceList), Func(self.finished, func, cellList))
        else:
            return Sequence(Parallel(*sequenceList), Func(self.finished, func, cellList))
        return

    def finished(self, func, cellList):
        if func:
            func.start()
        return


# return  # was bare module-level return

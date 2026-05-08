# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\EffectSwapper.pyo
# Compiled at: 2009-12-01 03:22:36
import logging
from direct.interval.FunctionInterval import Func
from client.libs.minigames.effects.EffectSelectionBase import EffectSelectionBase
from client.libs.network.Protocol import codeCrackerSwapperEffectAckMsg

class EffectSwapper(EffectSelectionBase):

    def __init__(self, game, ackMsgID):
        EffectSelectionBase.__init__(self, game, ackMsgID)
        return

    def activateEffect(self, toolItem, slot, effectParam, index):
        self.swapperResult = None
        EffectSelectionBase.activateEffect(self, toolItem, slot, effectParam, index)
        return

    def acknowledge(self, question, answer):
        ret = EffectSelectionBase.acknowledge(self, question, answer)
        if ret and not self.game.hasBeenClosed and self.cellIndices:
            cell1 = self.game.grid[self.cellIndices[0]]
            cell2 = self.game.grid[self.cellIndices[1]]
            self.game.grid.swapCells(self.cellIndices[0], self.cellIndices[1])
            self.game.applyVisualEffect('Swapper', self.game, None, cell1, cell2)
        return ret

    def onSelection(self, cellIndices):
        EffectSelectionBase.onSelection(self, cellIndices)
        self.visualsDone = False
        self.swapperResult = None
        return


# return  # was bare module-level return

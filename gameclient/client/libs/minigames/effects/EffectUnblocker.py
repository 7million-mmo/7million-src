# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\EffectUnblocker.pyo
# Compiled at: 2009-12-01 03:22:36
import logging
from client.libs.minigames.effects.EffectAreaSelectionBase import EffectAreaSelectionBase

class EffectUnblocker(EffectAreaSelectionBase):

    def __init__(self, game, ackMsgID):
        EffectAreaSelectionBase.__init__(self, game, ackMsgID)
        return

    def selectionCallback(self, cellIndex, parentIndex):
        ret = False
        highlightCell = self.game.grid[cellIndex]
        if highlightCell:
            ret = highlightCell.isSpecialCell()
        return ret


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\EffectTurner.pyo
# Compiled at: 2009-12-01 03:22:36
from client.libs.minigames.core.SelectionLogicMixin import SelectionLogicMixin
import logging
from client.libs.minigames.effects.EffectSingleClickSelectionBase import EffectSingleClickSelectionBase

class EffectTurner(EffectSingleClickSelectionBase):

    def __init__(self, game, ackMsgID):
        EffectSingleClickSelectionBase.__init__(self, game, ackMsgID)
        return

    def acknowledge(self, question, answer):
        ret = EffectSingleClickSelectionBase.acknowledge(self, question, answer)
        if ret:
            idx = answer.getData()[1]
            cellCode = answer.getData()[2]
            oldCell = self.game.grid.removeCell(idx, False)
            self.game.addCellFromCellCode(idx, cellCode)
            newCell = self.game.grid[idx]
            self.game.applyVisualEffect('Turner', self.game, self.game.finishRunningEffect, oldCell, newCell, self.isClockWise)
        return ret

    def activateEffect(self, toolItem, slot, effectParam, index):
        self.isClockWise = effectParam.get('isClockwise', None) == 1
        self.allowFuses = effectParam.get('allowFuses', None) == 1
        EffectSingleClickSelectionBase.activateEffect(self, toolItem, slot, effectParam, index)
        return

    def startSelecting(self):
        EffectSingleClickSelectionBase.startSelecting(self, self.selectionCallback)
        return

    def onSelection(self, areaTypeId, areaIndex):
        EffectSingleClickSelectionBase.onSelection(self, areaIndex)
        return

    def selectionCallback(self, cellIndex, parentIndex):
        if self.isClockWise:
            self.game.selectionModel.setScale(1, 1, 1)
        else:
            self.game.selectionModel.setScale(-1, 1, 1)
        return self.isCellValid(cellIndex)

    def isCellValid(self, cellIndex):
        cell = self.game.grid[cellIndex]
        if not self.allowFuses and cell.isFuse() or cell.isEmpty() or cell.isStart() or cell.isEnd() or cell.isFlown() or not cell.isMovable() and not cell.isFuse() and self.allowFuses:
            return False
        return True


# return  # was bare module-level return

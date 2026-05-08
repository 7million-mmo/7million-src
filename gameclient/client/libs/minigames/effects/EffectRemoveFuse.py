# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\EffectRemoveFuse.pyo
# Compiled at: 2009-12-01 03:22:36
from client.libs.minigames.core.SelectionLogicMixin import SelectionLogicMixin
import logging
from client.libs.minigames.effects.EffectSingleClickSelectionBase import EffectSingleClickSelectionBase

class EffectRemoveFuse(EffectSingleClickSelectionBase):

    def __init__(self, game, ackMsgID):
        self.selectedIndex = None
        EffectSingleClickSelectionBase.__init__(self, game, ackMsgID)
        return

    def acknowledge(self, question, answer):
        ret = EffectSingleClickSelectionBase.acknowledge(self, question, answer)
        if ret:
            oldCell = self.game.grid.removeCell(self.selectedIndex, False)
            self.game.addCellFromCellCode(self.selectedIndex, 0)
            newCell = self.game.grid[self.selectedIndex]
            self.game.applyVisualEffect('RemoveFuse', self.game.finishRunningEffect, oldCell, newCell)
            if oldCell:
                oldCell.destroy()
        return ret

    def startSelecting(self):
        self.selectedIndex = None
        EffectSingleClickSelectionBase.startSelecting(self, self.selectionCallback, self.markingColorScaleCallback)
        return

    def onSelection(self, areaTypeId, areaIndex):
        self.selectedIndex = areaIndex
        EffectSingleClickSelectionBase.onSelection(self, areaIndex)
        return

    def selectionCallback(self, cellIndex, parentIndex):
        for cell in self.game.grid:
            if cell and cell.isFuse():
                cell.highlight(True)

        cell = self.game.grid[cellIndex]
        if cell and cell.isFuse():
            return True
        return False

    def markingColorScaleCallback(self, cellIndex):
        cell = self.game.grid[cellIndex]
        if cell and cell.isFuse():
            return False
        return True


# return  # was bare module-level return

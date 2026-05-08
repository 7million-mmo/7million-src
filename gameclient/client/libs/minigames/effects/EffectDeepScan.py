# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\EffectDeepScan.pyo
# Compiled at: 2009-12-01 03:22:36
import logging
from client.libs.minigames.effects.EffectAreaSelectionBase import EffectAreaSelectionBase

class EffectDeepScan(EffectAreaSelectionBase):

    def __init__(self, game, ackMsgID):
        EffectAreaSelectionBase.__init__(self, game, ackMsgID)
        self.activationIndex = None
        return

    def activateEffect(self, toolItem, slot, effectParam, index):
        EffectAreaSelectionBase.activateEffect(self, toolItem, slot, effectParam, index, 113)
        return

    def acknowledge(self, question, answer):
        ret = EffectAreaSelectionBase.acknowledge(self, question, answer)
        if ret and not self.game.hasBeenClosed:
            breakList = answer.getData()[1]
            for cellIndex in breakList:
                cell = self.game.grid[cellIndex]
                if cell and not cell.isEmpty():
                    self.game.grid.breakCellConnection(cell)

            self.game.applyVisualEffect('DeepScan', self.game, None, breakList, self.areaIndex)
        return ret

    def selectionCallback(self, cellIndex, parentIndex):
        ret = False
        selectedCell = self.game.grid[parentIndex]
        highlightCell = self.game.grid[cellIndex]
        if cellIndex == parentIndex:
            deepScanVisuals = self.game.getVisualEffect('DeepScan')
            if deepScanVisuals:
                deepScanVisuals.setScanToCell(selectedCell)
        if selectedCell and highlightCell:
            ret = highlightCell.stoneType != 0 and highlightCell.groupID != 0 and not highlightCell.isSpecialCell()
            if ret:
                highlightCell.setCellState(0)
                self.game.grid.fixBreakCellConnection(highlightCell)
        return ret

    def cancelEffect(self):
        ret = False
        if EffectAreaSelectionBase.cancelEffect(self):
            deepScanVisuals = self.game.getVisualEffect('DeepScan')
            if deepScanVisuals:
                deepScanVisuals.resetScan()
            ret = True
        return ret


# return  # was bare module-level return

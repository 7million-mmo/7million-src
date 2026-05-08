# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\EffectShortCircuit.pyo
# Compiled at: 2009-12-01 03:22:36
import logging
from client.libs.minigames.effects.EffectAreaSelectionBase import EffectAreaSelectionBase

class EffectShortCircuit(EffectAreaSelectionBase):

    def __init__(self, game, ackMsgID):
        EffectAreaSelectionBase.__init__(self, game, ackMsgID)
        self.newType = None
        return

    def activateEffect(self, toolItem, slot, effectParam, index):
        self.newType = effectParam.get('targetColor', None)
        if not self.newType:
            logging.error('activateEffect - missing parameter targetColor, only got %s', str(effectParam))
        else:
            self.newType = int(self.newType)
            EffectAreaSelectionBase.activateEffect(self, toolItem, slot, effectParam, index, startCellIndex=35)
            self.oldType = self.game.grid[index].stoneType
        return

    def acknowledge(self, question, answer):
        ret = EffectAreaSelectionBase.acknowledge(self, question, answer)
        if ret and not self.game.hasBeenClosed:
            self.game.applyVisualEffect('ShortCircuit', self.game, None, answer.getData()[1])
        return ret

    def selectionCallback(self, cellIndex, parentIndex):
        ret = False
        selectedCell = self.game.grid[parentIndex]
        highlightCell = self.game.grid[cellIndex]
        if selectedCell and highlightCell and selectedCell.stoneType > 0 and highlightCell.stoneType > 0:
            ret = selectedCell.stoneType == highlightCell.stoneType and not highlightCell.isSpecialCell()
            if ret and self.newType:
                newGeom = self.game.grid.cellFactory.cells[self.newType]
                newGeom[highlightCell.getCellState()].instanceTo(highlightCell)
        return ret


# return  # was bare module-level return

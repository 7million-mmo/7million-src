# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\EffectScrambler.pyo
# Compiled at: 2009-12-01 03:22:36
import logging
from client.libs.minigames.effects.EffectAreaSelectionBase import EffectAreaSelectionBase
from client.libs.minigames.core.MiniGameCell import MiniGameCell

class EffectScrambler(EffectAreaSelectionBase):

    def __init__(self, game, ackMsgID):
        EffectAreaSelectionBase.__init__(self, game, ackMsgID)
        return

    def activateEffect(self, toolItem, slot, effectParam, index):
        EffectAreaSelectionBase.activateEffect(self, toolItem, slot, effectParam, index, startCellIndex=113)
        return

    def acknowledge(self, question, answer):
        ret = EffectAreaSelectionBase.acknowledge(self, question, answer)
        if ret and not self.game.hasBeenClosed:
            changeList = answer.getData()[1]
            for (cellIndex, newType) in zip(changeList[0::2], changeList[1::2]):
                (x, y) = self.game.grid.indexToXY(cellIndex)
                cell = self.game.grid[cellIndex]
                if cell:
                    self.changeCell(cell, newType)

            self.game.applyVisualEffect('Scrambler', self.game, None, changeList)
        return ret

    def selectionCallback(self, cellIndex, parentIndex):
        ret = False
        selectedCell = self.game.grid[parentIndex]
        highlightCell = self.game.grid[cellIndex]
        if selectedCell and highlightCell:
            ret = (highlightCell.stoneType == 0 or highlightCell.groupID == 0) and not highlightCell.isSpecialCell()
            if ret:
                animGeom = self.game.grid.cellFactory.getCellByName('scramblerAnim')
                if animGeom:
                    MiniGameCell.prepareAnimState(animGeom[0], highlightCell, True, True)
        return ret

    def changeCell(self, cell, newType):
        if cell.isEmpty():
            self.game.grid.addNewCell(newType, 0, cell.cellIndex, clickCallback=self.game.grid.emptyClickCallback, rightClickCallback=self.game.grid.emptyRightClickCallback, withinCallback=self.game.grid.emptyWithinCallback, withoutCallback=self.game.grid.emptyWithoutCallback)
        elif newType == 0:
            cellIndex = cell.cellIndex
            self.game.grid.removeCell(cellIndex, True)
        else:
            cell.changeType(newType, self.game.grid.cellFactory.cells[newType])
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\securityhacker\SecurityHackerChooserGrid.pyo
# Compiled at: 2009-12-01 03:22:37
import logging
from panda3d.core import Vec3
from client.libs.minigames.securityhacker.SecurityHackerCell import SecurityHackerChooserCell
from client.libs.minigames.core.Grid import Grid
from client.libs.minigames.core.MiniGameDisplay import MiniGameDisplay

class SecurityHackerChooserGrid(Grid):

    def __init__(self, numStonesList, cellSizeX, cellSizeY, cellFactory, gridFrame, handleMaxCellCount, fieldCountTextPath, clickCallback=None, rightClickCallback=None, withinCallback=None, withoutCallback=None):
        width = len(numStonesList)
        height = 1
        Grid.__init__(self, width, height, cellSizeX, cellSizeY, cellFactory, gridFrame)
        self.counterTexts = []
        for (idx, numStones) in enumerate(numStonesList):
            stoneType = idx + 1
            cell = self.cellClass(self.cellFactory.cells[stoneType], stoneType, idx, self.getCellPosition(idx), handleMaxCellCount, numStones, self.gridFrame, clickCallback=clickCallback, rightClickCallback=rightClickCallback, withinCallback=withinCallback, withoutCallback=withoutCallback)
            if handleMaxCellCount:
                self.counterTexts.append(MiniGameDisplay(fieldCountTextPath))
                self.counterTexts[-1].reparentTo(cell, 2)
            self[idx] = cell
            self.updateCellCounter(idx)

        return

    def setCellClass(self):
        self.cellClass = SecurityHackerChooserCell
        return

    def addNewCell(self, stoneType, idx, clickCallback=None, rightClickCallback=None, withinCallback=None, withoutCallback=None):
        logging.error("You can't add cells here")
        return

    def removeBg(self, index):
        for cell in self:
            if cell:
                cell.unselect()

        return

    def removeAllBg(self):
        for idx in range(len(self)):
            self.removeBg(idx)

        return

    def addStone(self, index):
        self[index].incrementCount()
        self.updateCellCounter(index)
        return

    def removeStone(self, index):
        self[index].decrementCount()
        self.updateCellCounter(index)
        return

    def updateCellCounter(self, index):
        if self.counterTexts and self.counterTexts[index]:
            countText = ''
            if self[index].stoneCount != 0:
                countText = str(self[index].stoneCount)
            self.counterTexts[index].setText(countText)
        return

    def enableDragging(self, enable):
        for cell in self:
            if cell:
                cell.enableDragging(enable)

        return

    def unselectCell(self, idx):
        self[idx].unselect(self.counterTexts[idx])
        return


# return  # was bare module-level return

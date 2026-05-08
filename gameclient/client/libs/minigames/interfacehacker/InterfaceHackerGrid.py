# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\interfacehacker\InterfaceHackerGrid.pyo
# Compiled at: 2009-12-01 03:22:38
from panda3d.core import Vec3
from client.libs.minigames.core.Grid import Grid
from client.libs.minigames.interfacehacker.InterfaceHackerCell import InterfaceHackerCell

class InterfaceHackerGrid(Grid):

    def __init__(self, width, height, cellSizeX, cellSizeY, cellFactory, gridFrame, emptyClickCallback=None, emptyRightClickCallback=None, emptyWithinCallback=None, emptyWithoutCallback=None):
        Grid.__init__(self, width, height, cellSizeX, cellSizeY, cellFactory, gridFrame)
        self.emptyClickCallback = emptyClickCallback
        self.emptyRightClickCallback = emptyRightClickCallback
        self.emptyWithinCallback = emptyWithinCallback
        self.emptyWithoutCallback = emptyWithoutCallback
        for idx in range(self.width * self.height):
            self.addEmptyCell(idx)

        return

    def setCellClass(self):
        self.cellClass = InterfaceHackerCell
        return

    def findNextAboveStoneY(self, x, y):
        ret = -1
        while y >= 0 and ret == -1:
            if self[self.xyToIndex(x, y)] is not None:
                ret = y
            y = y - 1

        return ret

    def removeCell(self, index, destroy=True, addEmptyCell=True):
        cell = Grid.removeCell(self, index, destroy)
        if addEmptyCell:
            self.addEmptyCell(index)
        return cell

    def destroy(self):
        for (index, cell) in enumerate(self):
            if cell is not None:
                self.removeCell(index, True, False)

        return

    def addNewCell(self, stoneType, groupID, idx, clickCallback=None, rightClickCallback=None, withinCallback=None, withoutCallback=None):
        self[idx].destroy()
        cell = self.cellClass(self.cellFactory.cells[stoneType], stoneType, idx, groupID, self.getCellPosition(idx), self.gridFrame, clickCallback=clickCallback, rightClickCallback=rightClickCallback, withinCallback=withinCallback, withoutCallback=withoutCallback)
        self[idx] = cell
        return cell

    def addEmptyCell(self, idx):
        w = self.cellSizeX / 2.0
        h = self.cellSizeY / 2.0
        cell = self.cellClass(None, 0, idx, 0, self.getCellPosition(idx), self.gridFrame, clickCallback=self.emptyClickCallback, rightClickCallback=self.emptyRightClickCallback, withinCallback=self.emptyWithinCallback, withoutCallback=self.emptyWithoutCallback, frameSize=(
         -w, w, h, -h))
        self[idx] = cell
        return

    def breakConnections(self, groupIDsToBreak):
        for cell in self:
            if cell is not None and cell.groupID in groupIDsToBreak:
                self.breakCellConnection(cell)

        return

    def breakCellConnection(self, cell):
        self.fixBreakCellConnection(cell)
        cell.breakConnection()
        return

    def fixBreakCellConnection(self, cell):
        cellGroup = cell.groupID
        if cellGroup > 0:
            idx = cell.cellIndex
            (x, y) = self.indexToXY(idx)
            if y - 1 >= 0 and self[idx - self.width] and self[idx - self.width].stoneType > 0 and self[idx - self.width].groupID == cellGroup:
                self[idx - self.width].updateCellStateAnd(27)
            if x + 1 < self.width and self[idx + 1] and self[idx + 1].stoneType > 0 and self[idx + 1].groupID == cellGroup:
                self[idx + 1].updateCellStateAnd(23)
            if y + 1 < self.height and self[idx + self.width] and self[idx + self.width].stoneType > 0 and self[idx + self.width].groupID == cellGroup:
                self[idx + self.width].updateCellStateAnd(30)
            if x - 1 >= 0 and self[idx - 1] and self[idx - 1].stoneType > 0 and self[idx - 1].groupID == cellGroup:
                self[idx - 1].updateCellStateAnd(29)
        return

    def fixWeldCellConnection(self, cell):
        if cell.groupID > 0:
            idx = cell.cellIndex
            (x, y) = self.indexToXY(idx)
            stoneVisIdx = 0
            if y - 1 >= 0 and self[idx - self.width] is not None and self[idx - self.width].stoneType > 0 and self[idx - self.width].groupID == cell.groupID:
                self[idx - self.width].updateCellStateOr(4)
                stoneVisIdx = stoneVisIdx + 1
            if x + 1 < self.width and self[idx + 1] is not None and self[idx + 1].stoneType > 0 and self[idx + 1].groupID == cell.groupID:
                self[idx + 1].updateCellStateOr(8)
                stoneVisIdx = stoneVisIdx + 2
            if y + 1 < self.height and self[idx + self.width] is not None and self[idx + self.width].stoneType > 0 and self[idx + self.width].groupID == cell.groupID:
                self[idx + self.width].updateCellStateOr(1)
                stoneVisIdx = stoneVisIdx + 4
            if x - 1 >= 0 and self[idx - 1] is not None and self[idx - 1].stoneType > 0 and self[idx - 1].groupID == cell.groupID:
                self[idx - 1].updateCellStateOr(2)
                stoneVisIdx = stoneVisIdx + 8
            cell.setCellState(stoneVisIdx)
        return

    def moveCellTo(self, oldIndex, newIndex):
        if self[newIndex] is not None and self[newIndex].isEmpty():
            self[newIndex].destroy()
            self[newIndex] = None
        cell = Grid.moveCellTo(self, oldIndex, newIndex)
        self.addEmptyCell(oldIndex)
        return cell

    def undoGroupSelection(self, selectionList, highlightCells):
        Grid.undoGroupSelection(self, selectionList, highlightCells)
        for idx in range(len(self)):
            if self[idx] is not None:
                self.fixWeldCellConnection(self[idx])

        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\lockcracker\LockCrackerGrid.pyo
# Compiled at: 2009-12-01 03:22:36
import logging
from direct.interval.IntervalGlobal import Parallel, Sequence
from client.libs.minigames.core.Grid import Grid
from client.libs.minigames.lockcracker.LockCrackerCell import LockCrackerCell, LockCrackerPin

class LockCrackerGridBase(Grid):

    def __init__(self, width, height, cellSizeX, cellSizeY, cellFactory, gridFrame):
        Grid.__init__(self, width, height, cellSizeX, cellSizeY, cellFactory, gridFrame)
        return

    def __dropStone(self, cell, dropIntervals, dropHeight, durationDrop):
        if cell.cellIndex + self.width * dropHeight < self.width * self.height:
            cellIndex = cell.cellIndex
            dropIntervals.append(cell.moveDown(dropHeight, durationDrop))
            self[cellIndex] = None
            self[cellIndex + self.width * dropHeight] = cell
        else:
            logging.error('Attempt to drop the stone out of the board. dropHeight too big: %d (for cellIndex: %d)', dropHeight, cell.cellIndex)
        return

    def dropStones(self, durationDrop):
        dropIntervals = []
        for columnStart in range(self.width * (self.height - 1), self.width * self.height):
            numEmptyStones = 0
            for cellIndex in range(columnStart, columnStart - self.width * self.height, -self.width):
                cell = self[cellIndex]
                if cell is None:
                    numEmptyStones += 1
                elif numEmptyStones > 0:
                    self.__dropStone(cell, dropIntervals, numEmptyStones, durationDrop)

        return Parallel(*dropIntervals)

    def dropColumns(self, durationDrop, dropPerColumn):
        dropIntervals = []
        for (columnIndex, dropHeight) in enumerate(dropPerColumn):
            if dropHeight > 0:
                for cell in self.getColumnCellsReversed(columnIndex):
                    if cell is not None:
                        self.__dropStone(cell, dropIntervals, dropHeight, durationDrop)

        return Parallel(*dropIntervals)

    def __moveStonesRight(self, emptyColumns, cellFunc, *args):
        results = []
        numEmptyColumns = 0
        for column in range(self.width // 2, -1, -1):
            if column in emptyColumns:
                numEmptyColumns += 1
            elif numEmptyColumns > 0:
                for cellIndex in range(column, column + self.width * self.height, self.width):
                    cell = self[cellIndex]
                    if cell:
                        self[cellIndex] = None
                        self[cellIndex + numEmptyColumns] = cell
                        results.append(cellFunc(cell, numEmptyColumns, *args))

        return results

    def shiftStonesRight(self, emptyColumns, durationShift):
        return Parallel(*self.__moveStonesRight(emptyColumns, self.cellClass.moveRight, durationShift))

    def moveStonesRight(self, emptyColumns):
        self.__moveStonesRight(emptyColumns, self.cellClass.jumpRight)
        return

    def shiftStonesLeft(self, emptyColumns, durationShift):
        shiftIntervals = []
        numEmptyColumns = 0
        for column in range(self.width // 2 + 1, self.width):
            if column in emptyColumns:
                numEmptyColumns += 1
            elif numEmptyColumns > 0:
                for cellIndex in range(column, column + self.width * self.height, self.width):
                    cell = self[cellIndex]
                    if cell:
                        shiftIntervals.append(cell.moveLeft(numEmptyColumns, durationShift))
                        self[cellIndex] = None
                        self[cellIndex - numEmptyColumns] = cell

        return Parallel(*shiftIntervals)

    def getRoomAboveColumn(self, columnIndex):
        roomAbove = 0
        for cell in self.getColumnCells(columnIndex):
            if cell is not None:
                break
            roomAbove += 1

        return roomAbove

    def getRoomBelowColumn(self, columnIndex):
        roomBelow = 0
        for cell in reversed(self.getColumnCells(columnIndex)):
            if cell is not None:
                break
            roomBelow += 1

        return roomBelow

    def getMinMaxColumnIndexForMoving(self):
        minColIndex = 0
        maxColIndex = self.width - 1
        emptyColumns = self.findEmptyColumns()
        for col in emptyColumns:
            if col == minColIndex:
                minColIndex += 1

        for col in reversed(emptyColumns):
            if col == maxColIndex:
                maxColIndex -= 1

        return (
         minColIndex, maxColIndex)

    def moveCellTo(self, oldIndex, newIndex):
        Grid.moveCellTo(self, oldIndex, newIndex)
        self[newIndex].setPos(self.getCellPosition(newIndex))
        self[newIndex].targetPos = None
        return

    def moveColumnUp(self, columnIndex, offset):
        if offset:
            destIndex = self.xyToIndex(columnIndex, 0)
            startIndex = self.xyToIndex(columnIndex, offset)
            numCellsToMove = self.height - offset
            for i in range(numCellsToMove):
                if self[startIndex]:
                    self.moveCellTo(startIndex, destIndex)
                destIndex += self.width
                startIndex += self.width

        return

    def moveColumnDown(self, columnIndex, offset):
        if offset:
            destIndex = self.xyToIndex(columnIndex, self.height - 1)
            startIndex = self.xyToIndex(columnIndex, self.height - 1 - offset)
            numCellsToMove = self.height - offset
            for i in range(numCellsToMove):
                if self[startIndex]:
                    self.moveCellTo(startIndex, destIndex)
                destIndex -= self.width
                startIndex -= self.width

        return

    def fixupColumn(self, columnIndex):
        idx = columnIndex
        for cell in self.getColumnCells(columnIndex):
            if cell:
                cell.cellIndex = idx
                cell.setPos(self.getCellPosition(idx))
                cell.targetPos = None
            idx += self.width

        return

    def moveColumnRight(self, columnIndex, offset):
        originalCells = self.getColumnCells(columnIndex)
        for ci in range(offset):
            colIndex = columnIndex + ci
            self[colIndex:colIndex + self.height * self.width:self.width] = self.getColumnCells(colIndex + 1)
            self.fixupColumn(colIndex)

        colIndex = columnIndex + offset
        self[colIndex:colIndex + self.height * self.width:self.width] = originalCells
        self.fixupColumn(colIndex)
        return

    def moveColumnLeft(self, columnIndex, offset):
        originalCells = self.getColumnCells(columnIndex)
        for ci in range(offset):
            colIndex = columnIndex - ci
            self[colIndex:colIndex + self.height * self.width:self.width] = self.getColumnCells(colIndex - 1)
            self.fixupColumn(colIndex)

        colIndex = columnIndex - offset
        self[colIndex:colIndex + self.height * self.width:self.width] = originalCells
        self.fixupColumn(colIndex)
        return

    def moveColumn(self, startIndex, offset, minColIndex, maxColIndex):
        if offset != (0, 0):
            (x, y) = self.indexToXY(startIndex)
            (xOffset, yOffset) = offset
            if yOffset != 0:
                if yOffset > 0:
                    yOffset = min(self.getRoomBelowColumn(x), yOffset)
                    self.moveColumnDown(x, yOffset)
                else:
                    yOffset = -min(self.getRoomAboveColumn(x), abs(yOffset))
                    self.moveColumnUp(x, -yOffset)
            if xOffset != 0:
                if xOffset > 0:
                    targetColumn = min(maxColIndex, x + xOffset)
                    xOffset = targetColumn - x
                    self.moveColumnRight(x, xOffset)
                else:
                    targetColumn = max(minColIndex, x + xOffset)
                    xOffset = targetColumn - x
                    self.moveColumnLeft(x, abs(xOffset))
            return (
             xOffset, yOffset)
        else:
            return (0, 0)
        return


class LockCrackerGrid(LockCrackerGridBase):

    def __init__(self, *args, **kwds):
        LockCrackerGridBase.__init__(self, *args, **kwds)
        w = int(self.cellSizeX / 2)
        h = int(self.cellSizeY / 2)
        self.cellFrameSize = (-w, w, h, -h)
        return

    def setCellClass(self):
        self.cellClass = LockCrackerCell
        return

    def addNewCell(self, *args, **kwds):
        return LockCrackerGridBase.addNewCell(self, frameSize=self.cellFrameSize, *args, **kwds)


class LockCrackerPinGrid(LockCrackerGridBase):

    def setCellClass(self):
        self.cellClass = LockCrackerPin
        return

    def findColumnsWithoutPinOfType(self, pinType):
        emptyColumns = []
        for index in range(self.width):
            pinsFound = False
            for cell in self.getColumnCells(index):
                if cell and cell.stoneType == pinType:
                    pinsFound = True
                    break

            if not pinsFound:
                emptyColumns.append(index)

        return emptyColumns


# return  # was bare module-level return

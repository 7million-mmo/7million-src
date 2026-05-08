# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\securityhacker\SecurityHackerGrid.pyo
# Compiled at: 2009-12-01 03:22:37
import logging
from panda3d.core import Vec3
from client.libs.minigames.securityhacker.SecurityHackerCell import SecurityHackerCell
from client.libs.minigames.core.Grid import Grid

class SecurityHackerGrid(Grid):
    GRIDTYPE_4x4_22 = 1
    GRIDTYPE_6x6_23 = 2
    GRIDTYPE_6x6_32 = 3
    GRIDTYPE_8x8_24 = 4
    GRIDTYPE_8x8_42 = 5
    GRIDTYPE_9x9_33 = 6

    def __init__(self, gridType, cellSizeX, cellSizeY, cellFactory, gridFrame, groupWidthSpacing, groupHeightSpacing, borderOffsetX, borderOffsetY, highlightFactory):
        self.gridType = gridType
        self.groupWidthSpacing = groupWidthSpacing
        self.groupHeightSpacing = groupHeightSpacing
        self.borderOffsetX = borderOffsetX
        self.borderOffsetY = borderOffsetY
        (width, height) = self.getWidthHeight()
        Grid.__init__(self, width, height, cellSizeX, cellSizeY, cellFactory, gridFrame)
        self.bitmapSizeX = cellSizeX
        self.bitmapSizeY = cellSizeY
        if cellFactory.cells[1]:
            bounds = cellFactory.cells[1][0].getTightBounds()
            currentDimension = bounds[1] - bounds[0]
            self.bitmapSizeX = currentDimension[0]
            self.bitmapSizeY = currentDimension[2]
        self.highlightFactory = highlightFactory
        return

    def setCellClass(self):
        self.cellClass = SecurityHackerCell
        return

    def precalcPositions(self):
        self.cellPositions = []
        (cellCountX, cellCountY) = self.getGroupSize()
        yPos = self.cellSizeY / 2.0 + self.borderOffsetY
        for y in range(self.height):
            xPos = self.cellSizeX / 2.0 + self.borderOffsetX
            if y % cellCountY == 0 and y > 0:
                yPos += self.groupHeightSpacing
            for x in range(self.width):
                if x % cellCountX == 0 and x > 0:
                    xPos += self.groupWidthSpacing
                self.cellPositions.append(Vec3(xPos, 0, yPos))
                xPos += self.cellSizeX

            yPos += self.cellSizeY

        return

    def getGroupSize(self):
        return [
         (2, 2), (2, 3), (3, 2), (2, 4), (4, 2), (3, 3)][self.gridType - 1]

    def getGroupCount(self):
        (cellCountX, cellCountY) = self.getGroupSize()
        return (cellCountY, cellCountX)

    def getWidthHeight(self):
        rows = self.getNumRows()
        return (rows, rows)

    def getNumRows(self):
        (cellCountX, cellCountY) = self.getGroupSize()
        return cellCountX * cellCountY

    def getGroupIDFromIndex(self, index):
        (groupCountX, groupCountY) = self.getGroupCount()
        (x, y) = self.indexToXY(index)
        groupIdxX = x // groupCountX
        groupIdxY = y // groupCountY
        return groupIdxY * groupCountX + groupIdxX

    def addNewCell(self, stoneType, idx, movable=True, clickCallback=None, rightClickCallback=None, withinCallback=None, withoutCallback=None):
        w = int(self.bitmapSizeX / 2.0) - 1
        h = int(self.bitmapSizeY / 2.0) - 1
        if stoneType > 0:
            cell = self.cellClass(self.cellFactory.cells[stoneType], stoneType, idx, self.getCellPosition(idx), movable, self.gridFrame, clickCallback=clickCallback, rightClickCallback=rightClickCallback, withinCallback=withinCallback, withoutCallback=withoutCallback, frameSize=(
             -w, w, h, -h), positiveHighlight=self.highlightFactory.getCellByName('positive'))
        else:
            cell = self.cellClass(None, stoneType, idx, self.getCellPosition(idx), True, self.gridFrame, clickCallback=clickCallback, rightClickCallback=rightClickCallback, withinCallback=withinCallback, withoutCallback=withoutCallback, frameSize=(
             -w, w, h, -h), positiveHighlight=self.highlightFactory.getCellByName('positive'))
        self[idx] = cell
        if stoneType > 0:
            if not cell.movable:
                cell.setCellState(3)
        return cell

    def destroy(self):
        Grid.destroy(self)
        return

    def removeCell(self, index, destroy=True):
        Grid.removeCell(self, index, destroy)
        return

    def getMissingStonesList(self):
        numNeededTypes = self.getNumRows()
        ret = [numNeededTypes] * numNeededTypes
        for type in self.getAllStoneTypes():
            if type > 0:
                ret[type - 1] = ret[type - 1] - 1

        return ret

    def enableDragging(self, enable):
        for cell in self:
            if cell:
                cell.enableDragging(enable)

        return


# return  # was bare module-level return

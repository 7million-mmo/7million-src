# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\electricity\ElectricityGrid.pyo
# Compiled at: 2009-12-01 03:22:36
import math
from panda3d.core import Vec3, Vec2
from client.libs.minigames.core.Grid import Grid
from client.libs.minigames.electricity.ElectricityCell import ElectricityCell

class ElectricityGrid(Grid):

    def __init__(self, width, height, cellSizeX, cellSizeY, cellFactory, gridFrame):
        Grid.__init__(self, width, height, cellSizeX, cellSizeY, cellFactory, gridFrame)
        return

    def setCellClass(self):
        self.cellClass = ElectricityCell
        return

    def addNewCell(self, stoneType, stoneGroupID, stonePins, idx, clickCallback=None, rightClickCallback=None, withinCallback=None, withoutCallback=None):
        if stoneType > 0:
            cell = self.cellClass(self.cellFactory.cells[stoneType], stoneType, idx, stoneGroupID, stonePins, self.cellSizeX, self.cellSizeY, self.getCellPosition(idx), self.gridFrame, clickCallback=clickCallback, rightClickCallback=rightClickCallback, withinCallback=withinCallback, withoutCallback=withoutCallback)
        else:
            w = self.cellSizeX / 2.0
            h = self.cellSizeY / 2.0
            cell = self.cellClass(None, stoneType, idx, 0, 0, self.cellSizeX, self.cellSizeY, self.getCellPosition(idx), self.gridFrame, clickCallback=clickCallback, rightClickCallback=rightClickCallback, withinCallback=withinCallback, withoutCallback=withoutCallback, frameSize=(
             -w, w, h, -h))
        self[idx] = cell
        return cell

    def getMoveToIdx(self, fromIdx, toIdx):
        ret = None
        if self[toIdx].isEmpty():
            start = self.indexToXY(fromIdx)
            end = self.indexToXY(toIdx)
            diff = (end[0] - start[0], end[1] - start[1])
            if diff in [4, 5, 6, 7, 8]:
                ret = toIdx
            elif diff == (-1, -1):
                if self[fromIdx - 1].isEmpty() or self[fromIdx - self.width].isEmpty():
                    ret = toIdx
            elif diff == (-1, 1):
                if self[fromIdx - 1].isEmpty() or self[fromIdx + self.width].isEmpty():
                    ret = toIdx
            elif diff == (1, -1):
                if self[fromIdx + 1].isEmpty() or self[fromIdx - self.width].isEmpty():
                    ret = toIdx
            elif diff == (1, 1):
                if self[fromIdx + 1].isEmpty() or self[fromIdx + self.width].isEmpty():
                    ret = toIdx
        return ret

    def getMoveToIdxBresen(self, fromIdx, toIdx):
        ret = None
        if self[toIdx].isEmpty():
            start = self.indexToXY(fromIdx)
            end = self.indexToXY(toIdx)
            diff = (
             end[0] - start[0], end[1] - start[1])
            if diff in [4, 5, 6, 7, 8]:
                ret = toIdx
            elif diff == (-1, -1):
                if self[fromIdx - 1].isEmpty() or self[fromIdx - self.width].isEmpty():
                    ret = toIdx
            elif diff == (-1, 1):
                if self[fromIdx - 1].isEmpty() or self[fromIdx + self.width].isEmpty():
                    ret = toIdx
            elif diff == (1, -1):
                if self[fromIdx + 1].isEmpty() or self[fromIdx - self.width].isEmpty():
                    ret = toIdx
            elif diff == (1, 1):
                if self[fromIdx + 1].isEmpty() or self[fromIdx + self.width].isEmpty():
                    ret = toIdx
            if ret is None:
                diff = [
                 0, 0]
                if end[0] > start[0]:
                    diff[0] = 1
                elif end[0] < start[0]:
                    diff[0] = -1
                if end[1] > start[1]:
                    diff[1] = 1
                elif end[1] < start[1]:
                    diff[1] = -1
                if (diff[0] == 0 or (end[0] - start[0]) * diff[0] < 0) and (diff[1] == 0 or (end[1] - start[1]) * diff[1] < 0):
                    return
                if diff[0] != 0:
                    newFromIdx = self.xyToIndex(start[0] + diff[0], start[1])
                    if self[newFromIdx].isEmpty():
                        return self.getMoveToIdxBresen(newFromIdx, toIdx)
                if diff[1] != 0:
                    newFromIdx = self.xyToIndex(start[0], start[1] + diff[1])
                    if self[newFromIdx].isEmpty():
                        return self.getMoveToIdxBresen(newFromIdx, toIdx)
            return ret
        return

    def getEndCell(self):
        ret = None
        idx = 0
        while ret is None and idx < len(self):
            if self[idx] and self[idx].isEnd():
                ret = self[idx]
            else:
                idx = idx + 1

        return ret

    def getStartCell(self):
        ret = None
        idx = 0
        while ret is None and idx < len(self):
            if self[idx] and self[idx].isStart():
                ret = self[idx]
            else:
                idx = idx + 1

        return ret

    def getNextFlowCell(self, cell, endPin, forceFlown=True):
        if cell is None or endPin is None or endPin < 0 or endPin > 3:
            return
        currentIdx = cell.cellIndex
        (cellX, cellY) = self.indexToXY(currentIdx)
        if endPin == 0 and cellY == 0 or endPin == 2 and cellY == self.height - 1 or endPin == 1 and cellX == self.width - 1 or endPin == 3 and cellX == 0:
            return
        nextCellIdx = currentIdx + [-self.width, 1, self.width, -1][endPin]
        flowCell = self[nextCellIdx]
        if forceFlown and not flowCell.flown:
            return
        if flowCell.stonePins & [4, 8, 1, 2][endPin] == 0:
            return
        return flowCell

    def changeFlowAnimType(self, animType):
        cell = self.getStartCell()
        while cell is not None:
            endPin = cell.getEndPin()
            if endPin is None:
                cell = None
            else:
                cell.setFlowAnimType(animType)
                cell = self.getNextFlowCell(cell, endPin)

        return

    def isCellFlowRelevant(self, cellIndex):
        ret = False
        cell = self[cellIndex]
        (cellX, cellY) = self.indexToXY(cellIndex)
        if not cell.isEmpty():
            directionList = [
             (1, 0, -1, 4), (2, 1, 0, 8), (4, 0, 1, 1), (8, -1, 0, 2)]
            curDirectionIdx = 0
            while not ret and curDirectionIdx < len(directionList):
                (directionBit, addX, addY, cellDirectionBit) = directionList[curDirectionIdx]
                if cell.stonePins & directionBit == directionBit:
                    if cellX + addX >= 0 and cellX + addX < self.width and cellY + addY >= 0 and cellY + addY < self.height:
                        newCellIdx = self.xyToIndex(cellX + addX, cellY + addY)
                        if self[newCellIdx].isFlown() and self[newCellIdx].stonePins & cellDirectionBit == cellDirectionBit:
                            ret = True
                curDirectionIdx += 1

        return ret


# return  # was bare module-level return

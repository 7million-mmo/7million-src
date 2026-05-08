# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\Grid.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from panda3d.core import Vec3, Vec2
from direct.interval.MetaInterval import Parallel
from client.libs.minigames.core.ArraySelector import ArraySelector
from client.libs.minigames.core.MiniGameCell import MiniGameCell
from client.libs.minigames.core.ArraySelector import ArraySelector
from client.libs.network.ProtocolDatatypes import MD5

class Grid(list):

    def __init__(self, width, height, cellSizeX, cellSizeY, cellFactory, gridFrame):
        list.__init__(self, [None] * width * height)
        self.arraySelector = ArraySelector(width, height)
        self.setCellClass()
        self.width = width
        self.height = height
        self.gridFrame = gridFrame
        self.cellSizeX = cellSizeX
        self.cellSizeY = cellSizeY
        self.cellFactory = cellFactory
        self.precalcPositions()
        return

    def setCellClass(self):
        self.cellClass = MiniGameCell
        return

    def precalcPositions(self):
        self.cellPositions = []
        yPos = self.cellSizeY / 2
        for y in range(self.height):
            xPos = self.cellSizeX / 2
            for x in range(self.width):
                self.cellPositions.append(Vec3(xPos, 0, yPos))
                xPos += self.cellSizeX

            yPos += self.cellSizeY

        return

    def destroy(self):
        for (index, cell) in enumerate(self):
            if cell is not None:
                self.removeCell(index, True)

        return

    def addNewCell(self, stoneType, idx, clickCallback=None, releaseCallback=None, rightClickCallback=None, withinCallback=None, withoutCallback=None, **kwds):
        cell = self.cellClass(self.cellFactory.cells[stoneType], stoneType, idx, self.getCellPosition(idx), self.gridFrame, clickCallback=clickCallback, releaseCallback=releaseCallback, rightClickCallback=rightClickCallback, withinCallback=withinCallback, withoutCallback=withoutCallback, **kwds)
        self[idx] = cell
        return cell

    def getCellPosition(self, index):
        return self.cellPositions[index]

    def getAvgPos(self, indexList):
        ave = Vec3(0, 0, 0)
        numStones = len(indexList)
        if numStones > 0:
            for i in indexList:
                ave = ave + self.getCellPosition(i)

            ave = ave / numStones
        return ave

    def removeCell(self, index, destroy=True):
        cell = self[index]
        if cell is not None:
            if destroy:
                cell.destroy()
            else:
                cell.unbindHandlers()
            self[index] = None
        return cell

    def removeAllCells(self, destroy=True):
        for index in range(0, self.width * self.height):
            cell = self[index]
            if cell is not None:
                if destroy:
                    cell.destroy()
                else:
                    cell.unbindHandlers()
                self[index] = None

        return

    def moveCellTo(self, oldIndex, newIndex):
        cell = self[oldIndex]
        cell.cellIndex = newIndex
        self[newIndex] = cell
        self[oldIndex] = None
        return cell

    def swapCells(self, index1, index2):
        if self[index1] is not None:
            oldCell = self[index2]
            self[index2] = None
            self.moveCellTo(index1, index2)
            if oldCell is not None:
                oldCell.cellIndex = index1
                self[index1] = oldCell
        elif self[index2] is not None:
            self.moveCellTo(index2, index1)
        return

    def getStoneTypes(self, idxList):
        array = []
        for idx in idxList:
            cell = self[idx]
            if cell is None:
                array.append(0)
            else:
                array.append(cell.stoneType)

        return array

    def getMd5(self):
        array = ''
        for cell in self:
            if cell is None:
                array += chr(0)
            else:
                array += chr(cell.stoneType)

        return MD5(array)

    def checkMd5(self, md5):
        boardMD5 = self.getMd5()
        if boardMD5 != md5:
            logging.error('Grid.checkMd5: checksum error %s != %s', str(boardMD5), str(md5))
            logging.error('Grid board: %s', str(self.getAllStoneTypes()))
        else:
            logging.info('Grid.checkMd5 ok: %s', str(boardMD5))
        return

    def getAllStoneTypes(self):
        return self.getStoneTypes(list(range(self.width * self.height)))

    def foreach(self, selectionList, function, *args):
        for index in selectionList:
            if self[index] is not None:
                function(self[index], *args)

        return

    def indexToXY(self, index):
        x = index % self.width
        y = index // self.width
        return (x, y)

    def xyToIndex(self, x, y):
        return x + y * self.width

    def getHighLightedList(self):
        ret = []
        for index in range(len(self)):
            if self[index] is not None:
                if self[index].isHighlighted():
                    ret.append(index)

        return ret

    def getNonEmptyIndices(self):
        return [index for (index, cell) in enumerate(self) if cell is not None]

    def getNonEmptyIndicesLastRow(self):
        nonEmptyIndices = self.getNonEmptyIndices()
        return nonEmptyIndices[len(nonEmptyIndices) - self.width:]

    def getColumnCells(self, index):
        return self[index:self.width * self.height:self.width]

    def getColumnCellsReversed(self, index):
        ret = self.getColumnCells(index)
        ret.reverse()
        return ret

    def findEmptyColumns(self):
        emptyColumns = []
        for index in range(self.width):
            if self.getColumnCells(index).count(None) == self.height:
                emptyColumns.append(index)

        return emptyColumns

    def findNextAboveStoneY(self, x, y):
        ret = -1
        while y >= 0 and ret == -1:
            if self[self.xyToIndex(x, y)] != None:
                ret = y
            y = y - 1

        return ret

    def findNextHoleY(self, x, y):
        ret = -1
        while y >= 0 and ret == -1:
            if self[self.xyToIndex(x, y)] is None:
                ret = y
            y = y - 1

        return ret

    def neighbor(self, index, offset):
        pos = Vec2(*self.indexToXY(index))
        newPos = pos + offset
        if newPos[0] >= 0 and newPos[0] < self.width and newPos[1] >= 0 and newPos[1] < self.height:
            return int(newPos[1]) * self.width + int(newPos[0])
        else:
            return
        return

    def checkConsistency(self):
        consistent = True
        return consistent

    def setAllCellStates(self, screen):
        for (idx, state) in enumerate(screen):
            self[idx].setCellState(state)

        return

    def __str__(self):
        stones = self.getStoneTypes(list(range(self.width * self.height)))
        s = ''
        for (index, stone) in enumerate(stones):
            if index % self.width == 0:
                s += '\n'
            s += str(stone) + ' '

        return s

    def doGroupSelection(self, parentIndex, selectionList, highlightCells, markerModel, intervalMaker, markingColorScale, markingScale, selectCallBack=None, markingColorScaleCallback=None):
        ret = None
        if markerModel is not None:
            if not selectCallBack:
                self[parentIndex].select(markerModel)
        intervals = []
        for idx in selectionList:
            if self[idx] is not None:
                if highlightCells:
                    self[idx].highlight(True)
                if markerModel is not None and selectCallBack and selectCallBack(idx, parentIndex):
                    self[idx].select(markerModel)
                    if intervalMaker:
                        intervals.append(intervalMaker.interval(self[idx]))
                elif markingScale is not None:
                    self[idx].setScale(markingScale)

        for idx in range(len(self)):
            if idx not in selectionList:
                if self[idx] is not None:
                    if highlightCells:
                        self[idx].highlight(False)
                    if markingColorScale and (markingColorScaleCallback is None or markingColorScaleCallback(idx)):
                        self[idx].setColorScale(markingColorScale, markingColorScale, markingColorScale, 1.0)
            elif self[idx] is not None and markingColorScale and markingColorScaleCallback is not None and markingColorScaleCallback(idx):
                self[idx].setColorScale(markingColorScale, markingColorScale, markingColorScale, 1.0)

        if len(intervals) > 0:
            ret = Parallel(*intervals)
        return ret

    def undoGroupSelection(self, selectionList, highlightCells):
        if highlightCells:
            for index in selectionList:
                if self[index] is not None:
                    self[index].highlight(False)

        for idx in range(len(self)):
            if self[idx] is not None:
                self.unselectCell(idx)
                self[idx].setScale(1.0)
                self[idx].setColorScaleOff()

        return

    def unselectCell(self, idx):
        self[idx].unselect()
        return

    def getSelectionList(self, areaTypeId, rootIndex):
        return self.arraySelector.getSelectionList(areaTypeId, *self.indexToXY(rootIndex))


# return  # was bare module-level return

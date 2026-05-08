# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\interfacehacker\InterfaceHackerCellGroup.pyo
# Compiled at: 2009-12-01 03:22:38
from panda3d.core import Vec3
from client.libs.minigames.core.Grid import Grid
from client.libs.minigames.interfacehacker.InterfaceHackerCell import InterfaceHackerCell

class InterfaceHackerCellGroup(Grid):

    def __init__(self, board, width, height, groupID, posFrame, gridFrame, startXPosition, startYPosition, unpackedStones, leftPressCallback=None, leftReleaseCallback=None, rightPressCallback=None):
        needEmptyCellsForCallbacks = leftPressCallback is not None or leftReleaseCallback is not None or rightPressCallback is not None
        Grid.__init__(self, width, height, board.cellSizeX, board.cellSizeY, board.cellFactory, gridFrame)
        self.board = board
        self.positionX = startXPosition
        self.positionY = startYPosition
        self.posFrame = posFrame
        self.groupID = groupID
        self.numRightRotations = 0
        self.clickCell = None
        myUnpackedStones = list(unpackedStones)
        for y in range(height):
            for x in range(width):
                idx = self.xyToIndex(x, y)
                stoneType = 0
                if len(myUnpackedStones) > 0:
                    stoneType = myUnpackedStones.pop(0)
                if stoneType > 0:
                    self.addNewCell(stoneType, groupID, idx, leftPressCallback, leftReleaseCallback, rightPressCallback)

        if needEmptyCellsForCallbacks:
            frameSize = (
             -self.board.cellSizeX * 1.5, self.board.cellSizeX * (self.width + 0.5), self.board.cellSizeY * (self.height + 0.5), -self.board.cellSizeY * 1.5)
            self.clickCell = self.cellClass(None, 0, None, None, self.getCellPosition(0), self.gridFrame, clickCallback=leftPressCallback, releaseCallback=leftReleaseCallback, rightClickCallback=rightPressCallback, frameSize=frameSize)
        self.__updatedCellStates()
        self.__updateFramePosition()
        return

    def setCellClass(self):
        self.cellClass = InterfaceHackerCell
        return

    def addNewCell(self, stoneType, groupID, idx, leftPressCallback, leftReleaseCallback, rightPressCallback):
        cellGeom = self.cellFactory.cells[stoneType]
        cell = self.cellClass(cellGeom, stoneType, idx, groupID, self.getCellPosition(idx), self.gridFrame, clickCallback=leftPressCallback, releaseCallback=leftReleaseCallback, rightClickCallback=rightPressCallback)
        self[idx] = cell
        return cell

    def destroy(self):
        if self.clickCell:
            self.clickCell.destroy()
            self.clickCell = None
        Grid.destroy(self)
        return

    def canBePlaced(self):
        return self.__testPosition(self.positionX, self.positionY)

    def getIndexInGrid(self):
        return self.board.xyToIndex(self.positionX, self.positionY)

    def getNumRightRotations(self):
        return self.numRightRotations

    def placeIntoGrid(self, clickCallback=None, rightClickCallback=None, withinCallback=None, withoutCallback=None):
        for idx in range(self.width * self.height):
            if self[idx] and self[idx].stoneType > 0:
                (x, y) = self.indexToXY(idx)
                x += self.positionX
                y += self.positionY
                boardIdx = self.board.xyToIndex(x, y)
                self.board.addNewCell(self[idx].stoneType, self.groupID, boardIdx, clickCallback=clickCallback, rightClickCallback=rightClickCallback, withinCallback=withinCallback, withoutCallback=withoutCallback)
                self.board[boardIdx].setCellState(self[idx].getCellState())

        return

    def moveLeft(self):
        return self.__moveToPosition(self.positionX - 1, self.positionY)

    def moveRight(self):
        return self.__moveToPosition(self.positionX + 1, self.positionY)

    def moveDown(self):
        return self.__moveToPosition(self.positionX, self.positionY + 1)

    def moveRotate(self):
        correction = [
         (1, 1), (1, 0), (0, 0), (0, 1)]
        midOld = ((self.width + correction[self.numRightRotations][0]) // 2, (self.height + correction[self.numRightRotations][1]) // 2)
        self._rotateRight()
        midNew = ((self.width + correction[self.numRightRotations][0]) // 2, (self.height + correction[self.numRightRotations][1]) // 2)
        newX = self.positionX + midOld[0] - midNew[0]
        newY = self.positionY + midOld[1] - midNew[1]
        isOk = self.__moveToPosition(newX, newY)
        if not isOk:
            if not self.__testPosition(newX, newY, justTestBorder=True):
                if newX < self.board.width // 2:
                    if self.__testPosition(newX + 1, newY, justTestBorder=True):
                        isOk = self.__moveToPosition(newX + 1, newY)
                    elif self.__testPosition(newX + 2, newY, justTestBorder=True):
                        isOk = self.__moveToPosition(newX + 2, newY)
                elif self.__testPosition(newX - 1, newY, justTestBorder=True):
                    isOk = self.__moveToPosition(newX - 1, newY)
                elif self.__testPosition(newX - 2, newY, justTestBorder=True):
                    isOk = self.__moveToPosition(newX - 2, newY)
        if not isOk:
            self._rotateLeft()
        else:
            self.__updatedCellStates()
            self.__fixPositions()
            self.numRightRotations = self.numRightRotations + 1 & 3
        return isOk

    def _rotateRight(self):
        oldElements = self.__getElementsAsDict()
        self.__swapWidthHeight()
        for i in range(0, self.width * self.height):
            (x, y) = self.indexToXY(i)
            oldX = y
            oldY = self.width - 1 - x
            cell = oldElements[(oldX, oldY)]
            self[i] = cell
            if cell:
                cell.cellIndex = i

        return

    def _rotateLeft(self):
        oldElements = self.__getElementsAsDict()
        self.__swapWidthHeight()
        for i in range(0, self.width * self.height):
            (x, y) = self.indexToXY(i)
            oldX = self.height - 1 - y
            oldY = x
            cell = oldElements[(oldX, oldY)]
            self[i] = cell
            if cell:
                cell.cellIndex = i

        return

    def __getElementsAsDict(self):
        elements = {}
        for idx in range(self.width * self.height):
            cell = self[idx]
            elements[self.indexToXY(idx)] = cell

        return elements

    def __swapWidthHeight(self):
        if self.width != self.height:
            oldWidth = self.width
            self.width = self.height
            self.height = oldWidth
            self.precalcPositions()
        return

    def __moveToPosition(self, newX, newY):
        isOk = self.__testPosition(newX, newY)
        if isOk:
            self.positionX = newX
            self.positionY = newY
            self.__updateFramePosition()
        return isOk

    def __fixPositions(self):
        for cell in self:
            if cell:
                cell.setPos(self.getCellPosition(cell.cellIndex))

        return

    def __updateFramePosition(self):
        if self.posFrame:
            boardIdx = self.board.xyToIndex(self.positionX, self.positionY)
            pos = self.board.getCellPosition(boardIdx)
            self.posFrame.setPos(pos - Vec3(self.board.cellSizeX / 2.0, 0, self.board.cellSizeY / 2.0))
        return

    def __updatedCellStates(self):
        for idx in range(self.width * self.height):
            if self[idx] and self[idx].stoneType > 0:
                stoneVisIdx = 0
                (x, y) = self.indexToXY(idx)
                if y - 1 >= 0 and self[idx - self.width] and self[idx - self.width].stoneType > 0:
                    stoneVisIdx = stoneVisIdx + 1
                if x + 1 < self.width and self[idx + 1] and self[idx + 1].stoneType > 0:
                    stoneVisIdx = stoneVisIdx + 2
                if y + 1 < self.height and self[idx + self.width] and self[idx + self.width].stoneType > 0:
                    stoneVisIdx = stoneVisIdx + 4
                if x - 1 >= 0 and self[idx - 1] and self[idx - 1].stoneType > 0:
                    stoneVisIdx = stoneVisIdx + 8
                self[idx].setCellState(stoneVisIdx)

        return

    def __testPosition(self, newX, newY, justTestBorder=False):
        isOk = True
        idx = 0
        while idx < self.width * self.height and isOk:
            if self[idx] and self[idx].stoneType > 0:
                (x, y) = self.indexToXY(idx)
                x += newX
                y += newY
                if x < 0 or x >= self.board.width or y < 0 or y >= self.board.height:
                    isOk = False
                elif not justTestBorder:
                    boardIdx = self.board.xyToIndex(x, y)
                    isOk = not (self.board[boardIdx] and self.board[boardIdx].stoneType > 0)
            idx = idx + 1

        return isOk

    def getMid(self):
        return Vec3(self.width * self.board.cellSizeX / 2.0, 0, self.height * self.board.cellSizeY / 2.0)


# return  # was bare module-level return

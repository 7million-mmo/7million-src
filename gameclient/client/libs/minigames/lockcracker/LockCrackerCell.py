# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\lockcracker\LockCrackerCell.pyo
# Compiled at: 2009-12-01 03:22:36
from direct.gui.DirectGui import *
from direct.interval.IntervalGlobal import *
import direct.gui.DirectGuiGlobals as DGG
from panda3d.core import Vec3, Vec4, NodePath
from client.libs.minigames.core.MiniGameCell import MiniGameCell
from proto.gui.OrderedGeom import OrderedGeom

def index2xy(index, gameDimensionX):
    y = index // gameDimensionX
    x = index % gameDimensionX
    return (x, y)


def index2Pos(index, gameDimensionX, stoneDimensionX, stoneDimensionY):
    (x, y) = index2xy(index, gameDimensionX)
    return (x * stoneDimensionX + stoneDimensionX / 2.0, 0, y * stoneDimensionY + stoneDimensionY / 2.0)


class LockCrackerCellMoveMixin:
    stoneDimensionX = 22
    stoneDimensionY = 22
    gameDimensionX = 15
    gameDimensionY = 10

    def __init__(self):
        self.targetPos = None
        return

    def getStartPos(self):
        startPos = self.getPos()
        if self.targetPos is not None:
            startPos = self.targetPos
            self.targetPos = None
        return startPos

    def _move(self, offset, durationPerCell, cellIndexDelta, storeTargetPos=False):
        addOffset = Vec3(offset[0] * self.stoneDimensionX, 0, offset[1] * self.stoneDimensionY)
        offset.remove(0)
        duration = offset[0] * durationPerCell
        currentPos = self.getStartPos()
        targetPos = currentPos + addOffset
        if storeTargetPos == True:
            self.targetPos = targetPos
        self.cellIndex += cellIndexDelta
        return LerpPosInterval(self, duration, targetPos, currentPos)

    def moveRight(self, numColumns, durationPerColumn):
        return self._move([numColumns, 0], durationPerColumn, numColumns, True)

    def moveLeft(self, numColumns, durationPerColumn):
        return self._move([-numColumns, 0], -durationPerColumn, -numColumns, True)

    def removeInterval(self, duration):
        return Sequence(Func(self.destroy))

    def index2xy(self, index):
        return index2xy(index, self.gameDimensionX)

    def index2Pos(self, index):
        return index2Pos(index, self.gameDimensionX, self.stoneDimensionX, self.stoneDimensionY)


class LockCrackerCell(MiniGameCell, LockCrackerCellMoveMixin):

    def __init__(self, geom, stoneIndex, cellIndex, pos, parent, clickCallback=None, rightClickCallback=None, withinCallback=None, withoutCallback=None, sortOrder=1, **kwds):
        LockCrackerCellMoveMixin.__init__(self)
        MiniGameCell.__init__(self, geom, stoneIndex, cellIndex, pos, parent, clickCallback=clickCallback, rightClickCallback=rightClickCallback, withinCallback=withinCallback, withoutCallback=withoutCallback, sortOrder=sortOrder, **kwds)
        self.initialiseoptions(LockCrackerCell)
        self.found = False
        return

    def moveDown(self, numLines, durationPerLine):
        return self._move([0, numLines], durationPerLine, numLines * LockCrackerCell.gameDimensionX, True)


class LockCrackerPin(LockCrackerCell):
    highlightFrame = None

    def __init__(self, geom, stoneIndex, cellIndex, pos, parent, clickCallback=None, rightClickCallback=None, withinCallback=None, withoutCallback=None, sortOrder=2, **kwds):
        LockCrackerCellMoveMixin.__init__(self)
        MiniGameCell.__init__(self, geom, stoneIndex, cellIndex, Vec3(*self.index2Pos(cellIndex)), parent, sortOrder=sortOrder, **kwds)
        self.initialiseoptions(LockCrackerPin)
        self.column = self.index2xy(cellIndex)[0]
        self.disableButton()
        return


# return  # was bare module-level return

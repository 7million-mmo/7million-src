# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\interfacehacker\InterfaceHackerCell.pyo
# Compiled at: 2009-12-01 03:22:38
from direct.gui.DirectGui import *
import direct.gui.DirectGuiGlobals as DGG
from panda3d.core import Vec3, Vec4, MouseButton, TextNode, PlaneNode, Plane, ClipPlaneAttrib, NodePath
from proto.gui.OrderedGeom import OrderedGeom
from direct.interval.IntervalGlobal import *
from client.libs.minigames.core.MiniGameCell import MiniGameCell

class InterfaceHackerCell(MiniGameCell):

    def __init__(self, geom, stoneType, index, groupID, position, parentNode, clickCallback=None, releaseCallback=None, rightClickCallback=None, **kwds):
        self.groupID = groupID
        MiniGameCell.__init__(self, geom, stoneType, index, position, parentNode, clickCallback=clickCallback, releaseCallback=releaseCallback, rightClickCallback=rightClickCallback, **kwds)
        self.initialiseoptions(InterfaceHackerCell)
        return

    def isEmpty(self):
        return self.stoneType == 0

    def breakConnection(self):
        self.setCellState(0)
        self.groupID = 0
        return

    def getDeleteInterval(self, animStartFunc=None):
        duration = 0
        intervals = []
        if animStartFunc:
            intervals.append(animStartFunc)
        (squNodePath, duration) = self.switchToAnimState(16, hide=True)
        squNode = squNodePath.node()
        squNodePath.hide()
        intervals.append(Func(self.switchToAnimState, 16))
        intervals.append(Wait(duration))
        intervals.append(Func(self.destroy))
        return Sequence(*intervals)

    def getFallingInterval(self, fallSpeed, pos, moveTo=True):
        if not moveTo:
            movePos = self.getPos()
            self.setPos(pos)
        else:
            movePos = pos
        return LerpPosInterval(self, fallSpeed, movePos, blendType='easeIn')

    def updateCellStateAnd(self, andVal):
        cellstateBefore = self.getCellState()
        if cellstateBefore is not None:
            self.setCellState(cellstateBefore & andVal)
        return

    def updateCellStateOr(self, orVal):
        cellstateBefore = self.getCellState()
        if cellstateBefore is not None:
            self.setCellState(cellstateBefore | orVal)
        return


# return  # was bare module-level return

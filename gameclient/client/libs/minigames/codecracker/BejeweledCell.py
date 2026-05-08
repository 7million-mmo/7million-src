# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\codecracker\BejeweledCell.pyo
# Compiled at: 2009-12-01 03:22:36
import random
from direct.gui.DirectGui import *
import direct.gui.DirectGuiGlobals as DGG
from panda3d.core import Vec3, Vec4, MouseButton, TextNode, PlaneNode, Plane, ClipPlaneAttrib, NodePath
from proto.gui.OrderedGeom import OrderedGeom
from direct.interval.IntervalGlobal import LerpScaleInterval, LerpPosInterval, Wait, Sequence, Parallel, Func
from client.libs.minigames.core.MiniGameCell import MiniGameCell

class BejeweledCell(MiniGameCell):
    CELLTYPE_NORMAL = 0
    CELLTYPE_SPECIAL = 1

    def __init__(self, geom, stoneType, index, position, parentNode, clickCallback, rightClickCallback, withinCallback, withoutCallback, **kwds):
        MiniGameCell.__init__(self, geom, stoneType, index, position, parentNode, clickCallback=clickCallback, rightClickCallback=rightClickCallback, withinCallback=withinCallback, withoutCallback=withoutCallback, **kwds)
        self.initialiseoptions(BejeweledCell)
        self.setParameters(0, 0, 0, None, None, None)
        self.celltype = BejeweledCell.CELLTYPE_NORMAL
        return

    def isSpecialCell(self):
        return self.celltype != BejeweledCell.CELLTYPE_NORMAL

    def setParameters(self, removeWaitNormal, removeWaitAfterStage, removeSortOrder, intervalMaker, stoneShadow, shadowIntervalMaker):
        self.removeWaitNormal = removeWaitNormal
        self.removeWaitAfterStage = removeWaitAfterStage
        self.removeSortOrder = removeSortOrder
        self.intervalMaker = intervalMaker
        self.stoneShadow = stoneShadow
        self.shadowIntervalMaker = shadowIntervalMaker
        return

    def getDeleteInterval(self, stageComplete=False, animStartFunc=None):
        intervals = []
        if stageComplete:
            intervals.append(Wait(random.random() * self.removeWaitAfterStage))
        else:
            intervals.append(Wait(random.random() * self.removeWaitNormal))
        intervals.append(Func(self.setBin, 'gui-popup', 1))
        intervals.append(Func(self.switchToAnimState, 2, True))
        if animStartFunc:
            intervals.append(animStartFunc)
        if self.intervalMaker:
            removeInterval = self.intervalMaker.interval(self)
        else:
            removeInterval = None
        if self.stoneShadow and self.shadowIntervalMaker and self.intervalMaker:
            shadowParentNode = NodePath('')
            shadowNode = self.stoneShadow.copyTo(shadowParentNode)
            shadowParentNode.reparentTo(self.getParent(), self.removeSortOrder - 1)
            shadowParentNode.setBin('gui-popup', 0)
            shadowNode.hide()
            shadowMoveInterval = Parallel(self.intervalMaker.interval(shadowParentNode), self.shadowIntervalMaker.interval(shadowNode))
            shadowInterval = Sequence(Func(self.__posShadow, shadowParentNode), Func(shadowNode.showThrough), shadowMoveInterval, Func(shadowNode.removeNode), Func(shadowParentNode.removeNode))
        else:
            shadowInterval = None
        if shadowInterval and removeInterval:
            intervals.append(Parallel(shadowInterval, removeInterval))
        elif shadowInterval:
            intervals.append(shadowInterval)
        elif removeInterval:
            intervals.append(removeInterval)
        intervals.append(Func(self.destroy))
        return Sequence(*intervals)

    def __posShadow(self, shadow):
        pos = self.getPos()
        shadow.setPos(pos[0], 0, pos[2])
        return

    def getFallingInterval(self, fallSpeed, pos, moveTo=True):
        if not moveTo:
            movePos = self.getPos()
            self.setPos(pos)
        else:
            movePos = pos
        return LerpPosInterval(self, fallSpeed, movePos, blendType='easeIn')


# return  # was bare module-level return

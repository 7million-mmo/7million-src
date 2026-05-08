# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\codecracker\BejeweledSpecialCell.pyo
# Compiled at: 2009-12-01 03:22:37
import random
from direct.gui.DirectGui import *
from direct.interval.IntervalGlobal import LerpScaleInterval, LerpPosInterval, Wait, Sequence, Parallel, Func
from panda3d.core import NodePath
from proto.gui.OrderedGeom import OrderedGeom
from client.libs.minigames.codecracker.BejeweledCell import BejeweledCell

class BejeweledSpecialCell(BejeweledCell):

    def __init__(self, geom, stoneType, index, position, parentNode, clickCallback, rightClickCallback, withinCallback, withoutCallback, **kwds):
        BejeweledCell.__init__(self, geom, stoneType, index, position, parentNode, clickCallback, rightClickCallback, withinCallback, withoutCallback, **kwds)
        self.initialiseoptions(BejeweledSpecialCell)
        self.celltype = BejeweledCell.CELLTYPE_SPECIAL
        return

    def getDeleteInterval(self, stageComplete=False, animStartFunc=None):
        if stageComplete:
            return BejeweledCell.getDeleteInterval(self, stageComplete, animStartFunc)
        else:
            duration = 0
            (np, duration) = self.switchToAnimState(2)
            intervals = []
            if animStartFunc:
                intervals.append(animStartFunc)
            intervals.append(Wait(duration))
            intervals.append(Func(self.destroy))
            return Sequence(*intervals)
        return


# return  # was bare module-level return

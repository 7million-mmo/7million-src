# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\ParabolicCurve.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from panda3d.core import Vec2, Vec3, Vec4, TextNode
from direct.interval.IntervalGlobal import Sequence, Func
from direct.interval.IntervalGlobal import *
from proto.framework.Configurable import Configurable

class ParabolicCurve(Configurable):

    def __init__(self, configPath):
        Configurable.__init__(self, configPath)
        self.frameWidth = 0
        self.frameHeight = 0
        return

    def setFrameWidth(self, width):
        self.frameWidth = width
        return

    def setFrameHeight(self, height):
        self.frameHeight = height
        return

    def loadParabolicCurveData(self, data):
        self.height = data.pop('height', 0)
        self.duration = data.pop('parabolaDuration', 1.14)
        self.order = data.pop('parabolaOrder', 3.0)
        return

    def parabolaFunc(self, t, frame, startPos, deltaPos):
        if frame and not frame.isEmpty():
            x = startPos[0] + t * deltaPos[0]
            y = startPos[2] + t * deltaPos[2]
            t = t * self.order * 2.0
            t = t - self.order
            h = self.height * t * t / self.order / self.order
            y = y - self.height + h
            pos = Vec3(x, 0, y)
            frame.setPos(pos)
        return

    def parabolaFuncScale(self, t, frame, startPos, deltaPos, doInverseZoom=False):
        if frame is not None and not frame.isEmpty():
            scale = t
            if doInverseZoom:
                scale = 1.0 - t
            x = startPos[0] + t * deltaPos[0] - scale * self.frameWidth / 2.0
            y = startPos[2] + t * deltaPos[2] - scale * self.frameHeight / 2.0
            t = t * self.order * 2.0
            t = t - self.order
            h = self.height * t * t / self.order / self.order
            y = y - self.height + h
            pos = Vec3(x, 0, y)
            frame.setPos(pos)
        return


# return  # was bare module-level return

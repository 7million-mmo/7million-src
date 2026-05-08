# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\OutroMasked.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from panda3d.core import Vec2, Vec3, Vec4, TextNode
from direct.interval.IntervalGlobal import Sequence, Func
from direct.interval.IntervalGlobal import *
from proto.framework.Configurable import Configurable
from client.libs.minigames.core.ParabolicCurve import ParabolicCurve
from client.libs.gui.gamegui.GameGUI import GameGUI
import client.libs.globalObjects as globalObjects
from client.libs.minigames.core.IntervalQueue import IntervalQueue

class OutroMasked(Configurable):

    def __init__(self, configPath):
        self.setPositions(Vec3(0, 0, 0), Vec3(0, 0, 0))
        Configurable.__init__(self, configPath)
        self.parabola = ParabolicCurve(configPath)
        return

    def setPositions(self, start, end):
        self.startPos = start
        self.endPos = end
        return

    def setFrameWidth(self, width):
        self.frameWidth = width
        self.parabola.setFrameWidth(width)
        return

    def setFrameHeight(self, height):
        self.frameHeight = height
        self.parabola.setFrameHeight(height)
        return

    def loadOutroMaskedData(self, data):
        self.failDuration = data.pop('failDuration', 0.8)
        self.successDuration = data.pop('successDuration', 0.8)
        self.outroZoom = data.pop('outroZoom', 1.15)
        self.outroGray = data.pop('outroGray', 0.9)
        self.frameWidth = data.pop('frameWidth', 0)
        self.frameHeight = data.pop('frameHeight', 0)
        self.failGreyPart = data.pop('failGreyPart', 0.9)
        self.successGreyPart = data.pop('successGreyPart', 1)
        self.startGrey = data.pop('startGrey', 0.4)
        self.midAlpha = data.pop('midAlpha', 0.6)
        self.endAlpha = data.pop('endAlpha', 0.8)
        return

    def doFail(self, mainframe, maskframe, cleanup):
        if maskframe:
            maskframe.setColor(Vec4(self.startGrey, self.startGrey, self.startGrey, 0))
            maskframe.reparentTo(mainframe, 4)
        deltaPos = Vec3(self.startPos[0] - self.endPos[0], 0, self.startPos[2] - self.endPos[2])
        interval = Parallel(LerpScaleInterval(mainframe, self.failDuration, 0), LerpFunc(self.parabola.parabolaFuncScale, self.failDuration, extraArgs=[mainframe, self.endPos, deltaPos, True]))
        if maskframe:
            interval.append(Sequence(LerpColorInterval(maskframe, self.failDuration * self.failGreyPart, Vec4(self.startGrey, self.startGrey, self.startGrey, self.midAlpha)), LerpColorInterval(maskframe, self.failDuration * (1.0 - self.failGreyPart), Vec4(0, 0, 0, self.endAlpha))))
        return Sequence(interval, Func(cleanup))

    def __myColorLerp(self, t, priority, frame):
        if frame and not frame.isEmpty():
            frame.setColor(1, 1, 1, 1.0 - t, priority)
        return

    def doSuccess(self, mainframe, maskframe, objectsHide, cleanup):
        if maskframe:
            maskframe.setColor(Vec4(self.outroGray, self.outroGray, self.outroGray, 0))
            maskframe.reparentTo(mainframe, 4)
        dur1 = self.successDuration * self.successGreyPart
        dur2 = self.successDuration * (1.0 - self.successGreyPart)
        zoomEndPos = Vec3(self.endPos[0] - self.frameWidth / 2.0 * self.outroZoom, 0, self.endPos[2] - self.frameHeight / 2.0 * self.outroZoom)
        interval = Parallel(LerpPosInterval(mainframe, self.successDuration, zoomEndPos), LerpScaleInterval(mainframe, self.successDuration, self.outroZoom), LerpFunc(self.__myColorLerp, duration=self.successDuration * self.successGreyPart, extraArgs=[1, mainframe]))
        if maskframe:
            interval.append(Sequence(LerpColorInterval(maskframe, dur1, Vec4(self.outroGray, self.outroGray, self.outroGray, 1)), Func(objectsHide), LerpColorInterval(maskframe, dur2, Vec4(self.outroGray, self.outroGray, self.outroGray, 0))))
        return Sequence(interval, Func(cleanup))


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\Layout2D.pyo
# Compiled at: 2009-12-01 03:22:47
import logging
from proto.framework.Service import handle
from direct.showbase.DirectObject import DirectObject
from panda3d.core import NodePath

class Layout2D(DirectObject):

    def __init__(self, minimumFontSize=10, maxLinesOnScreen=40):
        self.lineMinimumHeightInPixels = minimumFontSize
        self.linesPerScreenCount = maxLinesOnScreen
        if base.win:
            self.sizeX = base.win.getXSize()
            self.sizeY = base.win.getYSize()
        else:
            self.sizeX = 0
            self.sizeY = 0
        self.isDirectX = base.pipe.getInterfaceName().upper().startswith('DIRECTX')
        self.__calculateFactors()
        self.accept('window-event', self.__windowResize)
        self.handlers = []
        return

    def setParameters(self, minimumFontSize, maxLinesOnScreen):
        self.lineMinimumHeightInPixels = minimumFontSize
        self.linesPerScreenCount = maxLinesOnScreen
        self.__notifyHandlers()
        return

    def getSizeX(self):
        return self.sizeX

    def getSizeY(self):
        return self.sizeY

    def registerHandler(self, handler):
        self.handlers.append(handler)
        handler(self.xfactor, self.yfactor, self.scale, self.subPixelOffset)
        return

    def __calculateFactors(self):
        self.xfactor = 1.0
        self.yfactor = 1.0
        sy = self.sizeY
        if sy <= 0:
            sy = 1
        sx = self.sizeX
        if sx <= 0:
            sx = 1
        if self.sizeX > sy:
            self.xfactor = float(sx) / sy
        else:
            self.yfactor = float(sy) / sx
        self.scale = 2.0 / self.linesPerScreenCount
        scaleXMinimum = self.lineMinimumHeightInPixels * 2.0 / sx
        scaleYMinimum = self.lineMinimumHeightInPixels * 2.0 / sy
        self.scale = max(scaleYMinimum, scaleXMinimum, self.scale)
        if self.isDirectX:
            self.subPixelOffset = (
             -0.5 * self.sizeX / 1024.0, -0.5 * self.sizeY / 768.0)
        else:
            self.subPixelOffset = (0, 0)
        return

    def __notifyHandlers(self):
        self.__calculateFactors()
        for handler in self.handlers:
            handler(self.xfactor, self.yfactor, self.scale, self.subPixelOffset)

        return

    def __windowResize(self, window):
        if self.sizeX != window.getXSize() or self.sizeY != window.getYSize():
            self.sizeX = window.getXSize()
            self.sizeY = window.getYSize()
            logging.debug('New Window size: %d/%d', self.sizeX, self.sizeY)
            self.__notifyHandlers()
        return


class TopLeft4by3(NodePath):

    def __init__(self, layouter):
        NodePath.__init__(self, 'TopLeft4by3')
        self.reparentTo(aspect2d)
        layouter.registerHandler(self.layout)
        return

    def layout(self, xfactor, yfactor, scale, subPixelOffset):
        if yfactor == 1.0:
            xfactor = min(xfactor, 4.0 / 3.0)
            yfactor = min(xfactor / (4.0 / 3.0), 1.0)
            scale = 2.0 * yfactor / 768.0
            self.setScale(scale, 1, -scale)
            self.setPos(-xfactor + subPixelOffset[0] * scale, 0, yfactor - subPixelOffset[1] * scale)
        else:
            scale = 2.0 / 1024.0
            self.setScale(scale, 1, -scale)
            self.setPos(-1.0 + subPixelOffset[0] * scale, 0, 3.0 / 4.0 + subPixelOffset[1] * scale)
        return


class R2DRelativePosition(NodePath):

    def __init__(self, layouter, point, targetSystem, name='RelativePosition', sortOrder=0):
        NodePath.__init__(self, name)
        self.reparentTo(targetSystem, sortOrder)
        self.targetPoint = point
        self.targetSystem = targetSystem
        layouter.registerHandler(self.layout)
        return

    def layout(self, xfactor, yfactor, scale, subPixelOffset):
        newPos = self.targetSystem.getRelativePoint(render2d, self.targetPoint)
        self.setPos(newPos[0] + subPixelOffset[0], newPos[1], newPos[2] + subPixelOffset[1])
        return


# return  # was bare module-level return

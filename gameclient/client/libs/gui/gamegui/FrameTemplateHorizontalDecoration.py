# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\FrameTemplateHorizontalDecoration.pyo
# Compiled at: 2009-12-01 03:22:30
from math import floor
from proto.gui.FrameTemplate import FrameTemplate

class FrameTemplateHorizontalDecoration(FrameTemplate):

    def __init__(self, configPath):
        FrameTemplate.__init__(self, configPath)
        return

    def createGeometries(self):
        FrameTemplate.createGeometries(self)
        if self.geomsCreatedSuccessfully:
            self._makeGeomPart('decorationTop')
            self._makeGeomPart('decorationBottom')
        return

    def _buildingStrategy(self, parentGeomNode, frameSize, color, **kwds):
        (w, h) = self.topLeftDimensions
        stretchX = max(frameSize[0] - 2 * w, 0)
        stretchY = max(frameSize[1] - 2 * h, 0)
        decorationOffset = kwds.get('decorationOffset', 0.5)
        self._offsetGeom(parentGeomNode, self.topLeftGeom, 0, 0, w, h, frameSize, color)
        self._offsetGeom(parentGeomNode, self.topRightGeom, w + stretchX, 0, w * 2 + stretchX, h, frameSize, color)
        self._offsetGeom(parentGeomNode, self.bottomLeftGeom, 0, h + stretchY, w, h * 2 + stretchY, frameSize, color)
        self._offsetGeom(parentGeomNode, self.bottomRightGeom, w + stretchX, h + stretchY, w * 2 + stretchX, h * 2 + stretchY, frameSize, color)
        if stretchY > 0:
            self._offsetGeom(parentGeomNode, self.leftGeom, 0, h, w, h + stretchY, frameSize, color)
            self._offsetGeom(parentGeomNode, self.rightGeom, w + stretchX, h, w * 2 + stretchX, h + stretchY, frameSize, color)
            if stretchX > 0 and self.centerGeom:
                self._offsetGeom(parentGeomNode, self.centerGeom, w, h, w + stretchX, h + stretchY, frameSize, color)
        if stretchX > 0:
            if self.decorationTopGeom:
                (xOffset1, xOffset2, hd) = self.__calcOffsets(stretchX, self.decorationTopDimensions, decorationOffset)
                self._offsetGeom(parentGeomNode, self.topGeom, w, 0, w + xOffset1, h, frameSize, color)
                self._offsetGeom(parentGeomNode, self.decorationTopGeom, w + xOffset1, h - hd, w + xOffset2, h, frameSize, color)
                self._offsetGeom(parentGeomNode, self.topGeom, w + xOffset2, 0, w + stretchX, h, frameSize, color)
            else:
                self._offsetGeom(parentGeomNode, self.topGeom, w, 0, w + stretchX, h, frameSize, color)
            if self.decorationBottomGeom:
                (xOffset1, xOffset2, hd) = self.__calcOffsets(stretchX, self.decorationBottomDimensions, decorationOffset)
                self._offsetGeom(parentGeomNode, self.bottomGeom, w, h + stretchY, w + xOffset1, h * 2 + stretchY, frameSize, color)
                self._offsetGeom(parentGeomNode, self.decorationBottomGeom, w + xOffset1, h + stretchY, w + xOffset2, h + stretchY + hd, frameSize, color)
                self._offsetGeom(parentGeomNode, self.bottomGeom, w + xOffset2, h + stretchY, w + stretchX, h * 2 + stretchY, frameSize, color)
            else:
                self._offsetGeom(parentGeomNode, self.bottomGeom, w, h + stretchY, w + stretchX, h * 2 + stretchY, frameSize, color)
        return

    def __calcOffsets(self, stretchX, decorationDimensions, decorationOffset):
        (wd, hd) = decorationDimensions
        stretchXRemain = stretchX - wd
        xOffset1 = floor(stretchXRemain * decorationOffset)
        xOffset2 = xOffset1 + wd
        return (
         xOffset1, xOffset2, hd)


# return  # was bare module-level return

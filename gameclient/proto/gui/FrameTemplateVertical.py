# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\FrameTemplateVertical.pyo
# Compiled at: 2009-12-01 03:22:47
from proto.gui.FrameTemplate import FrameTemplate

class FrameTemplateVertical(FrameTemplate):

    def __init__(self, configPath):
        FrameTemplate.__init__(self, configPath)
        return

    def createGeometries(self):
        self.geomsCreatedSuccessfully = self._createGeometriesFromNameList(['top', 'middle', 'bottom'])
        return

    def _buildingStrategy(self, parentGeomNode, frameSize, color, **kwds):
        (w, h) = self.topDimensions
        usedHeight = h + self.bottomDimensions[1]
        stretchY = max(frameSize[1] - usedHeight, 0)
        self._offsetGeom(parentGeomNode, self.topGeom, 0, 0, w, h, frameSize, color)
        if stretchY > 0:
            self._offsetGeom(parentGeomNode, self.middleGeom, 0, h, w, h + stretchY, frameSize, color)
        self._offsetGeom(parentGeomNode, self.bottomGeom, 0, h + stretchY, w, h * 2 + stretchY, frameSize, color)
        return


# return  # was bare module-level return

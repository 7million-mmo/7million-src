# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\FrameTemplate.pyo
# Compiled at: 2009-12-01 03:22:47
import logging
from math import ceil
from panda3d.core import Point3, GeomVertexWriter, Vec4, NodePath, PandaNode, GeomNode, InternalName, GeomVertexFormat, ColorAttrib
from proto.framework.Configurable import Configurable
from proto.engine.TextureModel import TextureModel
from functools import reduce

class FrameTemplate(Configurable):

    def __init__(self, configPath):
        Configurable.__init__(self, configPath, autoConfigure=True)
        self.initialize()
        self.createGeometries()
        return

    def createGeometries(self):
        self.geomsCreatedSuccessfully = self._createGeometriesFromNameList([
         'topLeft', 'top', 'topRight',
         'left', 'right',
         'bottomLeft',
         'bottom', 'bottomRight'])
        if self.geomsCreatedSuccessfully:
            self._makeGeomPart('center')
        return

    def getValues(self):
        val = {}
        for name in ['topLeft', 'top', 'topRight', 'left', 'center', 'right', 'bottomLeft', 'bottom', 'bottomRight']:
            if hasattr(self, name):
                val[name] = getattr(self, name)

        return val

    def destroy(self):
        for name in ['topLeft', 'top', 'topRight', 'left', 'center', 'right', 'bottomLeft', 'bottom', 'bottomRight']:
            if hasattr(self, name + 'Geom'):
                delattr(self, name + 'Geom')
            if hasattr(self, name + 'Dimensions'):
                delattr(self, name + 'Dimensions')

        return

    def _createGeometriesFromNameList(self, names):
        return reduce(bool.__and__, list(map(self._makeGeomPart, names)))

    def _makeGeomPart(self, attrName):
        result = False
        geom = None
        dimensions = None
        name = getattr(self, attrName, None)
        if name:
            tm = TextureModel(name)
            if tm.getNumChildren() > 0:
                firstChild = tm.getChild(0)
                geoms = firstChild.findAllMatches('**/+GeomNode')
                if len(geoms) > 0:
                    dimensions = self._widthHeight(geoms[0])
                    geom = geoms[0].node()
                    result = True
                    geomData = geom.modifyGeom(0)
                    vdata = geomData.modifyVertexData()
                    vdata.setFormat(GeomVertexFormat.getV3c4t2())
        setattr(self, attrName + 'Geom', geom)
        setattr(self, attrName + 'Dimensions', dimensions)
        return result

    def _widthHeight(self, part):
        (minPoint, maxPoint) = part.getTightBounds()
        if minPoint != Point3(0, 0, 0):
            logging.warning("Geometry part for frame doesn't have origin at 0/0/0")
        return (
         maxPoint[0] - minPoint[0], maxPoint[2] - minPoint[2])

    def buildFrame(self, parentGeomNode, width, height, color, **kwds):
        frameSize = (
         ceil(width), ceil(height))
        self._buildingStrategy(parentGeomNode, frameSize, color, **kwds)
        return

    def _buildingStrategy(self, parentGeomNode, frameSize, color, **kwds):
        (w, h) = self.topLeftDimensions
        stretchX = max(frameSize[0] - 2 * w, 0)
        stretchY = max(frameSize[1] - 2 * h, 0)
        self._offsetGeom(parentGeomNode, self.topLeftGeom, 0, 0, w, h, frameSize, color)
        self._offsetGeom(parentGeomNode, self.topRightGeom, w + stretchX, 0, w * 2 + stretchX, h, frameSize, color)
        self._offsetGeom(parentGeomNode, self.bottomLeftGeom, 0, h + stretchY, w, h * 2 + stretchY, frameSize, color)
        self._offsetGeom(parentGeomNode, self.bottomRightGeom, w + stretchX, h + stretchY, w * 2 + stretchX, h * 2 + stretchY, frameSize, color)
        if stretchX > 0:
            self._offsetGeom(parentGeomNode, self.topGeom, w, 0, w + stretchX, h, frameSize, color)
            self._offsetGeom(parentGeomNode, self.bottomGeom, w, h + stretchY, w + stretchX, h * 2 + stretchY, frameSize, color)
        if stretchY > 0:
            self._offsetGeom(parentGeomNode, self.leftGeom, 0, h, w, h + stretchY, frameSize, color)
            self._offsetGeom(parentGeomNode, self.rightGeom, w + stretchX, h, w * 2 + stretchX, h + stretchY, frameSize, color)
            if stretchX > 0 and self.centerGeom:
                self._offsetGeom(parentGeomNode, self.centerGeom, w, h, w + stretchX, h + stretchY, frameSize, color)
        return

    def _offsetGeom(self, parentGeomNode, part, x0, y0, x1, y1, frameSize, frameColor):
        geom = part.modifyGeom(0)
        state = part.getGeomState(0)
        state = state.addAttrib(ColorAttrib.makeVertex())
        vdata = geom.modifyVertexData()
        if vdata.hasColumn(InternalName.getColor()):
            write = self._writeColorLerp
            if type(frameColor) == Vec4:
                write = self._writeColorConst
        else:
            write = self._writeColorNone
        vertexWrite = GeomVertexWriter(vdata, 'vertex')
        colorWrite = GeomVertexWriter(vdata, 'color')
        write(vertexWrite, colorWrite, x0, y0, frameSize, frameColor)
        write(vertexWrite, colorWrite, x0, y1, frameSize, frameColor)
        write(vertexWrite, colorWrite, x1, y1, frameSize, frameColor)
        write(vertexWrite, colorWrite, x1, y0, frameSize, frameColor)
        parentGeomNode.addGeom(geom, state)
        return

    def _writeColorLerp(self, vertexWrite, colorWrite, x, y, frameSize, frameColor):
        vertexWrite.setData3f(x, 0, y)
        xf = x / float(frameSize[0])
        yf = y / float(frameSize[1])
        colorWrite.setData4f((frameColor[0] * (1.0 - xf) + frameColor[3] * xf) * (1.0 - yf) + (frameColor[1] * (1.0 - xf) + frameColor[2] * xf) * yf)
        return

    def _writeColorConst(self, vertexWrite, colorWrite, x, y, frameSize, frameColor):
        vertexWrite.setData3f(x, 0, y)
        colorWrite.setData4f(frameColor)
        return

    def _writeColorNone(self, vertexWrite, colorWrite, x, y, frameSize, frameColor):
        vertexWrite.setData3f(x, 0, y)
        return


# return  # was bare module-level return

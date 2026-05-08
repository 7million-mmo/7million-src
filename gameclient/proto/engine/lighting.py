# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\lighting.pyo
# Compiled at: 2009-12-01 03:22:48
import sys, os, logging, struct
from panda3d.core import Vec3, Vec4, GeomVertexReader, GeomVertexWriter, GeomVertexFormat, InternalName, LightAttrib, NodePath, TextureAttrib
from proto.engine.utilities import getAllGeoms, getAllGeomNodes
sys.path.append('.')
sys.path.append('proto/libs/lighting')
try:
    import _lighting
    print('Imported fast lighting implementation')

    def __getLightParamList(lights):
        result = []
        for light in lights:
            result.append((light.getPoint(), light.getAttenuation(), light.getColor()))

        return result


    def __getDirectionalLights(lightSet):
        result = []
        for i in range(3):
            directionGetter = getattr(lightSet, 'getDirectionalHpr%d' % (i + 1), None)
            colorGetter = getattr(lightSet, 'getDirectionalColor%d' % (i + 1), None)
            if callable(directionGetter) and callable(colorGetter):
                color = colorGetter()
                if color != Vec4(0, 0, 0, 0):
                    direction = directionGetter()
                    result.append((Vec3(direction[0], -direction[2], direction[1]), color))

        return result


    def bakeLights(model, lights, ambient):
        transform = model.getNetTransform().getMat()
        geoms = getAllGeoms(model, mutable=True)
        _lighting.doCalculation(transform, [geom for geom in geoms], __getLightParamList(lights), True, ambient)
        return


    def calcLights(model, lights, lightSet):
        transform = model.getNetTransform().getMat()
        geoms = [geom for geom in getAllGeoms(model)]
        if lightSet:
            ambient = lightSet.getAmbientColor()
        else:
            ambient = None
        if geoms:
            return _lighting.doCalculation(transform, geoms, __getLightParamList(lights), False, ambient, __getDirectionalLights(lightSet))
        else:
            return []
        return


    def bakeVertexColors(model, vertexColors, ambient):
        geoms = getAllGeoms(model, mutable=True)
        geomList = [geom for geom in geoms]
        if len(geomList) > 0:
            _lighting.doBakeColors(geomList, vertexColors, ambient)
        return


except ImportError:
    print('Initialized slow lighting implementation')

    def bakeLights(model, lights, ambient):
        transform = model.getNetTransform().getMat()
        for geom in getAllGeoms(model, mutable=True):
            vdata = geom.modifyVertexData()
            if not vdata.hasColumn(InternalName.getColor()):
                vdata.setFormat(GeomVertexFormat.getV3n3c4t2())
            colorWrite = GeomVertexWriter(vdata, 'color')
            vertex = GeomVertexReader(vdata, 'vertex')
            normal = GeomVertexReader(vdata, 'normal')
            color = GeomVertexReader(vdata, 'color')
            while not vertex.isAtEnd():
                v = vertex.getData3f()
                n = normal.getData3f()
                c = Vec4(0, 0, 0, 1)
                vWorld = transform.xformPoint(v)
                nWorld = transform.xformVecGeneral(n)
                for light in lights:
                    c += light.calcLightColor(vWorld, nWorld)

                c += ambient
                colorWrite.setData4f(c.fmax(Vec4(0.0, 0.0, 0.0, 1.0)).fmin(Vec4(1.0, 1.0, 1.0, 1.0)))

        return


    def calcLights(model, lights, lightSet):
        vertexColors = []
        transform = model.getNetTransform().getMat()
        allLights = list(lights)
        if lightSet:
            allLights += lightSet.getRelevantLights()
        for geom in getAllGeoms(model):
            geomVertexColors = []
            vdata = geom.getVertexData()
            vertex = GeomVertexReader(vdata, 'vertex')
            normal = GeomVertexReader(vdata, 'normal')
            color = GeomVertexReader(vdata, 'color')
            while not vertex.isAtEnd():
                v = vertex.getData3f()
                n = normal.getData3f()
                c = Vec4(0, 0, 0, 1)
                vWorld = transform.xformPoint(v)
                nWorld = transform.xformVecGeneral(n)
                for light in allLights:
                    c += light.calcLightColor(vWorld, nWorld)

                c = c.fmax(Vec4(0.0, 0.0, 0.0, 1.0)).fmin(Vec4(1.0, 1.0, 1.0, 1.0))
                geomVertexColors.append(Vec3(c[0], c[1], c[2]))

            vertexColors.append(geomVertexColors)

        return vertexColors


    def bakeVertexColors(model, vertexColors, ambient):
        for (geom, geomVertexColors) in zip(getAllGeoms(model, mutable=True), vertexColors):
            vdata = geom.modifyVertexData()
            if not vdata.hasColumn(InternalName.getColor()):
                vdata.setFormat(GeomVertexFormat.getV3n3c4t2())
            colorWrite = GeomVertexWriter(vdata, 'color')
            i = 0
            while not colorWrite.isAtEnd():
                if geomVertexColors and i < len(geomVertexColors):
                    c = geomVertexColors[i]
                    c = Vec4(c[0], c[1], c[2], 1.0)
                    c += ambient
                    colorWrite.setData4f(c.fmax(Vec4(0.0, 0.0, 0.0, 1.0)).fmin(Vec4(1.0, 1.0, 1.0, 1.0)))
                else:
                    colorWrite.setData4f(1, 1, 1, 1)
                i += 1

        return


class VertexColorCache:

    def __init__(self):
        self.__vertexColors = {}
        self.__ambient = Vec4(0, 0, 0, 0)
        return

    def addVertexColors(self, model, vertexColors):
        if model is not None:
            self.__vertexColors[model] = vertexColors
        else:
            logging.error('VertexColorCache.addVertexColors: tried to add invalid model (None)')
        return

    def removeVertexColors(self, model):
        if model in self.__vertexColors:
            del self.__vertexColors[model]
        return

    def removeAllVertexColors(self):
        self.__vertexColors = {}
        return

    def bakeVertexColors(self, model):
        if model in self.__vertexColors:
            vcs = []
            i = 0
            for geomNode in getAllGeomNodes(model):
                for j in range(geomNode.getNumGeoms()):
                    append = True
                    geomState = geomNode.getGeomState(j)
                    textureAttrib = geomState.getAttrib(TextureAttrib.getClassType())
                    if textureAttrib:
                        texture = textureAttrib.getTexture()
                        if texture:
                            filename = texture.getFilename().getBasenameWoExtension()
                            if filename.endswith('_bright'):
                                append = False
                                geomNode.setGeomState(j, geomState.addAttrib(LightAttrib.makeAllOff()))
                    if append:
                        if i < len(self.__vertexColors[model]):
                            vcs.append(self.__vertexColors[model][i])
                        else:
                            logging.error('VertexColorCache.bakeVertexColors: incompatible lighting format')
                            return
                    else:
                        vcs.append(None)
                    i += 1

            bakeVertexColors(model, vcs, self.__ambient)
        return

    def bakeAllVertexColors(self):
        for model in self.__vertexColors:
            self.bakeVertexColors(model)

        return

    def unbakeVertexColors(self, model):
        if model and model in self.__vertexColors and not model.isEmpty():
            bakeVertexColors(model, [None] * len([geom for geom in getAllGeoms(model)]), None)
        return

    def unbakeAllVertexColors(self):
        for model in self.__vertexColors:
            self.unbakeVertexColors(model)

        return


class EntityVertexColorCache(VertexColorCache):

    def calcLights(self, entity, lights, lightSet):
        if isinstance(entity, NodePath):
            model = entity
        else:
            model = entity.getModel()
        if model:
            vertexColors = calcLights(model, lights, lightSet)
            self.addVertexColors(model, vertexColors)
        return


# return  # was bare module-level return

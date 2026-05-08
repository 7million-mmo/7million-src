# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\Model.pyo
# Compiled at: 2009-12-01 03:22:48
from panda3d.core import TextureAttrib, DepthWriteAttrib, TransparencyAttrib, ColorAttrib
from proto.engine.utilities import getAllGeomNodes
from proto.framework.Resource import Resource

class Model(Resource):

    def __init__(self, configPath, forceExport=False, loadImmediate=True):
        self.__disableSettingRenderState = False
        Resource.__init__(self, configPath, forceExport, loadImmediate)
        return

    def setDisableSettingRenderState(self, value):
        self.__disableSettingRenderState = value
        return

    def getDisableSettingRenderState(self):
        return self.__disableSettingRenderState

    def fixupRenderState(self):
        if not self.__disableSettingRenderState:
            for geomNode in getAllGeomNodes(self):
                for i in range(geomNode.getNumGeoms()):
                    state = geomNode.getGeomState(i)
                    textureAttrib = state.getAttrib(TextureAttrib.getClassType())
                    if textureAttrib:
                        texture = textureAttrib.getTexture()
                        if texture:
                            filename = texture.getFilename().getBasenameWoExtension()
                            transparencyAttrib = None
                            colorAttrib = None
                            depthWriteAttrib = None
                            if filename.find('_plant') >= 0:
                                transparencyAttrib = TransparencyAttrib.make(TransparencyAttrib.MDual)
                            if filename.find('_mask') >= 0:
                                transparencyAttrib = TransparencyAttrib.make(TransparencyAttrib.MBinary)
                            if filename.find('_shadow') >= 0:
                                depthWriteAttrib = DepthWriteAttrib.make(DepthWriteAttrib.MOff)
                                transparencyAttrib = TransparencyAttrib.make(TransparencyAttrib.MAlpha)
                            if filename.find('_bright') >= 0:
                                colorAttrib = ColorAttrib.makeOff()
                            for attrib in [transparencyAttrib, colorAttrib, depthWriteAttrib]:
                                if attrib:
                                    geomNode.setGeomState(i, geomNode.getGeomState(i).addAttrib(attrib))

        return


# return  # was bare module-level return

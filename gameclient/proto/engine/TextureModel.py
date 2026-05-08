# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\TextureModel.pyo
# Compiled at: 2009-12-01 03:22:48
from panda3d.core import TextureAttrib
from proto.engine.StaticModel import StaticModel
from proto.engine.utilities import getAllGeomStates
from proto.framework.Resource import Resource, ExportProperty

class TextureModel(StaticModel):

    def __init__(self, configPath, forceExport=False):
        self.__generateIco = False
        StaticModel.__init__(self, configPath, forceExport)
        self.__cacheWidthAndHeight()
        return

    def setGenerateIco(self, generateIco):
        self.__generateIco = generateIco
        return

    def getGenerateIco(self):
        return self.__generateIco

    def export(self, forceExport):
        textureOptions = self._generateTextureOptions()
        for (part, value) in list(self._StaticModel__modelData.items()):
            export = ExportProperty(part, value, 'TextureCards')
            self.addExportStep(export)
            self.extendExportSteps(export.generatePostEgg2BamPz(textureOptions))
            if self.__generateIco:
                export = ExportProperty(part, value, 'Png2Ico')
                self.addExportStep(export)
            self._models.append(self.getExportStep(-1).outputFilename)

        Resource.export(self, forceExport)
        return

    def __cacheWidthAndHeight(self):
        self.__width = 0
        self.__height = 0
        self.__depth = 0
        for geomState in getAllGeomStates(self):
            textureAttrib = geomState.getAttrib(TextureAttrib.getClassType())
            if textureAttrib:
                texture = textureAttrib.getTexture()
                if texture:
                    self.__width = max(self.__width, texture.getXSize())
                    self.__height = max(self.__height, texture.getYSize())
                    self.__depth = max(self.__height, texture.getZSize())

        return

    def getWidth(self):
        return self.__width

    def getHeight(self):
        return self.__height

    def getDepth(self):
        return self.__depth


# return  # was bare module-level return

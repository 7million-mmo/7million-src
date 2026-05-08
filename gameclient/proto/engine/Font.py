# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\Font.pyo
# Compiled at: 2009-12-01 03:22:48
import logging
from panda3d.core import Texture
from proto.framework.Resource import Resource, ExportProperty
from proto.engine.utilities import getModelTextureObjects

class Font(Resource):

    def __init__(self, configPath, forceExport=False):
        self.__name = ''
        self.__fonts = []
        self.__fontData = {}
        self.__textFont = None
        self.__lineHeight = None
        self.__fontTextures = []
        self.setDisableFiltering(False)
        Resource.__init__(self, configPath, forceExport)
        return

    def getTextFont(self):
        return self.__textFont

    def loadFontData(self, data):
        self.__fontData = data
        return

    def setDisableFiltering(self, data):
        self.disableFiltering = data
        return

    def setLineHeight(self, data):
        self.__lineHeight = data
        return

    def disableTextureFiltering(self, disableFiltering):
        if disableFiltering:
            magFilter = Texture.FTNearest
        else:
            magFilter = Texture.FTLinear
        for tex in self.__fontTextures:
            tex.setMagfilter(magFilter)

        return

    def export(self, forceExport):
        if len(self.__fontData) == 1:
            params = list(list(self.__fontData.items())[0])
            params.append('MakeFont')
            export = ExportProperty(*params)
            self.addExportStep(export)
            self.addExportStep(export.generatePostEgg2Bam())
            self.__fonts.append(self.getExportStep(-1).outputFilename)
            Resource.export(self, forceExport)
        elif len(self.__fontData) > 1:
            logging.error('%s does not support multi-part models', self.__class__.__name__)
            raise ValueError
        return

    def setName(self, name):
        self.__name = name
        return

    def getName(self):
        return self.__name

    def _load(self, forceExport):
        result = False
        if Resource._load(self, forceExport):
            if len(self.__fonts) > 0:
                filename = self.__fonts[0] + '.bam'
                try:
                    model = loader.loadModel(filename)
                    if model:
                        self.__fontTextures = list(set(getModelTextureObjects(model)))
                    self.__textFont = loader.loadFont(filename)
                except IOError:
                    self.__fontTextures = []
                    self.__textFont = None

                if self.disableFiltering:
                    self.disableTextureFiltering(self.disableFiltering)
                if not self.__textFont:
                    logging.error("%s.load: could not find '%s' declared in %s", self.__class__.__name__, self.__fonts[0], self.path)
                elif self.__lineHeight is not None:
                    self.__textFont.setLineHeight(self.__lineHeight)
                result = True
            else:
                logging.warning('%s.load: no data available to load declared in %s', self.__class__.__name__, self.path)
        return result

    def _unload(self):
        if self.loaded:
            if len(self.__fonts):
                logging.warning("Unload Font not yet implemented. Tried to unload: '%s'", self.__fonts[0])
            return True
        return False


# return  # was bare module-level return

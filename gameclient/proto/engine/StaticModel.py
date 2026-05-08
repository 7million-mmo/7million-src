# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\StaticModel.pyo
# Compiled at: 2009-12-01 03:22:48
import logging
from panda3d.core import ModelNode, NodePath, Texture, TextureAttrib, TextureStage, DepthWriteAttrib, TransparencyAttrib, ColorAttrib
from proto.framework.ResourceManager import ResourceManager
from proto.framework.Resource import ExportProperty
from proto.framework.fileUtilities import pathExists
from proto.engine.Model import Model
from proto.engine.utilities import getAllGeomNodes

class StaticModel(Model, NodePath):

    def __init__(self, configPath, forceExport=False, loadImmediate=True):
        self.__optimizeGeometries = True
        self.__generateTxo = False
        self.__generateMipmaps = False
        self.__overrideTexture = None
        self.__overrideTextureName = None
        self._models = []
        self.__modelData = {}
        NodePath.__init__(self, '')
        Model.__init__(self, configPath, forceExport, loadImmediate)
        return

    def destroy(self):
        self.removeNode()
        return

    def loadModelData(self, data):
        self.__modelData = data
        return

    def setOptimizeGeometries(self, optimizeGeometries):
        self.__optimizeGeometries = optimizeGeometries
        return

    def getOptimizeGeometries(self):
        return self.__optimizeGeometries

    def setGenerateTxo(self, generateTxo):
        self.__generateTxo = generateTxo
        return

    def getGenerateTxo(self, generateTxo):
        return self.__generateTxo

    def setGenerateMipmaps(self, generateMipmaps):
        self.__generateMipmaps = generateMipmaps
        return

    def getGenerateMipmaps(self):
        return self.__generateMipmaps

    def setOverrideTexture(self, overrideTexture):
        self.__overrideTexture = overrideTexture
        return

    def getOverrideTexture(self):
        return self.__overrideTexture

    def _generateTextureOptions(self):
        egg2BamOptions = {}
        if self.__generateTxo:
            egg2BamOptions['-txo'] = ''
        if self.__generateMipmaps:
            egg2BamOptions['-mipmap'] = ''
        return egg2BamOptions

    def export(self, forceExport):
        self._models = []
        textureOptions = self._generateTextureOptions()
        for (part, value) in list(self.__modelData.items()):
            export = ExportProperty(part, value, 'Export')
            export.options['-keep-uvs'] = ''
            self.addExportStep(export)
            self.extendExportSteps(export.generatePostEgg2BamPz(textureOptions))
            self._models.append(self.getExportStep(-1).outputFilename)

        Model.export(self, forceExport)
        return

    def _load(self, forceExport):
        if self.loaded:
            return False
        if Model._load(self, forceExport):
            if len(self._models) > 0:
                for modelName in self._models:
                    model = self._loadModel(modelName, loaderOptions=ResourceManager.getSingleton().getLoaderOptions())
                    if model:
                        if not self.__optimizeGeometries:
                            model.reparentTo(self)
                        else:
                            model.getChildren().reparentTo(self)
                    else:
                        logging.error("%s.load: could not find '%s'", self.__class__.__name__, self._models[0])

                if self.__optimizeGeometries:
                    self.flattenStrong()
                if self.__overrideTexture:
                    self.doOverrideTexture(self.__overrideTexture)
                self.fixupRenderState()
                return True
            else:
                logging.warning('%s.load: no data available to load (from configPath: %s)', self.__class__.__name__, self.path)
        return False

    def doOverrideTexture(self, textureName):
        try:
            texture = loader.loadTexture(textureName)
            if texture:
                texture.setMagfilter(Texture.FTLinear)
                texture.setMinfilter(Texture.FTLinearMipmapLinear)
                for geomNode in getAllGeomNodes(self):
                    for i in range(geomNode.getNumGeoms()):
                        state = geomNode.getGeomState(i)
                        geomNode.setGeomState(i, state.addAttrib(TextureAttrib.make(texture)))

            else:
                logging.warning("%s.load: texture '%s' not available", self.__class__.__name__, self.__overrideTexture)
        except IOError:
            logging.warning("%s.load: texture '%s' not available", self.__class__.__name__, self.__overrideTexture)

        return

    def _loadModel(self, modelName, **args):
        model = None
        try:
            if pathExists(modelName + '.bam.pz'):
                model = loader.loadModel((modelName + '.bam.pz'), **args)
            elif pathExists(modelName + '.bam'):
                model = loader.loadModel((modelName + '.bam'), **args)
            elif pathExists(modelName + '.egg'):
                model = loader.loadModel((modelName + '.egg'), **args)
        except IOError:
            pass

        return model

    def _unload(self):
        if self.loaded:
            for i in range(self.getNumChildren() - 1, -1, -1):
                self.getChild(i).removeNode()

            for modelName in self._models:
                if pathExists(modelName + '.bam.pz'):
                    loader.unloadModel(modelName + '.bam.pz')
                elif pathExists(modelName + '.bam'):
                    loader.unloadModel(modelName + '.bam')
                elif pathExists(modelName + '.egg'):
                    loader.unloadModel(self._models[0] + '.egg')

            return Model._unload(self)
        return False


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\StreamableStaticModel.pyo
# Compiled at: 2009-12-01 03:22:48
import os, logging
from panda3d.core import ModelNode, NodePath, Texture, TextureAttrib
from proto.engine.Model import Model
from proto.engine.StaticModel import StaticModel
from proto.framework.ResourceManager import ResourceManager

class StreamableStaticModel(StaticModel):

    def __init__(self, configPath, forceExport=False):
        self.__numModelsToLoad = 0
        self.__loadFinishCb = None
        self.nodeRemoved = False
        StaticModel.__init__(self, configPath, forceExport, False)
        return

    def _load(self, forceExport, asyncCallback):
        if self.loaded:
            return False
        if self.__numModelsToLoad == 0:
            self.__loadFinishCb = asyncCallback
            if len(self._models) > 0:
                for modelName in self._models:
                    logging.debug("%s - requesting model '%s'", self.__class__.__name__, modelName)
                    request = self._loadModel(modelName, loaderOptions=ResourceManager.getSingleton().getLoaderOptions(), callback=self.__asyncLoadFinished)
                    if request:
                        self.__numModelsToLoad += 1
                    else:
                        logging.error("%s.load: could not find '%s'", self.__class__.__name__, self._models[0])

            if self.__numModelsToLoad == 0:
                self.__modelsLoadFinished()
            return True
        return False

    def removeNode(self):
        self.nodeRemoved = True
        self.__loadFinishCb = None
        self._unload()
        StaticModel.removeNode(self)
        return

    def preLoad(self, forceExport):
        return StaticModel._load(self, forceExport)

    def __asyncLoadFinished(self, model):
        if model and not self.nodeRemoved:
            model.reparentTo(self)
        self.__numModelsToLoad -= 1
        self.__modelsLoadFinished()
        return

    def __modelsLoadFinished(self):
        if self.__numModelsToLoad == 0 and not self.nodeRemoved:
            if self.getOverrideTexture():
                logging.warning("%s.load: overrideTexture is set for '%s' which does force a sync load of the texture.", self.__class__.__name__, self.path)
                self.doOverrideTexture(self.getOverrideTexture())
            if not self.getDisableSettingRenderState():
                self.fixupRenderState()
            self.loaded = True
            if self.__loadFinishCb:
                self.__loadFinishCb()
                self.__loadFinishCb = None
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\StreamableWorld.pyo
# Compiled at: 2009-12-01 03:22:48
import logging
from panda3d.core import NodePath, Point3, Vec4, TransparencyAttrib
from direct.interval.IntervalGlobal import Sequence, LerpColorScaleInterval, Func
from proto.framework.ProgressCounter import ProgressCounter
from proto.engine.World import World
from proto.engine.StreamableStaticModel import StreamableStaticModel

class StreamableWorld(World):
    STATE_UNLOADED = 0
    STATE_LOADING = 1
    STATE_LOADING_CANCEL = 2
    STATE_ACTIVATING = 3
    STATE_DEACTIVATING = 4
    STATE_ACTIVATED = 5

    def __init__(self, finishCallback=None):
        World.__init__(self)
        self.__interval = None
        self.__state = StreamableWorld.STATE_UNLOADED
        self.__finishCallback = finishCallback
        self.__fadingDuration = 2
        self.__numModelsToLoad = 0
        self.hide()
        return

    def loadNeighbor(self, fh, progressController=ProgressCounter()):
        self.query(fh, self._createLayer, self._createEntityNeighbor, progressController)
        return

    def isUnloaded(self):
        return self.__state == StreamableWorld.STATE_UNLOADED

    def isLoading(self):
        return self.__state == StreamableWorld.STATE_LOADING

    def isReady(self):
        return self.__state == StreamableWorld.STATE_DEACTIVATING or self.__state == StreamableWorld.STATE_LOADING_CANCEL

    def isActive(self):
        return self.__state == StreamableWorld.STATE_ACTIVATED or self.__state == StreamableWorld.STATE_ACTIVATING

    def preload(self):
        entities = self.getAllEntities()
        for entity in entities:
            model = entity.getModel()
            if model and isinstance(model, StreamableStaticModel) and not model.loaded:
                model.preLoad(False)

        self.__state = StreamableWorld.STATE_ACTIVATED
        self.__fixupEntities()
        self.__fadeInFinished()
        self.show()
        return

    def __stopInterval(self):
        if self.__interval:
            self.__interval.finish()
            self.__interval = None
        return

    def _createEntity(self, entityProxy, lineNr):
        if entityProxy.modelClsName == 'StaticModel':
            entityProxy.modelClsName = 'StreamableStaticModel'
        return World._createEntity(self, entityProxy, lineNr)

    def _createEntityNeighbor(self, entityProxy, lineNr):
        entityProxy.modelClsName = 'StreamableStaticModel'
        return World._createEntity(self, entityProxy, lineNr)

    def __fadeIn(self, fromVal=0):
        self.__stopInterval()
        self.setTransparency(TransparencyAttrib.MAlpha)
        self.setColorScale(Vec4(1, 1, 1, fromVal))
        self.show()
        duration = self.__fadingDuration - fromVal * self.__fadingDuration
        self.__interval = Sequence(LerpColorScaleInterval(self, duration, Vec4(1, 1, 1, 1), Vec4(1, 1, 1, fromVal)), Func(self.__fadeInFinished))
        self.__interval.start()
        return

    def __fadeInFinished(self):
        self.clearTransparency()
        self.clearColorScale()
        if self.__state == StreamableWorld.STATE_ACTIVATING:
            self.__state = StreamableWorld.STATE_ACTIVATED
        return

    def __fadeOut(self, fromVal=1):
        self.__stopInterval()
        self.setTransparency(TransparencyAttrib.MAlpha)
        self.setColorScale(Vec4(1, 1, 1, fromVal))
        duration = self.__fadingDuration - (1 - fromVal) * self.__fadingDuration
        self.__interval = Sequence(LerpColorScaleInterval(self, duration, Vec4(1, 1, 1, 0), Vec4(1, 1, 1, fromVal)), Func(self.__fadeOutFinished))
        self.__interval.start()
        return

    def __fadeOutFinished(self):
        self.hide()
        self.clearTransparency()
        self.clearColorScale()
        if self.__state == StreamableWorld.STATE_DEACTIVATING:
            self.__unloadModels()
            self.__state = StreamableWorld.STATE_UNLOADED
        return

    def __loadModels(self):
        self.hide()
        entities = self.getAllEntities()
        self.__numModelsToLoad = 0
        for entity in entities:
            model = entity.getModel()
            if model and isinstance(model, StreamableStaticModel) and not model.loaded:
                if model._load(False, self.__modelLoadFinishCb):
                    self.__numModelsToLoad += 1

        if self.__numModelsToLoad == 0:
            self.__loadingFinishCb()
        return

    def __modelLoadFinishCb(self):
        self.__numModelsToLoad -= 1
        if self.__numModelsToLoad == 0:
            self.__loadingFinishCb()
        return

    def __loadingFinishCb(self):
        if self.__state == StreamableWorld.STATE_LOADING_CANCEL:
            self.__unloadModels()
            self.__state = StreamableWorld.STATE_UNLOADED
        elif self.__state == StreamableWorld.STATE_LOADING:
            self.__state = StreamableWorld.STATE_ACTIVATING
            self.__fixupEntities()
            self.__fadeIn()
            if self.__finishCallback:
                self.__finishCallback(self)
        return

    def __unloadModels(self):
        entities = self.getAllEntities()
        numUnloadedModels = 0
        for entity in entities:
            if hasattr(entity, 'beforeModelUnload'):
                entity.beforeModelUnload()
            model = entity.getModel()
            if model:
                if isinstance(model, StreamableStaticModel) and model.loaded:
                    ret = model._unload()
                    ret or logging.warning("could not unload model '%s'", model.path)
                else:
                    numUnloadedModels += 1

        return

    def streamIn(self):
        if self.__state == StreamableWorld.STATE_UNLOADED:
            self.__state = StreamableWorld.STATE_LOADING
            self.__loadModels()
        elif self.__state == StreamableWorld.STATE_LOADING_CANCEL:
            self.__state = StreamableWorld.STATE_LOADING
        elif self.__state == StreamableWorld.STATE_DEACTIVATING:
            self.__state = StreamableWorld.STATE_ACTIVATING
            startColor = self.getColorScale()
            self.__fadeIn(startColor[3])
        return

    def streamOut(self):
        if self.__state == StreamableWorld.STATE_ACTIVATED or self.__state == StreamableWorld.STATE_ACTIVATING:
            self.__state = StreamableWorld.STATE_DEACTIVATING
            startColor = self.getColorScale()
            self.__fadeOut(startColor[3])
        elif self.__state == StreamableWorld.STATE_LOADING:
            self.__state = StreamableWorld.STATE_LOADING_CANCEL
        return

    def clear(self):
        self.__state = StreamableWorld.STATE_UNLOADED
        self.__stopInterval()
        self.__unloadModels()
        World.clear(self)
        return

    def unloadimmediate(self):
        if self.__state == StreamableWorld.STATE_LOADING:
            self.__state = StreamableWorld.STATE_LOADING_CANCEL
        elif self.__state != StreamableWorld.STATE_UNLOADED:
            self.__unloadModels()
            self.setColorScale(Vec4(1, 1, 1, 0))
            self.__state = StreamableWorld.STATE_UNLOADED
        return

    def __fixupEntities(self):
        for entity in self.getAllEntities():
            if hasattr(entity, 'afterModelLoaded'):
                entity.afterModelLoaded()

        return


# return  # was bare module-level return

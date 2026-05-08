# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\AnimatedModel.pyo
# Compiled at: 2009-12-01 03:22:48
import logging, copy
from panda3d.core import NodePath
from direct.actor.Actor import Actor
from proto.framework.Resource import ExportProperty
from proto.framework.ResourceManager import ResourceManager
from proto.framework.fileUtilities import pathExists
from proto.engine.Model import Model

class AnimatedModel(Model, Actor):

    def __init__(self, configPath, forceExport=False, haveAnimInNode=True):
        Actor.__init__(self)
        self.__haveAnimInNode = haveAnimInNode
        self.__optimizeGeometries = True
        self.__optimizeAnimations = False
        self.__generateTxo = False
        self.__generateMipmaps = False
        self.__includeAnimation = False
        self.__models = []
        self.__modelData = {}
        self.__loadOnDemand = False
        self.__animations = []
        self.__actions = {}
        self.__emotes = {}
        self.__animationData = {}
        Model.__init__(self, configPath, forceExport)
        resourceManager = ResourceManager.getSingleton()
        if resourceManager:
            self.modelLoaderOptions.setFlags(self.modelLoaderOptions.getFlags() | resourceManager.getLoaderOptions().getFlags())
        return

    def destroy(self):
        self.cleanup()
        self.removeNode()
        return

    def NPcopyTo(self, destination, sort=0):
        return NodePath.copyTo(self, destination, sort)

    def makeCopyTo(self, destination, callback=None, extraArgs=[], taskChainName=None):
        destination.copyActor(other=self, overwrite=False)
        destination.__optimizeGeometries = self.__optimizeGeometries
        destination.__optimizeAnimations = self.__optimizeAnimations
        destination.__generateTxo = self.__generateTxo
        destination.__generateMipmaps = self.__generateMipmaps
        destination.__includeAnimation = self.__includeAnimation
        destination.__models = copy.copy(self.__models)
        destination.__modelData = copy.copy(self.__modelData)
        destination.__loadOnDemand = self.__loadOnDemand
        destination.__animations = copy.copy(self.__animations)
        destination.__actions = copy.copy(self.__actions)
        destination.__emotes = copy.copy(self.__emotes)
        destination.__animationData = copy.copy(self.__animationData)
        destination.path = self.path
        destination.section = self.section
        if callback is not None:
            try:
                callback(*(list(extraArgs) + [destination]))
            except Exception:
                logging.exception('AnimatedModel.makeCopyTo callback failed')
        return

    def loadModelData(self, data):
        self.__modelData = data
        return

    def loadAnimationData(self, data):
        self.__animationData = data
        return

    def loadActionData(self, data):
        self.__actions = data
        return

    def loadEmoteData(self, data):
        self.__emotes = data
        return

    def getActions(self):
        return list(self.__actions.keys())

    def getEmotes(self):
        return list(self.__emotes.keys())

    def setLoadOnDemand(self, loadOnDemand):
        self.__loadOnDemand = loadOnDemand
        return

    def setOptimizeGeometries(self, optimizeGeometries):
        self.__optimizeGeometries = optimizeGeometries
        return

    def getOptimizeGeometries(self):
        return self.__optimizeGeometries

    def setOptimizeAnimations(self, optimizeAnimations):
        self.__optimizeAnimations = optimizeAnimations
        return

    def getOptimizeAnimations(self):
        return self.__optimizeAnimations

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

    def setIncludeAnimation(self, includeAnimation):
        self.__includeAnimation = includeAnimation
        return

    def getIncludeAnimation(self):
        return self.__includeAnimation

    def _generateTextureOptions(self):
        egg2BamOptions = {}
        if self.__generateTxo:
            egg2BamOptions['-txo'] = ''
        if self.__generateMipmaps:
            egg2BamOptions['-mipmap'] = ''
        return egg2BamOptions

    def export(self, forceExport):
        textureOptions = self._generateTextureOptions()
        for (part, value) in list(self.__modelData.items()):
            export = ExportProperty(part, value, 'Export')
            if self.__includeAnimation:
                export.options['-a'] = 'both'
                export.options['-cn'] = 'idle'
            else:
                export.options['-a'] = 'model'
            export.options['-keep-uvs'] = ''
            self.addExportStep(export)
            previousStep = export
            if not self.__optimizeGeometries:
                optimize = ExportProperty()
                optimize.inputFilename = previousStep.outputFilename
                optimize.outputFilename = optimize.inputFilename
                optimize.options['-flag'] = '"*"'
                optimize.options['-keepall'] = ''
                optimize.converter = 'OptChar'
                self.addExportStep(optimize)
                previousStep = optimize
            if self.__optimizeAnimations:
                logging.warning('AnimatedModel.__buildExportSteps: optimizing animations is not implemented')
            self.extendExportSteps(export.generatePostEgg2BamPz(textureOptions))
            self.__models.append(self.getExportStep(-1).outputFilename)

        for (part, value) in list(self.__animationData.items()):
            export = ExportProperty(part, value, 'Export')
            export.options['-a'] = 'chan'
            self.addExportStep(export)
            self.extendExportSteps(export.generatePostEgg2BamPz())
            self.__animations.append(self.getExportStep(-1).outputFilename)

        Model.export(self, forceExport)
        return

    def _loadModel(self, modelName):
        try:
            if pathExists(modelName + '.bam.pz'):
                self.loadModel(modelName + '.bam.pz')
            elif pathExists(modelName + '.bam'):
                self.loadModel(modelName + '.bam')
            elif pathExists(modelName + '.egg'):
                self.loadModel(modelName + '.egg')
            else:
                logging.warning("AnimatedModel._load: no part file present on disk/VFS for '%s'", modelName + '.bam.pz')
        except Exception:
            logging.exception("AnimatedModel._load: loadModel raised for '%s'", modelName + '.bam.pz')

        return

    def _load(self, forceExport):
        if Model._load(self, forceExport):
            for part in self.__models:
                self._loadModel(part)

            animationDict = {}
            for (actionName, actionFile) in list(self.__actions.items()) + list(self.__emotes.items()):
                found = False
                for animationName in self.__animations:
                    if actionFile == animationName:
                        suffix = None
                        if pathExists(actionFile + '.bam.pz'):
                            suffix = '.bam.pz'
                        elif pathExists(actionFile + '.bam'):
                            suffix = '.bam'
                        elif pathExists(actionFile + '.egg'):
                            suffix = '.egg'
                        if suffix:
                            animationDict[actionName] = actionFile + suffix
                            found = True

                if not found:
                    logging.warning("AnimatedModel._load: missing animation file '%s' for action '%s'- ignoring action", actionFile, actionName)

            self.loadAnims(animationDict)
            if not self.__loadOnDemand:
                try:
                    for animation in animationDict:
                        self.bindAnim(animation)

                except KeyError as k:
                    logging.warning('AnimatedModel._load: could not bind animations, because a part is missing: %s', k)

            self.fixupRenderState()
            return True
        return False

    def _unload(self):
        if Model._unload(self):
            children = self.getGeomNode().getChildren()
            children.detach()
            for part in self.__models:
                self.removePart(part)
                loader.unloadModel(part + '.bam.pz')

            self.unloadAnims(self.__actions)
            self.unloadAnims(self.__emotes)
            return True
        return False


# return  # was bare module-level return

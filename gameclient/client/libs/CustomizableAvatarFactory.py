# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\CustomizableAvatarFactory.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.Singleton import Singleton
from proto.framework.Configurable import Configurable
from proto.game.Avatar import Avatar
from proto.engine.Clothing import ClothingRegistry
from proto.engine.Customizable import Customizable
from proto.engine.SoundSource import SoundSource
from client.libs.CustomizableAvatar import CustomizableAvatar, CustomizableAvatarNew, ConfigureModelLoader

def _checkDict(dict):
    if type(dict) != type({}):
        logging.warning('Expected a dictonary to configure the CustomizableAvatarFactory but got a %s instead', str(type(dict)))
        return False
    return True


class CustomizableAvatarFactory(Configurable, Singleton):

    class CA(ConfigureModelLoader, Avatar, Customizable, SoundSource):

        def __init__(self, configPath):
            self.soundStepTimes = {}
            self.numStepsToIgnore = 1
            self.doSounds = False
            Avatar.__init__(self, configPath)
            Customizable.__init__(self, self.modelPath)
            return

        def makeCopyTo(self, destination, copyControllerChain=True, callback=None, extraArgs=[], taskChainName=None):
            destination.regions = self.regions
            destination.modelType = self.modelType
            Avatar.makeCopyTo(self, destination, copyControllerChain=copyControllerChain, callback=callback, extraArgs=extraArgs, taskChainName=taskChainName)
            return

        def setNumStepsToIgnore(self, *args):
            return

    def __init__(self, configPath):
        self.characterTypesDict = {}
        self.billboardTypesDict = {}
        self.controllerTypesDict = {}
        self.characterPrototypesDict = {}
        Singleton.__init__(self)
        logging.info('Loading clothing information...')
        ClothingRegistry.instantiateSingleton('data/config/clothes.ini')
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def loadCharacterTypesData(self, dict):
        if _checkDict(dict):
            self.characterTypesDict = dict
            for (characterType, configPath) in self.characterTypesDict.items():
                avatar = CustomizableAvatarFactory.CA(configPath)
                if not avatar.isEmpty():
                    self.characterPrototypesDict[characterType] = avatar

        return

    def loadBillboardTypesData(self, dict):
        if _checkDict(dict):
            self.billboardTypesDict = dict
        return

    def loadBillboardHeightsData(self, dict):
        if _checkDict(dict):
            self.billboardHeightsDict = dict
        return

    def loadControllerTypesData(self, dict):
        if _checkDict(dict):
            self.controllerTypesDict = dict
        return

    def create(self, characterType, characterClass, nodePathToControl=None):
        avatar = None
        if characterType in self.characterTypesDict and characterType in self.billboardHeightsDict and characterClass in self.controllerTypesDict:
            avatar = CustomizableAvatar(self.characterTypesDict[characterType], self.controllerTypesDict[characterClass], self.billboardTypesDict.get(characterClass, None), self.billboardHeightsDict[characterType], nodePathToControl)
        else:
            logging.warning('Could not create character with type %s and class %s, because either the type or the class is unknown', characterType, characterClass)
        return avatar

    def createNew(self, characterType, characterClass, nodePathToControl, dressSet, callback):
        avatar = None
        self.nodePathToControl = nodePathToControl
        if characterType in self.characterPrototypesDict and characterType in self.billboardHeightsDict and characterClass in self.controllerTypesDict:
            avatar = CustomizableAvatarNew(self.characterPrototypesDict[characterType], self.controllerTypesDict[characterClass], self.billboardTypesDict.get(characterClass, None), self.billboardHeightsDict[characterType], callback, nodePathToControl, dressSet)
        else:
            logging.warning('Could not create character with type %s and class %s, because either the type or the class is unknown', characterType, characterClass)
        return avatar

    def creationComplete(self, avatar):
        avatar.reparentTo(self.nodePathToControl)
        avatar.activate()
        return


# return  # was bare module-level return

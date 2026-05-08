# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\MiniGames.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.pcast import cast
from proto.framework.Singleton import Singleton
from proto.framework.ClassRegistry import ClassRegistry
from proto.framework.Configurable import Configurable
from proto.framework.TextCatalog import TextCatalog
from client.libs.network.Protocol import migameStringToCode, messageStringToId
from client.libs.network.Protocol import codeCrackerInfoScreenMsg, lockCrackerInfoScreenMsg, securityHackerInfoScreenMsg, interfaceHackerInfoScreenMsg, electricityInfoScreenMsg
from client.libs.network.Protocol import MC_CodeCracker, MC_SecurityHacker, MC_LockCracker, MC_InterfaceHacker, MC_Electricity
from client.libs.network.Handler import Handler
from client.libs.minigames.core.ScrollingGameText import ScrollingGameTextManager
from client.libs.utilities import firstCharacterToLowercase

class MiniGames(dict, Singleton, Configurable):

    def __init__(self, configPath):
        dict.__init__(self)
        self.scrollingGameTextManagerConfig = None
        self.scrollingGameTextManager = None
        self.minigamesOrder = None
        self.minigamesParams = None
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def destroy(self):
        if self.scrollingGameTextManager:
            self.scrollingGameTextManager.finishAllPendingIntervals()
        for minigame in self.values():
            minigame.destroy()

        for key in list(self.keys()):
            del self[key]

        return

    def initializeMinigames(self, messageDispatcher, miniGameUnitFrame):
        if self.scrollingGameTextManager is None and self.scrollingGameTextManagerConfig is not None:
            self.scrollingGameTextManager = ScrollingGameTextManager(self.scrollingGameTextManagerConfig)
        cr = ClassRegistry.getSingleton()
        if cr:
            for minigameType in list(self.minigamesParams.keys()):
                (minigameDirectory, minigameClassName, infoMsg) = self.minigamesParams[minigameType]
                minigameClass = cr.getClass(minigameClassName)
                if minigameClass:
                    self[minigameType] = minigameClass('data/config/minigames/' + minigameDirectory + '/Main.ini', messageDispatcher, self.scrollingGameTextManager, miniGameUnitFrame)
                    messageDispatcher.registerHandler(infoMsg, Handler(self[minigameType].infoScreenMsgHandler), allowMultipleHandlers=True)
                else:
                    logging.error('class %s not registered in classregistry.', minigameClassName)

        return

    def getMinigamesOrder(self):
        return self.minigamesOrder

    def getMinigamesInfoMsgs(self):
        return [minigameType for minigameType in list(self.minigamesParams.keys())]

    def getMinigameName(self, minigameType):
        minigameParam = self.minigamesParams.get(minigameType, None)
        if minigameParam:
            return minigameParam[0]
        return

    def getMinigameLocalizedName(self, minigameType):
        miniGameLocalizedNameId = self.getMinigameLocalizedNameId(minigameType)
        localizedName = TextCatalog.getClienttext(miniGameLocalizedNameId)
        if localizedName:
            return localizedName
        return

    def getAllMinigameLocalizedNames(self):
        names = {}
        for minigameId in self.getMinigamesOrder():
            names[minigameId] = self.getMinigameLocalizedName(minigameId)

        return names

    def getMinigameLocalizedNameId(self, minigameType):
        minigameName = self.getMinigameName(minigameType)
        if minigameName:
            miniGameLocalizedNameId = firstCharacterToLowercase(minigameName + 'Name')
            if miniGameLocalizedNameId:
                return miniGameLocalizedNameId
        return

    def isAMinigameActivated(self):
        for mgInstance in list(self.values()):
            if mgInstance.isActivated():
                return True

        return False

    def setScrollingGameTextManager(self, config):
        self.scrollingGameTextManagerConfig = config
        return

    def setMinigamesOrder(self, *minigamesOrderStringList):
        self.minigamesOrder = []
        for minigameString in minigamesOrderStringList:
            minigameCode = migameStringToCode.get(minigameString, None)
            if minigameCode is not None:
                self.minigamesOrder.append(minigameCode)

        return

    def loadMiniGamesData(self, data):
        self.minigamesParams = {}
        for minigameString in list(data.keys()):
            minigameCode = migameStringToCode.get(minigameString, None)
            if minigameCode is not None:
                minigameParamList = data[minigameString]
                minigameConfigDirectory = minigameParamList[0]
                minigameClassname = minigameParamList[1]
                minigameInfoMsgName = minigameParamList[2]
                minigameInfoMsg = messageStringToId.get(minigameInfoMsgName, None)
                self.minigamesParams[minigameCode] = (minigameConfigDirectory, minigameClassname, minigameInfoMsg)

        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gameobjects\Container.pyo
# Compiled at: 2009-12-01 03:22:34
import logging
from proto.framework.TextCatalog import TextCatalog
from client.libs.network.Protocol import AC_OpenLootContainer
from client.libs.ContainerMessageHandler import ContainerMessageHandler
from client.libs.gameobjects.GameObject import GameObject
from client.libs.gameobjects.Protection import Protection
from client.libs.gameobjects.StateMixin import StateMixin
from client.libs.gameobjects.ParticleMixin import ParticleMixin

class Container(GameObject, Protection, StateMixin, ParticleMixin):
    GS_LOCKED = 0
    GS_OPEN = 1
    GS_INACTIVE = 2

    def __init__(self, configPath):
        self.__openTime = 3
        self.__minMoney = 0
        self.__maxMoney = 0
        self.__keyItems = []
        self.__gameState = Container.GS_LOCKED
        self.__questTemplate = None
        ParticleMixin.__init__(self)
        Protection.__init__(self)
        GameObject.__init__(self, configPath)
        StateMixin.__init__(self, changePicking=True)
        self.setCursorOnMouseOver('loot')
        self.setCursorOnMouseOverDisabled('loot_disabled')
        self.setActionCode(AC_OpenLootContainer)
        self.__typeName = ''
        if self.getTypeNameTextId():
            self.__typeName = TextCatalog.getClienttext(self.getTypeNameTextId())
        return

    def destroy(self):
        ParticleMixin.destroy(self)
        GameObject.destroy(self)
        return

    def updateNotification(self, receivedTime, status, questRelevance, protectors, keyItemIDs):
        if status in [Container.GS_LOCKED, Container.GS_OPEN, Container.GS_INACTIVE]:
            self.__gameState = status
        self.__keyItems = [keyItem for (keyItem,) in keyItemIDs]
        self.setQuestRelevance(questRelevance)
        self.setProtectors(protectors)
        self.updateState(self.__gameState != Container.GS_INACTIVE)
        self.updateParticles()
        return

    def updateState(self, on):
        StateMixin.updateState(self, on)
        if self.isProtected():
            self.setCursorOnMouseOver('loot_stop')
        else:
            self.setCursorOnMouseOver('loot')
        return

    def setProtectors(self, protectors):
        Protection.setProtectors(self, protectors)
        self.updateState(self.__gameState != Container.GS_INACTIVE)
        return

    def onObjectAction(self):
        containerMessageHandler = ContainerMessageHandler.getSingleton()
        if containerMessageHandler:
            if containerMessageHandler.openLootContainer(self.getObjectID(), id(self)):
                GameObject.onObjectAction(self)
        else:
            logging.debug('Container.onObjectAction: ContainerMessageHandler is not instantiated.')
        return

    def getKeyItems(self):
        return self.__keyItems

    def __getPlayingInformation(self):
        if self.__gameState == Container.GS_LOCKED and not self.isProtected():
            info = '\n' + TextCatalog.getClienttext('tooltipClickUnlock')
        else:
            info = '\n' + TextCatalog.getClienttext('tooltipClickOpen')
        return info

    def getTooltipText(self):
        return self.getDescription() + '\n' + self.__typeName + self.__getPlayingInformation() + self.getProtectorsProtecteesExtraLineBreak() + self.getProtectorsText()

    def getTooltipBorderColor(self):
        colorName = Protection.getTooltipBorderColor(self)
        if not self.isProtected():
            if self.__gameState == self.GS_LOCKED:
                colorName = self.getColorFromCode('containerLocked')
            elif self.__gameState == self.GS_OPEN:
                colorName = self.getColorFromCode('gameObjectUnlocked')
        return colorName

    def getOpenTime(self):
        return self.__openTime

    def setOpenTime(self, openTime):
        self.__openTime = openTime
        return

    def getMinMoney(self):
        return self.__minMoney

    def setMinMoney(self, minMoney):
        self.__minMoney = minMoney
        return

    def getMaxMoney(self):
        return self.__maxMoney

    def setMaxMoney(self, maxMoney):
        self.__maxMoney = maxMoney
        return

    def getQuestTemplate(self):
        return self.__questTemplate

    def setQuestTemplate(self, questTemplate):
        self.__questTemplate = questTemplate
        return

    def seralizeConfiguration(self):
        data = GameObject.seralizeConfiguration(self)
        data['openTime'] = self.getOpenTime()
        data['minMoney'] = self.getMinMoney()
        data['maxMoney'] = self.getMaxMoney()
        data['questTemplate'] = self.getQuestTemplate()
        return data

    def setGameState(self, gameState):
        self.__gameState = gameState
        return

    def getGameState(self):
        return self.__gameState


# return  # was bare module-level return

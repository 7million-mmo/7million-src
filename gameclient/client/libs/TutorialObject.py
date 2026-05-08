# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\TutorialObject.pyo
# Compiled at: 2009-12-01 03:22:38
from proto.framework.pcast import cast
from proto.engine.Entity import Entity
from proto.engine.AnimatedModel import AnimatedModel
from client.libs.TutorialManager import TutorialManager
from functools import reduce

class TutorialObject(Entity):

    def __init__(self, configPath):
        self.__textId = 0
        self.__deactivationRadius = 5
        self.__activationRadius = 3
        self.__conditions = {}
        self.__conditionStates = {}
        self.__wasActivated = False
        self.__wasClicked = False
        self.__autoShow = False
        Entity.__init__(self, configPath)
        return

    def destroy(self):
        tutorialManager = TutorialManager.getSingleton()
        if tutorialManager:
            tutorialManager.unregisterTutorialObject(self)
        Entity.destroy(self)
        return

    def setModel(self, modelTemplate):
        return

    def setConfiguration(self, data):
        Entity.setConfiguration(self, data)
        tutorialManager = TutorialManager.getSingleton()
        if tutorialManager:
            tutorialManager.registerTutorialObject(self)
        return

    def seralizeConfiguration(self):
        data = Entity.seralizeConfiguration(self)
        data['textId'] = self.getTextId()
        data['autoShow'] = self.getAutoShow()
        data['activationRadius'] = self.getActivationRadius()
        data['deactivationRadius'] = self.getDeactivationRadius()
        data['conditions'] = self.getConditions()
        return data

    def isInActivationRadius(self, nodePath):
        return (self.getPos() - nodePath.getPos()).lengthSquared() < self.__activationRadius * self.__activationRadius

    def isInDeactivationRadius(self, nodePath):
        return (self.getPos() - nodePath.getPos()).lengthSquared() < self.__deactivationRadius * self.__deactivationRadius

    def areAllConditionsMet(self):
        return reduce(bool.__and__, list(self.__conditionStates.values()), True)

    def updateCondition(self, event, param):
        self.__conditionStates[(event, param)] = True
        return

    def clearConditions(self):
        for key in list(self.__conditionStates.keys()):
            self.__conditionStates[key] = False

        return

    def setWasActivated(self, param):
        self.__wasActivated = param
        return

    def getWasActivated(self):
        return self.__wasActivated

    def setWasClicked(self, param):
        self.__wasClicked = param
        return

    def getWasClicked(self):
        return self.__wasClicked

    def getTextId(self):
        return self.__textId

    def setDeactivationRadius(self, value):
        self.__deactivationRadius = value
        return

    def getDeactivationRadius(self):
        return self.__deactivationRadius

    def setActivationRadius(self, value):
        self.__activationRadius = value
        return

    def getActivationRadius(self):
        return self.__activationRadius

    def setConditions(self, value):
        items = list(value.items())
        self.__conditionStates = dict(zip(items, [False] * len(items)))
        self.__conditions = value
        return

    def getConditionStates(self):
        return self.__conditionStates

    def getConditions(self):
        return self.__conditions

    def setAutoShow(self, value):
        self.__autoShow = value
        return

    def getAutoShow(self):
        return self.__autoShow

    def setTextId(self, value):
        self.__textId = value
        return

    def getTextId(self):
        return self.__textId


# return  # was bare module-level return

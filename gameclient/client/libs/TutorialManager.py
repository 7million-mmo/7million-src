# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\TutorialManager.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.Singleton import Singleton
from proto.framework.Runnable import Runnable
from proto.framework.Configurable import Configurable
from proto.framework.Service import Service, Command, handle
from proto.framework.ServiceManager import ServiceManager
from proto.framework.pcast import cast
from client.libs.PlayerCharacterRegistry import getOwnPlayer
import client.libs.globalObjects as globalObjects

class TutorialManager(Singleton, Runnable, Service):
    tutorialConditionsListSettingsName = 'tutorialListConditions'

    def __init__(self, visualizer, localSettings):
        self.tutorialObjects = {}
        self.tutorialVisualization = visualizer
        self.oldActiveTutorialObj = None
        Singleton.__init__(self)
        Runnable.__init__(self)
        Service.__init__(self, 'TutorialManager')
        self.events = {}
        self.localSettings = localSettings
        if self.localSettings:
            if 'enableTutorial' in list(self.localSettings.keys()):
                if self.localSettings['enableTutorial']:
                    self.activate()
            if TutorialManager.tutorialConditionsListSettingsName not in list(self.localSettings.keys()):
                self.localSettings[TutorialManager.tutorialConditionsListSettingsName] = []
        self.addCommand(Command('handle events', self.eventHandler))
        return

    def destroy(self):
        self.resetAllTutorialObjects()
        self.deactivate()
        Service.deactivate(self)
        Service.destroy(self)
        self.events = {}
        self.tutorialObjects = {}
        if self.tutorialVisualization is not None:
            self.tutorialVisualization.destroy()
        self.tutorialVisualization = None
        self.oldActiveTutorialObj = None
        self.localSettings = None
        self.removeCommand('handle events')
        return

    def registerTutorialObject(self, tutorialObject):
        self.tutorialObjects[tutorialObject.getTextId()] = tutorialObject
        for (event, param) in list(tutorialObject.getConditionStates().keys()):
            if (event, param) not in self.events:
                self.events[(event, param)] = []
            self.events[(event, param)].append(tutorialObject)
            ServiceManager.getSingleton().registerEvent(event, self.getServiceName(), 'handle events', event)
            if self.tutorialConditionsListSettingsName in list(self.localSettings.keys()):
                if [
                 event, param] in self.localSettings[self.tutorialConditionsListSettingsName]:
                    tutorialObject.updateCondition(event, param)

        if self.tutorialConditionsListSettingsName in list(self.localSettings.keys()):
            for (event, param) in self.localSettings[TutorialManager.tutorialConditionsListSettingsName]:
                if event == 'tutorialSeen' and param == tutorialObject.getTextId():
                    tutorialObject.setWasActivated(True)
                    tutorialObject.setWasClicked(True)

        return

    def unregisterTutorialObject(self, tutorialObject):
        if tutorialObject and tutorialObject.getTextId() in self.tutorialObjects:
            del self.tutorialObjects[tutorialObject.getTextId()]
        return

    def resetAllTutorialObjects(self):
        for tutorialObject in list(self.tutorialObjects.values()):
            if tutorialObject:
                tutorialObject.destroy()

        self.tutorialVisualization.deactivate()
        return

    def eventHandler(self, param, event):
        logging.info('TutorialManager: got event %s, param: %s', event, param)
        tutorialObjects = self.events.get((event, param))
        if TutorialManager.tutorialConditionsListSettingsName in list(self.localSettings.keys()):
            if [
             event, param] not in self.localSettings[TutorialManager.tutorialConditionsListSettingsName]:
                self.localSettings[TutorialManager.tutorialConditionsListSettingsName].append([event, param])
                self.localSettings.write()
        if tutorialObjects is not None:
            for tutorialObj in tutorialObjects:
                tutorialObj.updateCondition(event, param)

        return

    def getTutorialObjects(self):
        return self.tutorialObjects

    def getTutorialObject(self, tutorialTextID):
        return self.tutorialObjects.get(tutorialTextID, None)

    @handle('tutorialmanager-activated')
    def activate(self):
        if self.tutorialObjects is not None:
            for tutorialObj in list(self.tutorialObjects.values()):
                tutorialObj.setWasActivated(False)

        Runnable.activate(self)
        Service.activate(self)
        return

    @handle('tutorialmanager-deactivated')
    def deactivate(self):
        if self.tutorialVisualization is not None and self.tutorialObjects is not None:
            for tutorialObj in list(self.tutorialObjects.values()):
                self.tutorialVisualization.deactivate(tutorialObj)

        Runnable.deactivate(self)
        return

    def resetActivatedTutorials(self):
        self.oldActiveTutorialObj = None
        if self.localSettings:
            self.localSettings[TutorialManager.tutorialConditionsListSettingsName] = []
            self.localSettings.write()
        self.tutorialVisualization.finishInterval()
        self.tutorialVisualization.finishNoticeInterval()
        for tutorialObj in list(self.tutorialObjects.values()):
            tutorialObj.setWasClicked(False)
            tutorialObj.setWasActivated(False)
            tutorialObj.clearConditions()

        return

    def tick(self, dt):
        player = getOwnPlayer()
        if player:
            for tutorialObj in list(self.tutorialObjects.values()):
                if tutorialObj:
                    if not tutorialObj.getWasActivated():
                        if not tutorialObj.getWasClicked() and tutorialObj.areAllConditionsMet() and tutorialObj.isInActivationRadius(player):
                            wasCancelled = self.tutorialVisualization.wasCancelled
                            self.tutorialVisualization.activate(tutorialObj)
                            if self.oldActiveTutorialObj is not None:
                                self.tutorialVisualization.finishInterval()
                                if not tutorialObj.getWasClicked():
                                    if wasCancelled:
                                        self.tutorialVisualization.onMouseClick()
                                    else:
                                        self.tutorialVisualization.doNotice()
                            self.oldActiveTutorialObj = tutorialObj
                    if tutorialObj.getWasActivated() and not tutorialObj.isInDeactivationRadius(player):
                        self.oldActiveTutorialObj = None
                        self.tutorialVisualization.deactivate(tutorialObj)

        return

    @handle('tutorialSeen')
    def chatBubbleManagerHandler(self, textId):
        tutorialObj = self.getTutorialObject(textId)
        if tutorialObj and tutorialObj.getWasActivated():
            self.tutorialVisualization.deactivate()
        return


# return  # was bare module-level return

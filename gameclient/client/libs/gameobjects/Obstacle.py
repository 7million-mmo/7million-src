# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gameobjects\Obstacle.pyo
# Compiled at: 2009-12-01 03:22:34
from proto.framework.TextCatalog import TextCatalog
from client.libs.gameobjects.StateMixin import StateMixin
from client.libs.network.Protocol import AC_RemoveObstacle
from client.libs.gameobjects.GameObject import GameObject
from client.libs.gameobjects.Protection import Protection
from client.libs.gameobjects.ParticleMixin import ParticleMixin
from client.libs.Quest import Quest

class Obstacle(GameObject, Protection, StateMixin, ParticleMixin):

    def __init__(self, configPath):
        self.__automatic = False
        self.__script = ''
        self.__questTemplate = None
        ParticleMixin.__init__(self)
        Protection.__init__(self)
        GameObject.__init__(self, configPath)
        StateMixin.__init__(self, changePicking=False)
        self.setCursorOnMouseOver('use')
        self.setCursorOnMouseOverDisabled('obstaclehand_disabled')
        self.setActionCode(AC_RemoveObstacle)
        self.oldState = False
        self.__typeName = ''
        if self.getTypeNameTextId():
            self.__typeName = TextCatalog.getClienttext(self.getTypeNameTextId())
        return

    def destroy(self):
        ParticleMixin.destroy(self)
        GameObject.destroy(self)
        return

    def updateNotification(self, receivedTime, status, questRelevance, protectorIDs):
        self.setQuestRelevance(questRelevance)
        self.setProtectors(protectorIDs)
        self.updateState(status)
        self.updateParticles()
        return

    def updateParticles(self):
        ParticleMixin.updateParticles(self, checkQuestRelevance=True)
        return

    def updateState(self, state):
        if not self.oldState and state:
            self.playSound('closeObstacle')
        elif self.oldState and not state:
            self.playSound('openObstacle')
        StateMixin.updateState(self, state)
        self.oldState = state
        if self.questRelevance > -1:
            self.updateMouseCursorState()
        return

    def getTooltipText(self):
        return self.getDescription() + '\n' + self.__typeName + self.__getOpeningInformation() + self.getProtectorsProtecteesExtraLineBreak() + self.getProtectorsText() + self.getQuestRelevanceText()

    def __getOpeningInformation(self):
        if not self.getAutomatic() and not self.isProtected():
            info = '\n' + TextCatalog.getClienttext('tooltipClickUse')
        else:
            info = ''
        return info

    def getQuestRelevanceText(self):
        if self.getQuestRelevance() > 0:
            return '\n\nQuest: %s' % TextCatalog.getQuest('%s.%s' % (self.getQuestRelevance(), Quest.Title))
        else:
            return ''
        return

    def updateMouseCursorState(self):
        if self.isProtected():
            if self.getQuestRelevance() > 0:
                self.setCursorOnMouseOver('obstaclequest_stop')
                self.setCursorOnMouseOverDisabled('obstaclequest_disabled')
            else:
                self.setCursorOnMouseOver('obstaclehand_stop')
                self.setCursorOnMouseOverDisabled('obstaclehand_disabled')
        elif self.getQuestRelevance() > 0:
            self.setCursorOnMouseOver('obstaclequest')
            self.setCursorOnMouseOverDisabled('obstaclequest_disabled')
        else:
            self.setCursorOnMouseOver('obstaclehand')
            self.setCursorOnMouseOverDisabled('obstaclehand_disabled')
        return

    def getAutomatic(self):
        return self.__automatic

    def setAutomatic(self, automatic):
        self.__automatic = automatic
        return

    def getScript(self):
        return self.__script

    def setScript(self, script):
        self.__script = script
        return

    def getQuestTemplate(self):
        return self.__questTemplate

    def setQuestTemplate(self, questTemplate):
        self.__questTemplate = questTemplate
        return

    def seralizeConfiguration(self):
        data = GameObject.seralizeConfiguration(self)
        data['automatic'] = self.getAutomatic()
        data['script'] = self.getScript()
        data['questTemplate'] = self.getQuestTemplate()
        return data


# return  # was bare module-level return

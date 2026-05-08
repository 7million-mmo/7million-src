# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gameobjects\MiniGameTrigger.pyo
# Compiled at: 2009-12-01 03:22:34
from client.libs.PlayerCharacterBase import PlayerCharacterBase
import logging
from proto.framework.TextCatalog import TextCatalog
from client.libs.network.Protocol import AC_StartMiniGame, MC_CodeCracker
from client.libs.MiniGames import MiniGames
from client.libs.PlayerCharacterRegistry import getOwnPlayer, getPlayer, getOwnPlayerID
from client.libs.PlayerGroup import PlayerGroup
from client.libs.gameobjects.GameObject import GameObject
from client.libs.gameobjects.StateMixin import StateMixin
from client.libs.gameobjects.Protection import Protection
from client.libs.gameobjects.ParticleMixin import ParticleMixin

class MiniGameTrigger(GameObject, Protection, StateMixin, ParticleMixin):
    GS_NOT_PLAYED = 0
    GS_PLAYED_BY = 1
    GS_SOLVED_BY = 2

    def __init__(self, configPath):
        self.__miniGameType = MC_CodeCracker
        self.__skillLevel = 1
        self.__requiredSkillLevel = 1
        self.__itemsAllowed = True
        self.__template = ''
        self.__gameState = MiniGameTrigger.GS_NOT_PLAYED
        self.__script = ''
        self.__questTemplate = None
        ParticleMixin.__init__(self)
        Protection.__init__(self)
        GameObject.__init__(self, configPath)
        StateMixin.__init__(self, changePicking=True)
        self.setCursorOnMouseOver('use')
        self.setCursorOnMouseOverDisabled('use_disabled')
        self.setActionCode(AC_StartMiniGame)
        self.localizedName = ''
        return

    def destroy(self):
        ParticleMixin.destroy(self)
        GameObject.destroy(self)
        return

    def onObjectAction(self):
        minigames = MiniGames.getSingleton()
        if minigames and not minigames.isAMinigameActivated():
            GameObject.onObjectAction(self)
        else:
            return False
        return

    def updateNotification(self, receivedTime, status, questRelevance, playerIDs, protectors, protectees):
        if status == MiniGameTrigger.GS_SOLVED_BY:
            minigames = MiniGames.getSingleton()
            if playerIDs and getOwnPlayerID() != playerIDs[0] and getOwnPlayer() and self == getOwnPlayer().getPlayingMinigameTrigger() and minigames and minigames.isAMinigameActivated():
                minigames[self.__miniGameType].switchCloseCancelButtonState(True)
        if status in [MiniGameTrigger.GS_NOT_PLAYED, MiniGameTrigger.GS_PLAYED_BY, MiniGameTrigger.GS_SOLVED_BY]:
            self.__gameState = status
            for (playerID,) in playerIDs:
                self.__notifyPlayerCharacterOfChange(playerID)

        else:
            logging.error('Received invalid MiniGameTrigger status: %s', status)
        self.setQuestRelevance(questRelevance)
        self.setProtectors(protectors)
        self.setProtectees(protectees)
        self.updateState(self.__gameState != MiniGameTrigger.GS_SOLVED_BY)
        self.updateParticles()
        return

    def setProtectors(self, protectors):
        Protection.setProtectors(self, protectors)
        self.updateState(self.__gameState != MiniGameTrigger.GS_SOLVED_BY)
        return

    def __notifyPlayerCharacterOfChange(self, playerID):
        if self.__gameState == MiniGameTrigger.GS_PLAYED_BY:
            messenger.send('playerCharacter-updateMiniGameInfo', [playerID, self])
        else:
            messenger.send('playerCharacter-updateMiniGameInfo', [playerID, None])
        return

    def getMiniGameType(self):
        return self.__miniGameType

    def setMiniGameType(self, miniGameType):
        self.__miniGameType = miniGameType
        minigames = MiniGames.getSingleton()
        if minigames:
            self.localizedName = minigames.getMinigameLocalizedName(int(self.__miniGameType))
        return

    def getSkillLevel(self):
        return self.__skillLevel

    def setSkillLevel(self, skillLevel):
        self.__skillLevel = skillLevel
        return

    def getRequiredSkillLevel(self):
        return self.__requiredSkillLevel

    def setRequiredSkillLevel(self, requiredSkillLevel):
        self.__requiredSkillLevel = requiredSkillLevel
        return

    def getItemsAllowed(self):
        return self.__itemsAllowed

    def setItemsAllowed(self, itemsAllowed):
        self.__itemsAllowed = itemsAllowed
        return

    def getGameState(self):
        return self.__gameState

    def isNotSolved(self):
        return self.__gameState != MiniGameTrigger.GS_SOLVED_BY

    def __getRequiredSkillText(self):
        text = ''
        skillLvl = self.getRequiredSkillLevel()
        if skillLvl > 1:
            text = '\n' + TextCatalog.getClienttext('tooltipSkillLevelTitle', skill_level=skillLvl)
        return text

    def getTooltipText(self):
        text = self.getDescription() + '\n' + self.localizedName + self.__getPlayingInformation() + self.__getRequiredSkillText() + self.getProtectorsProtecteesExtraLineBreak() + self.getProtecteesText() + self.getProtectorsText()
        return text

    def isPlayable(self):
        player = getOwnPlayer()
        if player is not None:
            ownSkillLvl = player.getSkillLevel()
            playerGroup = PlayerGroup.getSingleton()
            if playerGroup:
                leader = getPlayer(playerGroup.leader())
                if leader:
                    ownSkillLvl = max(ownSkillLvl, leader.getSkillLevel())
            return self.__gameState != MiniGameTrigger.GS_SOLVED_BY and self.getRequiredSkillLevel() <= ownSkillLvl
        else:
            return False
        return

    def __getPlayingInformation(self):
        if self.isPlayable():
            info = '\n' + TextCatalog.getClienttext('tooltipClickDisable')
        elif self.__gameState == MiniGameTrigger.GS_PLAYED_BY:
            info = '\n' + TextCatalog.getClienttext('tooltipClickInProgress')
        else:
            info = ''
        return info

    def updateState(self, on):
        StateMixin.updateState(self, on)
        if self.__isGameNotYetSolved():
            if self.isProtected():
                self.setCursorOnMouseOver('use_stop')
            else:
                self.setCursorOnMouseOver('use')
            self.setCursorOnMouseOverDisabled('use_disabled')
        return

    def __isGameNotYetSolved(self):
        return self.__gameState == MiniGameTrigger.GS_NOT_PLAYED or self.__gameState == MiniGameTrigger.GS_PLAYED_BY

    def seralizeConfiguration(self):
        data = GameObject.seralizeConfiguration(self)
        data['miniGameType'] = self.getMiniGameType()
        data['skillLevel'] = self.getSkillLevel()
        data['requiredSkillLevel'] = self.getRequiredSkillLevel()
        data['itemsAllowed'] = self.getItemsAllowed()
        data['script'] = self.getScript()
        data['questTemplate'] = self.getQuestTemplate()
        return data

    def getTooltipBorderColor(self):
        if not self.isProtected():
            colorName = self.getColorFromCode('miniGameUnprotected')
        else:
            colorName = Protection.getTooltipBorderColor(self)
        return colorName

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


# return  # was bare module-level return

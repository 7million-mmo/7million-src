# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\PlayerCharacterFactory.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from panda3d.core import Vec3, NodePath
from proto.framework.Configurable import Configurable
from proto.framework.Singleton import Singleton
from proto.framework.TextCatalog import TextCatalog
from proto.framework.Service import Service, Command, handle
from proto.engine.TextureModel import TextureModel
from proto.engine.SoundSource import SoundSource
from client.libs.network.ProtocolDatatypes import ObjectID, Transform, Bitfield, Byte, Boolean, ProgressInt
from client.libs.NonPlayerCharacter import NonPlayerCharacter
from client.libs.OwnPlayerCharacter import OwnPlayerCharacter
from client.libs.PlayerCharacter import PlayerCharacter
from client.libs.PlayerCharacterBase import PlayerCharacterBase, customizeAvatarThreadFunc
from client.libs.network.Protocol import addDynamicObjectMsg, destroyDynamicObjectMsg, updateTransformMsg, updateMovementMsg
from client.libs.network.Protocol import characterSetupMsg, equipmentMsg, updateCharacterStatisticsMsg
from client.libs.network.Protocol import playerAlarmLevelNotificationMsg, heartsAvailableMsg
from client.libs.network.Protocol import minigameNotificationMsg, OC_Player, OC_NPC, OC_Guard
from client.libs.network.Protocol import NC_Guard
from client.libs.network.Protocol import dynamicObjectProperties_characterTypeVal, dynamicObjectProperties_characterStatsVal, dynamicObjectProperties_characterEquipmentVal
from client.libs.network.Protocol import updateSkillPointsMsg, updateDuellistPointsMsg, updatePopularityPointsMsg, updateCoolnessPointsMsg, updateLeadershipPointsMsg, updateFactionReputationPointsMsg
from client.libs.network.Protocol import updateSkillLevelMsg, updateDuellistRankMsg
from client.libs.network.Protocol import updatePopularityRankMsg, updateCoolnessRankMsg
from client.libs.network.Protocol import updateLeadershipRankMsg, updateFactionReputationRankMsg, updatePersonalScoreMsg
from client.libs.network.ProtocolBag import *
from client.libs.network.Handler import Handler, LookupHandler
from client.libs.network.Message import MessageOut, MessageIn
from client.libs.PlayerCollision import PlayerCollision, OwnPlayerCollision
from client.libs.CustomizableAvatarFactory import CustomizableAvatarFactory
from client.libs.PlayerCharacterRegistry import PlayerCharacterRegistry, getPlayer, getOwnPlayerID, getOwnPlayer
from client.libs.TextOutputDispatcher import TextOutputDispatcher
from client.libs.utilities import isTeamMember
import client.libs.globalObjects as globalObjects

class PlayerCharacterFactory(Configurable, SoundSource, Singleton, Service):
    RegularPlayerQueryBits = dynamicObjectProperties_characterTypeVal | dynamicObjectProperties_characterStatsVal | dynamicObjectProperties_characterEquipmentVal
    GroupMemberQueryBits = dynamicObjectProperties_characterTypeVal | dynamicObjectProperties_characterStatsVal

    def __init__(self, configPath, messageDispatcher, answerDispatcher, ownPlayerID, temporaryCharacter=False):
        Singleton.__init__(self)
        self.setCustomizableAvatarFactory('data/config/customizableAvatarFactory.ini')
        self.setNPCActionDistance(6)
        Configurable.__init__(self, configPath)
        self.initialize()
        logging.info('Loading Avatar configuration files..')
        CustomizableAvatarFactory.instantiateSingleton(self.customizableAvatarFactoryConfigPath)
        self.characterNode = NodePath('Characters')
        self.characterNode.reparentTo(render)
        ownPlayer = OwnPlayerCharacter(ownPlayerID, 'data/config/ownPlayerCharacter.ini', temporaryCharacter)
        ownPlayer.queryCharacterInformation(self.RegularPlayerQueryBits)
        ownPlayer.collision = OwnPlayerCollision(ownPlayer)
        self.players = PlayerCharacterRegistry.instantiateSingleton(ownPlayer)
        ownPlayer.reparentTo(self.characterNode)
        if globalObjects.itemFactory is not None:
            globalObjects.itemFactory.registerBag(BI_Player, ownPlayer)
        self.requestedObjectCount = 0
        self.createdObjectCount = 0
        Service.__init__(self, self.__class__.__name__)
        self.addCommand(Command('playerCharacter-updateMiniGameInfo', self.setMiniGameInfo))
        self.activate()
        if messageDispatcher:
            messageDispatcher.registerHandler(addDynamicObjectMsg, Handler(self.addPlayerCharacter))
            messageDispatcher.registerHandler(destroyDynamicObjectMsg, Handler(self.destroyPlayerCharacter))
            messageDispatcher.registerHandler(updateTransformMsg, LookupHandler(self.players.lookupObject, 'updateTransform'))
            messageDispatcher.registerHandler(updateMovementMsg, LookupHandler(self.players.lookupObject, 'updateMovement'))
            messageDispatcher.registerHandler(characterSetupMsg, LookupHandler(self.players.lookupObject, 'characterSetup'))
            messageDispatcher.registerHandler(equipmentMsg, LookupHandler(self.players.lookupObject, 'characterEquipment'))
            messageDispatcher.registerHandler(updateCharacterStatisticsMsg, LookupHandler(self.players.lookupObject, 'updateCharacterStatistics'))
            messageDispatcher.registerHandler(playerAlarmLevelNotificationMsg, LookupHandler(self.players.lookupObject, 'playerAlarmLevelNotification'))
            messageDispatcher.registerHandler(minigameNotificationMsg, LookupHandler(self.players.lookupObject, 'minigameNotification'))
            messageDispatcher.registerHandler(heartsAvailableMsg, Handler(self.heartsAvailableNotification))
            messageDispatcher.registerHandler(updateSkillLevelMsg, LookupHandler(self.players.lookupObject, 'updateSkillLevelHandler'))
            messageDispatcher.registerHandler(updateDuellistRankMsg, LookupHandler(self.players.lookupObject, 'updateDuellistRankHandler'))
            messageDispatcher.registerHandler(updatePopularityRankMsg, LookupHandler(self.players.lookupObject, 'updatePopularityRankHandler'))
            messageDispatcher.registerHandler(updateCoolnessRankMsg, LookupHandler(self.players.lookupObject, 'updateCoolnessRankHandler'))
            messageDispatcher.registerHandler(updateLeadershipRankMsg, LookupHandler(self.players.lookupObject, 'updateLeadershipRankHandler'))
            messageDispatcher.registerHandler(updateFactionReputationRankMsg, LookupHandler(self.players.lookupObject, 'updateFactionReputationRankHandler'))
            messageDispatcher.registerHandler(updatePersonalScoreMsg, LookupHandler(self.players.lookupObject, 'updatePersonalScoreHandler'))
            messageDispatcher.registerHandler(updateSkillPointsMsg, Handler(ownPlayer.updateSkillPointsHandler))
            messageDispatcher.registerHandler(updateDuellistPointsMsg, Handler(ownPlayer.updateDuellistPointsHandler))
            messageDispatcher.registerHandler(updatePopularityPointsMsg, Handler(ownPlayer.updatePopularityPointsHandler))
            messageDispatcher.registerHandler(updateCoolnessPointsMsg, Handler(ownPlayer.updateCoolnessPointsHandler))
            messageDispatcher.registerHandler(updateLeadershipPointsMsg, Handler(ownPlayer.updateLeadershipPointsHandler))
            messageDispatcher.registerHandler(updateFactionReputationPointsMsg, Handler(ownPlayer.updateFactionReputationPointsHandler))
        return

    def destroy(self):
        self.destroyAllPlayers(True)
        self.getCharacterNode().removeNode()
        if self.players is not None:
            self.players.destroy()
            self.players = None
        PlayerCharacterRegistry.resetSingleton()
        self.removeCommand('playerCharacter-updateMiniGameInfo')
        Service.destroy(self)
        return

    def getCharacterNode(self):
        return self.characterNode

    def setCustomizableAvatarFactory(self, configPath):
        self.customizableAvatarFactoryConfigPath = configPath
        return

    def setNPCActionDistance(self, distance):
        self.NPCActionDistance = distance
        return

    def setNPCGuardActionDistance(self, distance):
        self.NPCGuardActionDistance = distance
        return

    def addGroupPlayerCharacter(self, objectID):
        return self.addPlayerCharacter(objectID, Byte(OC_Player), Transform(Vec3(0, 0, 0), Vec3(0, 0, 0)), Boolean(False), False)

    def __createPlayer(self, category, objectID, renderIt):
        pc = None
        if category == OC_Player:
            logging.info('Adding player #%s to world.', objectID)
            logging.info('Shall be rendered: %s', renderIt)
            pc = PlayerCharacter(objectID)
        elif category == OC_NPC:
            logging.info('Adding NPC #%s to world.', objectID)
            pc = NonPlayerCharacter(objectID)
            pc.setActionClickDistance(self.NPCActionDistance)
        elif category == OC_Guard:
            logging.info('Adding Guard NPC #%s to world.', objectID)
            pc = NonPlayerCharacter(objectID)
            pc.setCategoryBits(pc.getCategoryBits() | NC_Guard)
            pc.setActionClickDistance(self.NPCGuardActionDistance)
        else:
            logging.info('Adding unknown character #%s of category %s failed.', objectID, category)
        return pc

    def addPlayerCharacter(self, objectID, category, transform, isNewLogin, renderIt=True):
        pc = self.players.get(objectID, None)
        if not pc:
            pc = self.__createPlayer(category, objectID, renderIt)
            if pc:
                self.players.addObject(pc)
                pc.collision = PlayerCollision(pc, '%s_%d' % (PlayerCollision.COLLISION_NAME, objectID), pickable=True)
                if category == OC_NPC:
                    pc.collision.disable()
        else:
            originalCategory = {'own': OC_Player, 'pc': OC_Player, 'npc': OC_NPC}.get(pc.getCharacterClass(), -1)
            if originalCategory != category:
                logging.error('Got duplicate character, but the categories differ: %r original category: %d, new category: %d', pc.getObjectID(), originalCategory, category)
        if pc:
            pc.setNewLogin(isNewLogin)
            if renderIt:
                pc.setPos(transform.position.getX(), transform.position.getY(), transform.position.getZ())
                pc.setHpr(transform.hpr.getX(), transform.hpr.getY(), transform.hpr.getZ())
                pc.reparentTo(self.characterNode)
                pc.queryCharacterInformation(self.RegularPlayerQueryBits)
                self.requestedObjectCount += 1
            else:
                pc.queryCharacterInformation(self.GroupMemberQueryBits)
        else:
            logging.warning('No Player character generated, because the Object ID category is unknown / unsuitable: %s', objectID)
        return pc

    def leaveGroupHandler(self):
        self.playSound('leaveGroup')
        return

    def joinGroupHandler(self):
        self.playSound('joinGroup')
        return

    def __destroyPlayerCharacter(self, objectID):
        logging.info('Removing player %s from playerCharacterFactory', objectID)
        pc = self.players.pop(objectID)
        self.__innerDestroyPlayerCharacter(pc)
        pc.destroy()
        return

    def __innerDestroyPlayerCharacter(self, pc):
        messenger.send('removePlayerFromGui', [pc])
        logging.info("Removing player (%r, '%r') from sector", pc.getObjectID(), pc.getName())
        if hasattr(pc, 'collision'):
            if pc.collision is not None:
                pc.collision.destroy()
                pc.collision = None
        return

    def destroyAllPlayers(self, destroyOwn=False):
        self.requestedObjectCount = 0
        self.createdObjectCount = 0
        ownPlayerID = getOwnPlayerID()
        for objectID in list(self.players.keys()):
            if objectID != ownPlayerID or destroyOwn:
                self.destroyPlayerCharacter(objectID, False)

        return

    def stashAllPlayers(self):
        for objectID in list(self.players.keys()):
            pc = self.players[objectID]
            if not pc.isEmpty() and pc.isRendered():
                pc.stash()

        return

    def destroyGroupPlayerCharacter(self, objectID):
        if objectID in self.players:
            pc = self.players[objectID]
            if not pc.isRendered():
                self.destroyPlayerCharacter(objectID, False)
        else:
            logging.info('PlayerGroupMessageHandler requested the destruction of a non-exiting object (with %s) (most likely destroyed by server first)', objectID)
        return

    def destroyPlayerCharacter(self, objectID, hasLoggedOut):
        if objectID in self.players:
            pc = self.players[objectID]
            if not pc.isRendered():
                self.requestedObjectCount -= 1
            if isTeamMember(objectID):
                self.__innerDestroyPlayerCharacter(pc)
                pc.destroyAvatar()
                pc.detachNode()
            else:
                self.__destroyPlayerCharacter(objectID)
        else:
            logging.error('Server requested the destruction of an non-existing object (with %s)', objectID)
        return

    def heartsAvailableNotification(self, hearts):
        ownPlayer = getOwnPlayer()
        if ownPlayer:
            ownPlayer.setHearts(hearts)
            messenger.send('updateHeartStarButtons', [])
        else:
            logging.warning('No own character, but received Hearts and Stars for it')
        return

    @handle('avatarCreated')
    def avatarCreated(self, playerID):
        self.createdObjectCount += 1
        messenger.send('updateLoadingProgress', [3, self.createdObjectCount, self.requestedObjectCount])
        if self.requestedObjectCount > 0 and self.createdObjectCount >= self.requestedObjectCount:
            messenger.send('finishLoadingProgress', [])
        return

    @handle('playerCharacter-updateMiniGameInfo')
    def setMiniGameInfo(self, playerID, miniGameTrigger):
        player = getPlayer(playerID)
        if player:
            if player.isRendered():
                player.setPlayingMinigameTrigger(miniGameTrigger)
                messenger.send('playerMiniGameChanged', [player])
        return


def stashAllPlayers():
    pcf = PlayerCharacterFactory.getSingleton()
    if pcf:
        pcf.stashAllPlayers()
    else:
        logging.warning('The Player Character Factory is not instantiated, cannot stash Players')
    return


# return  # was bare module-level return

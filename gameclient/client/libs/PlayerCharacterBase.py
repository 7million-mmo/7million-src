# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\PlayerCharacterBase.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from threading import Condition, Thread
from time import sleep
from panda3d.core import NodePath
from panda3d.core import TransparencyAttrib, ColorWriteAttrib, DepthTestAttrib, CullBinAttrib
from proto.engine.BlobShadow import BlobShadow
from proto.framework.utilities import forEachCallMethodByName
from proto.framework.cast import cast
from proto.framework.Configurable import Configurable
from proto.framework.TextCatalog import TextCatalog
from client.libs.network.ProtocolDatatypes import Bitfield, ProgressInt
from client.libs.network.Message import MessageOut
from client.libs.network.Protocol import queryDynamicObjectPropertiesMsg
from client.libs.network.Protocol import FT_LAWFORD, bodyTypeToString
from client.libs.network.Protocol import dynamicObjectProperties_characterTypeVal, dynamicObjectProperties_characterStatsVal, dynamicObjectProperties_characterEquipmentVal
from client.libs.network.Protocol import NC_Guard
from client.libs.gameobjects.GameObject import GameObject
from client.libs.CustomizableAvatar import EmptyAvatar
from client.libs.CustomizableAvatarFactory import CustomizableAvatarFactory
from client.libs.utilities import assertID
from client.libs.gui.gamegui.utilities import getRankName
from client.libs.TextOutputDispatcher import TextOutputDispatcher
from client.libs.MiniGameTriggerDuel import MiniGameTriggerDuel
from client.libs.PersonalScore import PersonalScore
from client.libs.TutorialLogic import isTutorialEnabled
from client.libs.AnimationSwitcher import AnimationSwitcher
import client.libs.globalObjects as globalObjects

def customizeAvatarThreadFunc():
    (character, shallExit) = PlayerCharacterBase.createAvatarState.getNextFromQueue()
    while not shallExit:
        if character:
            logging.debug('Now customizing Avatar for %r', character.getObjectID())
            character.customizeAvatar()
        (character, shallExit) = PlayerCharacterBase.createAvatarState.getNextFromQueue()

    return


class CreateAvatarState:

    def __init__(self):
        self.__cv = Condition()
        self.__queue = []
        self.__currentlyBeingProcessed = None
        self.__shallExit = False
        return

    def __produce(self, func, *args):
        self.__cv.acquire()
        func(*args)
        self.__cv.notify()
        self.__cv.release()
        return

    def putIntoQueue(self, character):
        self.__produce(self.__queue.append, character)
        return

    def __setExit(self):
        self.__shallExit = True
        return

    def tellThreadToExit(self):
        self.__produce(self.__setExit)
        return

    def getNextFromQueue(self):
        self.__cv.acquire()
        while not self.__queue and not self.__shallExit:
            self.__currentlyBeingProcessed = None
            self.__cv.wait()

        if not self.__shallExit:
            character = self.__queue.pop(0)
            self.__currentlyBeingProcessed = character
        else:
            character = None
        self.__cv.release()
        return (
         character, self.__shallExit)

    def removeFromQueue(self, character):
        self.__cv.acquire()
        while self.__currentlyBeingProcessed == character:
            self.__cv.release()
            sleep(0.1)
            self.__cv.acquire()

        if character in self.__queue:
            self.__queue.remove(character)
            self.__cv.notify()
        self.__cv.release()
        return


class PlayerCharacterBase(GameObject):
    emptyAvatar = 'data/config/avatarNoModel.ini'
    createAvatarState = None
    avatarCustomizeThread = None
    sharedBlobShadow = None

    def __init__(self, objectID, configPath=None):
        GameObject.__init__(self, configPath)
        self.setObjectID(objectID)
        self.setNewLogin(False)
        self.setName(u'')
        self.setCharacterType(None)
        self.setInmutableEquipment(None)
        self.setEquipment(None)
        self.setAlarmLevel(0.0)
        self.setPlayingMinigameTrigger(None)
        self.setTitle(None)
        self.setFaction(FT_LAWFORD)
        self.stableID = None
        self.factionReputationList = None
        self.__skillLevel = 0
        self.popularityRank = 0
        self.popularityProgress = None
        self.coolnessRank = 0
        self.coolnessProgress = None
        self.duellistRank = 0
        self.duellistProgress = None
        self.leadershipRank = 0
        self.leadershipProgress = None
        self.personalScore = {}
        self.categoryBits = Bitfield(0)
        self.gotStarFromPlayer = False
        self.__active = True
        self.__avatar = None
        self.__loadingAvatar = None
        self.__avatarZOnly = None
        self.__avatarCustomized = False
        self.__avatarDestroyed = False
        self.__createEmptyAvatar()
        self.__receivedBits = 0
        self.__transparency = 1.0
        self.__shadowBlob = None
        self.__attachShadowBlob()
        self.__decorationModel = None
        self.__decorationCallback = None
        return

    def __attachShadowBlob(self):
        if PlayerCharacterBase.sharedBlobShadow is None:
            PlayerCharacterBase.sharedBlobShadow = BlobShadow(NodePath(''), 'data/textures/characters/charactershadow.png', scaleX=2.3, scaleY=2.8)
        self.__shadowBlob = PlayerCharacterBase.sharedBlobShadow.instanceTo(self)
        return

    def destroy(self):
        if self.__decorationModel:
            self.__decorationModel.removeNode()
            self.__decorationModel = None
        self.__decorationCallback = None
        self.deactivate()
        self.destroyAvatar()
        if self.__shadowBlob is not None:
            self.__shadowBlob.detachNode()
        self.__shadowBlob = None
        GameObject.destroy(self)
        return

    def destroyAvatar(self):
        if PlayerCharacterBase.createAvatarState:
            PlayerCharacterBase.createAvatarState.removeFromQueue(self)
        if self.__avatarZOnly:
            self.__avatarZOnly.removeNode()
            self.__avatarZOnly = None
        if self.__avatar:
            self.__avatar.destroy()
            self.__avatar = None
            self.__avatarCustomized = False
            self.__avatarDestroyed = True
        self.__receivedBits &= ~dynamicObjectProperties_characterEquipmentVal
        return

    @staticmethod
    def createCustomizeThread():
        if PlayerCharacterBase.avatarCustomizeThread is None:
            PlayerCharacterBase.createAvatarState = CreateAvatarState()
            PlayerCharacterBase.avatarCustomizeThread = Thread(target=customizeAvatarThreadFunc)
            PlayerCharacterBase.avatarCustomizeThread.start()
        return

    @staticmethod
    def destroyCustomizeThread():
        if PlayerCharacterBase.avatarCustomizeThread is not None:
            PlayerCharacterBase.createAvatarState.tellThreadToExit()
            PlayerCharacterBase.avatarCustomizeThread.join()
            PlayerCharacterBase.avatarCustomizeThread = None
            PlayerCharacterBase.createAvatarState = None
        return

    def getReceivedBits(self):
        return self.__receivedBits

    def setCategoryBits(self, bits):
        self.categoryBits = bits | self.getCategoryBits() & NC_Guard
        return

    def getCategoryBits(self):
        return self.categoryBits

    def setAlarmLevel(self, alarmLevel):
        self.alarmLevel = alarmLevel
        return

    def getAlarmLevel(self):
        return self.alarmLevel

    def setPlayingMinigameTrigger(self, playingMinigameTrigger):
        self.playingMinigameTrigger = playingMinigameTrigger
        return

    def getPlayingMinigameTrigger(self):
        return self.playingMinigameTrigger

    def getPlayingMinigameType(self):
        if self.playingMinigameTrigger is not None:
            return self.playingMinigameTrigger.getMiniGameType()
        else:
            return 0
        return

    def setNewLogin(self, isNewLogin):
        self.__newLogin = isNewLogin
        return

    def getNewLogin(self):
        return self.__newLogin

    def setName(self, name):
        self.__name = name
        return

    def getName(self):
        return self.__name

    def setSkillLevel(self, skillLevel):
        self.__skillLevel = skillLevel
        messenger.send('pickerTooltipUpdate')
        return

    def getSkillLevel(self):
        return self.__skillLevel

    def setCharacterType(self, characterType):
        self.__characterType = characterType
        return

    def getCharacterType(self):
        return self.__characterType

    def getCharacterSex(self):
        ret = None
        typeStr = self.getCharacterType()
        if typeStr:
            ret = typeStr.split('_')[0]
        return ret

    def getCharacterClass(self):
        logging.error("You're using the PlayerCharacterBase directly, or have not overloaded the getCharacterClass function")
        return 'own'

    def getAvatarCustomized(self):
        return self.__avatarCustomized

    def setEquipment(self, equipment):
        self.__equipment = equipment
        return

    def getEquipment(self):
        return self.__equipment

    def setInmutableEquipment(self, equipment):
        self.__inmutableEquipment = equipment
        return

    def getInmutableEquipment(self):
        return self.__inmutableEquipment

    def getAvatar(self):
        return self.__avatar

    def __enableName(self, enable):
        a = self.getAvatar()
        if a:
            b = a.getNameBillboard()
            if b:
                b.setEnabled(enable)
        return

    def showName(self):
        self.__enableName(True)
        return

    def hideName(self):
        self.__enableName(False)
        return

    def queryCharacterInformation(self, queryBits):
        bitsToQuery = queryBits & ~self.__receivedBits
        if bitsToQuery != 0:
            MessageOut(queryDynamicObjectPropertiesMsg, self.getObjectID(), Bitfield(bitsToQuery))
        return

    def customizeAvatar(self):
        self.__avatarDestroyed = False
        self.__wearEquipment(callback=self.__avatarCustomizedCallback)
        self.__avatar.updateBillboardHeight(factory.billboardHeightsDict.get(self.getCharacterType(), None))
        self.__setNameBillboardText()
        return

    def __avatarCustomizedCallback(self, customizeable):
        logging.debug('Finished baking, showing avatar...')
        if not self.__avatarDestroyed:
            if self.__avatar is not None:
                self.__avatar.destroy()
            self.__avatar = customizeable
            self.__loadingAvatar = None
            self.__prepareAvatarGhost()
            self.setTransparency(self.__transparency)
            self.__setNameBillboardText()
            self.__avatarCustomized = True
            self.avatarCreated()
            if self.__avatar is not None:
                self.__avatar.reparentTo(self)
                if self.isActivated():
                    self.__avatar.activate()
            self.__playerEquipChanged()
        else:
            customizeable.destroy()
        return

    def __setNameBillboardText(self):
        if self.__avatar and self.__avatar.getNameBillboard():
            text = self.getName()
            title = self.getTitle()
            if title:
                text = text + '\n' + title
            self.__avatar.getNameBillboard().setText(text)
        return

    def __customizeAvatar(self):
        self.__loadingAvatar = self.createAvatarForPlayerCharacter(self.__avatarCustomizedCallback)
        return

    def createAvatarForPlayerCharacter(self, callback):
        avatar = None
        if self.__characterType is not None and self.__equipment is not None and self.__inmutableEquipment is not None:
            factory = CustomizableAvatarFactory.getSingleton()
            if factory is not None:
                dressSet = self.__inmutableEquipment + [equipment for equipment in self.__equipment]
                self.__avatarDestroyed = False
                avatar = factory.createNew(self.getCharacterType(), self.getCharacterClass(), self, dressSet, callback=callback)
            else:
                logging.warning('CustomizableAvatarFactory not isntanced yet - cannot customize Avatar')
        return avatar

    def __prepareAvatarGhost(self):
        if self.__avatarZOnly:
            self.__avatarZOnly.removeNode()
        self.__avatarZOnly = NodePath('z-only-copy')
        childrenCount = self.__avatar.getNumChildren()
        for childIndex in range(childrenCount):
            child = self.__avatar.getChild(childIndex)
            child.instanceTo(self.__avatarZOnly)
            self.__avatarZOnly.reparentTo(self)
            self.__avatarZOnly.setAttrib(ColorWriteAttrib.make(ColorWriteAttrib.COff))
            self.__avatarZOnly.setAttrib(DepthTestAttrib.make(DepthTestAttrib.MLess))

        self.__avatarZOnly.stash()
        return

    def __createEmptyAvatar(self):
        if self.__avatar == None:
            factory = CustomizableAvatarFactory.getSingleton()
            if factory:
                controllerConfig = factory.controllerTypesDict.get(self.getCharacterClass(), None)
                self.__avatar = EmptyAvatar(controllerConfig, self)
                self.__avatar.reparentTo(self)
                self.__avatar.hide()
                if self.isActivated():
                    self.__avatar.activate()
            else:
                logging.error("Could not create an avatar because the CustomizableAvatarFactory isn't initialized yet")
        return

    def avatarCreated(self):
        if self.getCharacterClass() == 'own':
            self.__avatar.setDoSounds(True)
        self.__avatar.controller.setCommandsBeingCalled()
        self.__avatar.controller.startAnimation()
        messenger.send('avatarCreated', [self.getObjectID()])
        self.__updateDecoration()
        return

    def __updateDecoration(self):
        if self.__decorationModel:
            self.__decorationModel.removeNode()
            self.__decorationModel = None
        if self.categoryBits and self.__decorationCallback:
            self.__decorationCallback(self, Bitfield(self.categoryBits))
        return

    def setDecorationModelandCallback(self, model, callback):
        self.__decorationModel = model
        self.__decorationCallback = callback
        return

    def playerAlarmLevelNotification(self, objectID, alarmLevel):
        self.setAlarmLevel(alarmLevel)
        messenger.send('playerAlarmLevelChanged', [self, alarmLevel])
        return

    def minigameNotification(self, objectID, minigameStatus):
        if minigameStatus == 0:
            self.setPlayingMinigameTrigger(None)
        else:
            self.setPlayingMinigameTrigger(MiniGameTriggerDuel(minigameStatus))
        return

    def characterSetup(self, objectID, characterType, faceID, skinID, hairID, beardID, sideburnsID):
        if assertID(self.getObjectID(), objectID):
            self.__receivedBits |= dynamicObjectProperties_characterTypeVal
            characterTypeStr = 'male_normal'
            if characterType in bodyTypeToString:
                characterTypeStr = bodyTypeToString.get(characterType, 'male_normal')
            else:
                logging.error("Encountered unknown bodytype: %s - will use 'male_normal'", characterType)
            self.setCharacterType(characterTypeStr)
            self.__inmutableEquipment = [faceID, skinID, hairID, beardID, sideburnsID]
            if self.isRendered():
                if self.__avatarCustomized == False:
                    self.__customizeAvatar()
                else:
                    self.__wearEquipment()
        return

    def characterEquipment(self, objectID, headEquip, shirtEquip, pulloverEquip, jacketEquip, handsEquip, legsEquip, socksEquip, shoesEquip, accessory1Equip, accessory2Equip):
        if assertID(self.getObjectID(), objectID):
            self.__receivedBits |= dynamicObjectProperties_characterEquipmentVal
            self.__equipment = [
             headEquip, shirtEquip, pulloverEquip, jacketEquip, 
             handsEquip, legsEquip, socksEquip, shoesEquip, accessory1Equip, 
             accessory2Equip]
            if self.__avatarCustomized == False:
                self.__customizeAvatar()
            else:
                self.__wearEquipment()
            self.__playerEquipChanged()
        return

    def __playerEquipChanged(self):
        messenger.send('playerEquipChanged', [self])
        return

    def __wearEquipment(self, callback=None):
        if self.__avatar:
            self.__avatar.showBaseModel()
            self.__avatar.dressSet(self.__inmutableEquipment + [equipment for equipment in self.__equipment], callback)
        return

    def updateCharacterStatisticsPC(self, skillLevel, faction, name, reputationList, duellistRank, duellistProgress, popularityRank, popularityProgress, coolnessRank, coolnessProgress, leadershipRank, leadershipProgress, gotStarStatus, titleID):
        if not isTutorialEnabled() or skillLevel == 1:
            self.setSkillLevel(skillLevel)
        self.setName(name.capitalize().value)
        self.setFaction(faction)
        self.setFactionReputationList(reputationList)
        self.setDuellistRank(duellistRank)
        self.setDuellistProgress(duellistProgress)
        self.setPopularityRank(popularityRank)
        self.setPopularityProgress(popularityProgress)
        self.setCoolnessRank(coolnessRank)
        self.setCoolnessProgress(coolnessProgress)
        self.setLeadershipRank(leadershipRank)
        self.setLeadershipProgress(leadershipProgress)
        self.setGotStarStatus(gotStarStatus)
        if titleID > 0:
            self.setTitle(TextCatalog.getAchievements('%s.title' % str(titleID)))
        else:
            self.setTitle(None)
        return

    def updateCharacterStatisticsNPC(self, skillLevel, faction, stableID, titleID):
        self.setSkillLevel(skillLevel)
        self.setFaction(faction)
        self.setName(TextCatalog.getName(stableID))
        self.stableID = stableID
        if titleID > 0:
            self.setTitle(TextCatalog.getNpctitle(titleID))
        return

    def updateCharacterStatistics(self, objectID, skillLevel, faction, pcOrNpcStats):
        if assertID(self.getObjectID(), objectID):
            self.__receivedBits |= dynamicObjectProperties_characterStatsVal
            updateType = list(pcOrNpcStats.keys())[0]
            allowedTypes = {True: ['own', 'pc'], False: ['npc']}
            if self.getCharacterClass() in allowedTypes[updateType]:
                if updateType == True:
                    self.updateCharacterStatisticsPC(skillLevel, faction, *list(pcOrNpcStats.values())[0])
                else:
                    self.updateCharacterStatisticsNPC(skillLevel, faction, *list(pcOrNpcStats.values())[0])
                self.__setNameBillboardText()
                messenger.send('playerStatsChanged', [self])
                messenger.send('updateHeartStarButtons')
            else:
                logging.error('Got a statistics update but our own class (%s) is not in the expected classes: %s', self.getCharacterClass(), allowedTypes[updateType])
        return

    def updateTransform(self, objectID, transform):
        if assertID(self.getObjectID(), objectID):
            self.setPos(transform.position)
            self.setHpr(transform.hpr)
        return

    def activate(self):
        logging.debug('activating player: %r', self.getObjectID())
        self.__active = True
        if self.__avatar:
            self.__avatar.activate()
        return

    def deactivate(self):
        logging.debug('deactivating player: %r', self.getObjectID())
        self.__active = False
        if self.__avatar:
            self.__avatar.deactivate()
        return

    def isActivated(self):
        return self.__active

    def setTitle(self, title):
        self.title = title
        return

    def getTitle(self):
        return self.title

    def setFaction(self, faction):
        self.faction = faction
        return

    def getFaction(self):
        return self.faction

    def setPopularityRank(self, popularityRank):
        self.popularityRank = popularityRank
        return

    def getPopularityRank(self):
        return self.popularityRank

    def getPopularityRankName(self):
        return getRankName('Popularity', self.popularityRank)

    def setPopularityProgress(self, popularityProgress):
        self.popularityProgress = popularityProgress
        return

    def getPopularityProgress(self):
        return self._getProgress(self.popularityProgress)

    def setCoolnessRank(self, coolnessRank):
        self.coolnessRank = coolnessRank
        return

    def getCoolnessRank(self):
        return self.coolnessRank

    def getCoolnessRankName(self):
        return getRankName('Coolness', self.coolnessRank)

    def setCoolnessProgress(self, coolnessProgress):
        self.coolnessProgress = coolnessProgress
        return

    def getCoolnessProgress(self):
        return self._getProgress(self.coolnessProgress)

    def setDuellistRank(self, duellistRank):
        self.duellistRank = duellistRank
        return

    def getDuellistRank(self):
        return self.duellistRank

    def getDuellistRankName(self):
        return getRankName('Duellist', self.duellistRank)

    def setDuellistProgress(self, duellistProgress):
        self.duellistProgress = duellistProgress
        return

    def getDuellistProgress(self):
        return self._getProgress(self.duellistProgress)

    def getDuellistWon(self):
        if self.duellistProgress:
            return self.duellistProgress.current
        else:
            return 0
        return

    def getDuellistTotal(self):
        if self.duellistProgress:
            return self.duellistProgress.maximum
        else:
            return 0
        return

    def setLeadershipRank(self, leadershipRank):
        self.leadershipRank = leadershipRank
        return

    def getLeadershipRank(self):
        return self.leadershipRank

    def getLeadershipRankName(self):
        return getRankName('Leadership', self.leadershipRank)

    def setLeadershipProgress(self, leadershipProgress):
        self.leadershipProgress = leadershipProgress
        return

    def getLeadershipProgress(self):
        return self._getProgress(self.leadershipProgress)

    def setFactionReputationList(self, factionReputationList):
        if factionReputationList:
            self.factionReputationList = factionReputationList
        else:
            self.factionReputationList = []
        return

    def getFactionReputationList(self):
        return self.factionReputationList

    def getFactionReputationRanks(self):
        factionReputationList = self.getFactionReputationList()
        if factionReputationList:
            # entries are (faction, rank[, progress]); map faction -> rank
            return dict([(element[0], element[1]) for element in factionReputationList])
        else:
            return {}
        return

    def setFactionReputationProgress(self, factionID, factionReputationProgress):
        list = self.getFactionReputationList()
        if list is None:
            self.setFactionReputationList([(factionID, 0, factionReputationProgress)])
        else:
            idx = 0
            while idx < len(list) and list[idx][0] != factionID:
                idx += 1

            if idx < len(list):
                list[idx] = (
                 factionID, list[idx][1], factionReputationProgress)
            else:
                list.append((factionID, 0, factionReputationProgress))
        return

    def getFactionReputationProgress(self, factionID):
        list = self.getFactionReputationList()
        if list:
            idx = 0
            while idx < len(list) and list[idx][0] != factionID:
                idx += 1

            if idx < len(list):
                return list[idx][2]
        return

    def setFactionReputationRank(self, factionID, factionReputationRank):
        list = self.getFactionReputationList()
        if list is None:
            self.setFactionReputationList([(factionID, factionReputationRank, None)])
        else:
            idx = 0
            while idx < len(list) and list[idx][0] != factionID:
                idx += 1

            if idx < len(list):
                list[idx] = (
                 factionID, factionReputationRank, list[idx][2])
            else:
                list.append((factionID, factionReputationRank, None))
        return

    def getFactionReputationRank(self, factionID):
        list = self.getFactionReputationList()
        if list:
            idx = 0
            while idx < len(list) and list[idx][0] != factionID:
                idx += 1

            if idx < len(list):
                return list[idx][1]
        return

    def getFactionReputationRankName(self, rank):
        return getRankName('Reputation', self.popularityRank)

    def getPersonalScore(self):
        return self.personalScore

    def setPersonalScore(self, scoreListFromServer):
        for score in scoreListFromServer:
            miniGameType = score[0]
            newPersonalScore = PersonalScore(*score[1:])
            self.personalScore[miniGameType] = newPersonalScore

        return

    def _getProgress(self, progress):
        p = None
        if progress:
            p = progress
        return p

    def updateSkillLevelHandler(self, objectID, delta, skillLevel):
        if isTutorialEnabled() and skillLevel > 1:
            return
        self.setSkillLevel(skillLevel)
        messenger.send('playerSkillLevelChanged', [self, delta, skillLevel])
        return

    def updateDuellistRankHandler(self, objectID, delta, duellistRank):
        self.setDuellistRank(duellistRank)
        messenger.send('playerDuellistRankChanged', [self, delta, duellistRank])
        return

    def updatePopularityRankHandler(self, objectID, delta, popularityRank):
        self.setPopularityRank(popularityRank)
        messenger.send('playerPopularityRankChanged', [self, delta, popularityRank])
        return

    def updateCoolnessRankHandler(self, objectID, delta, coolnessRank):
        self.setCoolnessRank(coolnessRank)
        messenger.send('playerCoolnessRankChanged', [self, delta, coolnessRank])
        return

    def updateLeadershipRankHandler(self, objectID, delta, leadershipRank):
        self.setLeadershipRank(leadershipRank)
        messenger.send('playerLeadershipRankChanged', [self, delta, leadershipRank])
        return

    def updateFactionReputationRankHandler(self, objectID, delta, factionReputationRank, factionID):
        self.setFactionReputationRank(factionID, factionReputationRank)
        messenger.send('playerFactionReputationRankChanged', [self, delta, factionReputationRank, factionID])
        return

    def updatePersonalScoreHandler(self, objectID, scoreList):
        self.setPersonalScore(scoreList)
        messenger.send('playerPersonalScoreChanged', [self])
        return

    def setGotStarFromPlayer(self, gotStar):
        if self.gotStarFromPlayer != gotStar:
            self.gotStarFromPlayer = gotStar
            messenger.send('updateHeartStarButtons', [])
        return

    def setGotStarStatus(self, gotStarStatus):
        if gotStarStatus == 1:
            self.setGotStarFromPlayer(False)
        elif gotStarStatus == 2:
            self.setGotStarFromPlayer(True)
        return

    def getGotStarFromPlayer(self):
        return self.gotStarFromPlayer

    def isTransparent(self):
        return self.__transparency < 1.0

    def setTransparentDrawOrder(self, order):
        if self.__avatarZOnly and self.__avatar:
            self.__avatarZOnly.setBin('fixed', order * 2)
            self.__avatar.setBin('fixed', order * 2 + 1)
        return

    def setCameraTransparency(self, alpha):
        self.setTransparency(alpha)
        return

    def setTransparency(self, alpha):
        self.__transparency = alpha
        if self.__avatarZOnly:
            if self.__avatar and alpha < 1.0:
                if self.__avatarZOnly.isStashed():
                    self.__avatarZOnly.unstash()
                    self.__avatar.setTransparency(TransparencyAttrib.MAlpha)
                    self.__avatar.setAttrib(DepthTestAttrib.make(DepthTestAttrib.MEqual))
                self.__avatar.setAlphaScale(alpha)
            elif not self.__avatarZOnly.isStashed():
                self.__avatarZOnly.stash()
                self.__avatar.setTransparency(TransparencyAttrib.MNone)
                self.__avatar.clearAttrib(DepthTestAttrib.getClassType())
                self.__avatar.clearAttrib(CullBinAttrib.getClassType())
                self.__avatar.setAlphaScale(1.0)
        return

    def isRendered(self):
        return not self.getParent().isEmpty()

    def updateAnimationSwitcher(self):
        animationSwitcher = AnimationSwitcher.getSingleton()
        if animationSwitcher:
            if globalObjects.sectorRegistry.getCurrentSector() is not None and globalObjects.sectorRegistry.getCurrentSector().isInstance():
                animationSwitcher.switchAnims(self, 'StealthOn')
            else:
                animationSwitcher.switchAnims(self, 'StealthOff')
        return


# return  # was bare module-level return

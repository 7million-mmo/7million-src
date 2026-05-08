# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\OwnPlayerCharacter.pyo
# Compiled at: 2009-12-01 03:22:38
from panda3d.core import Vec3
from proto.engine.CameraManager import CameraManager
from proto.framework.TextCatalog import TextCatalog
from client.libs.network.Protocol import numSlotsOnPlayer, giveHeartMsg, giveStarMsg, revokeStarMsg, updatePlayerMovementMsg
from client.libs.network.ProtocolDatatypes import Float, ObjectID, getXYHeadingFromNodepath, ProgressInt
from client.libs.network.Message import MessageOutUsingConnection, MessageOut
from client.libs.network.NetworkConnection import NC_GAMESERVER_VISIONRANGE
from client.libs.PlayerCharacterBase import PlayerCharacterBase
from client.libs.Bag import Bag
from client.libs.PlayerCharacterRegistry import getPlayerName
from client.libs.TextOutputDispatcher import TextOutputDispatcher
from client.libs.TutorialLogic import isTutorialEnabled
import client.libs.globalObjects as globalObjects

class OwnPlayerCharacter(PlayerCharacterBase, Bag):

    def __init__(self, objectID, configPath, temporaryCharacter=False):
        self.lookAtJointName = 'C:S:Head'
        self.lookAtJointOffset = Vec3(0, 0, 0.35)
        PlayerCharacterBase.__init__(self, objectID, configPath)
        Bag.__init__(self, numSlotsOnPlayer)
        self.animationInterval = None
        self.setSkillProgress(None)
        self.setHearts(3)
        self.setHighlightColor(self.normalColor)
        self.setTemporaryCharacter(temporaryCharacter)
        return

    def setLookAtJointName(self, jointName):
        self.lookAtJointName = jointName
        return

    def setLookAtJointOffset(self, jointOffset):
        self.lookAtJointOffset = jointOffset
        return

    def setSkillProgress(self, skillProgress):
        self.skillProgress = skillProgress
        return

    def getSkillProgress(self):
        return self._getProgress(self.skillProgress)

    def getCharacterClass(self):
        return 'own'

    def updateCharacterStatistics(self, *args):
        PlayerCharacterBase.updateCharacterStatistics(self, *args)
        messenger.send('playerStatisticsReady', [self])
        return

    def setFactionReputationList(self, reputationList):
        self.__checkFactionReputationRanksIncrease(reputationList)
        PlayerCharacterBase.setFactionReputationList(self, reputationList)
        return

    def setDuellistRank(self, duellistRank):
        self.__checkDuellistRankIncrease(duellistRank)
        PlayerCharacterBase.setDuellistRank(self, duellistRank)
        return

    def setPopularityRank(self, popularityRank):
        self.__checkPopularityRankIncrease(popularityRank)
        PlayerCharacterBase.setPopularityRank(self, popularityRank)
        return

    def setCoolnessRank(self, coolnessRank):
        self.__checkCoolnessRankIncrease(coolnessRank)
        PlayerCharacterBase.setCoolnessRank(self, coolnessRank)
        return

    def setLeadershipRank(self, leadershipRank):
        self.__checkLeadershipRankIncrease(leadershipRank)
        PlayerCharacterBase.setLeadershipRank(self, leadershipRank)
        return

    def setSkillLevel(self, skillLevel):
        self.__checkSkillLevelIncrease(skillLevel)
        PlayerCharacterBase.setSkillLevel(self, skillLevel)
        return

    def __checkSkillLevelIncrease(self, skillLevel):
        if self.getSkillLevel() < skillLevel and not self.getNewLogin():
            self.playSound('gainSkillLevel')
        return

    def __checkFactionReputationRanksIncrease(self, reputationList):
        reputationRankDict = self.getFactionReputationRanks()
        wasReputationIncreased = False
        if reputationList:
            idx = 0
            while not wasReputationIncreased and idx < len(reputationList):
                reputationEntry = reputationList[idx]
                idx += 1
                if reputationEntry[0] in list(reputationRankDict.keys()):
                    wasReputationIncreased = reputationRankDict[reputationEntry[0]] < reputationEntry[1]

        if wasReputationIncreased and not self.getNewLogin():
            self.playSound('gainReputation')
        return

    def __checkDuellistRankIncrease(self, duelRank):
        if self.getDuellistRank() < duelRank and not self.getNewLogin():
            self.playSound('gainDuelRank')
        return

    def __checkPopularityRankIncrease(self, popularityRank):
        if self.getPopularityRank() < popularityRank and not self.getNewLogin():
            self.playSound('gainDuelRank')
        return

    def __checkCoolnessRankIncrease(self, coolnessRank):
        if self.getCoolnessRank() < coolnessRank and not self.getNewLogin():
            self.playSound('gainDuelRank')
        return

    def __checkLeadershipRankIncrease(self, leadershipRank):
        if self.getLeadershipRank() < leadershipRank and not self.getNewLogin():
            self.playSound('gainLeaderRank')
        return

    def updateSkillPointsHandler(self, delta, progress, byGroupMember):
        if isTutorialEnabled():
            return
        self.setSkillProgress(progress)
        if byGroupMember:
            messenger.send('playerSkillPointsChangedByGroupMember', [self, delta, progress.current])
        else:
            messenger.send('playerSkillPointsChanged', [self, delta, progress.current])
        return

    def updateDuellistPointsHandler(self, delta, progress):
        self.setDuellistProgress(progress)
        if delta > 0:
            messenger.send('playerDuellistPointsGained', [self, delta, progress.current])
        elif delta < 0:
            messenger.send('playerDuellistPointsLost', [self, str(-int(delta)), progress.current])
        return

    def updatePopularityPointsHandler(self, delta, progress):
        self.setPopularityProgress(progress)
        messenger.send('playerPopularityPointsChanged', [self, delta, progress.current])
        return

    def updateCoolnessPointsHandler(self, delta, progress, objectID):
        giversName = None
        if objectID is not None:
            giversName = getPlayerName(objectID)
        self.setCoolnessProgress(progress)
        if giversName is not None:
            if delta > 0:
                TextOutputDispatcher.writeClienttext('starReceived', giversName=giversName)
            elif delta < 0:
                TextOutputDispatcher.writeClienttext('starRevoked', giversName=giversName)
        elif delta > 0:
            messenger.send('playerCoolnessPointsGained', [self, delta, progress.current])
        elif delta < 0:
            messenger.send('playerCoolnessPointsLost', [self, -int(delta), progress.current])
        return

    def updateLeadershipPointsHandler(self, delta, progress):
        self.setLeadershipProgress(progress)
        messenger.send('playerLeadershipPointsChanged', [self, delta, progress.current])
        return

    def updateFactionReputationPointsHandler(self, delta, progress, factionID):
        self.setFactionReputationProgress(factionID, progress)
        messenger.send('playerFactionReputationPointsChanged', [self, delta, progress.current, factionID])
        return

    def setHearts(self, hearts):
        self.hearts = hearts
        return

    def getHearts(self):
        return self.hearts

    def giveAwayHeart(self, receiver):
        if receiver and receiver.getCharacterClass() == 'pc' and self.hearts >= 1:
            MessageOut(giveHeartMsg, ObjectID(receiver.getObjectID()))
            self.playSound('giveAwayHeart')
        return

    def giveAwayStar(self, receiver):
        if receiver and receiver.getCharacterClass() == 'pc' and not receiver.getGotStarFromPlayer():
            MessageOut(giveStarMsg, ObjectID(receiver.getObjectID()))
            self.playSound('giveAwayStar')
        return

    def revokeStar(self, receiver):
        if receiver and receiver.getCharacterClass() == 'pc' and receiver.getGotStarFromPlayer():
            MessageOut(revokeStarMsg, ObjectID(receiver.getObjectID()))
            self.playSound('revokeStar')
        return

    def ported(self):
        self.playSound('ported')
        return

    def notPorted(self):
        self.playSound('notPorted')
        return

    def deactivate(self, sendStopMovementMsg=False):
        PlayerCharacterBase.deactivate(self)
        if sendStopMovementMsg:
            MessageOutUsingConnection(NC_GAMESERVER_VISIONRANGE, updatePlayerMovementMsg, Float(0), Float(0), *getXYHeadingFromNodepath(self))
        return

    def setTemporaryCharacter(self, temporary):
        self.temporaryCharacter = temporary
        messenger.send('temporaryCharacterStatusChanged')
        return

    def isTemporaryCharacter(self):
        return self.temporaryCharacter

    def avatarCreated(self):
        self.updateAnimationSwitcher()
        avatar = self.getAvatar()
        if avatar is not None:
            joint = avatar.exposeJoint(None, 'modelRoot', 'C:S:Head')
            if joint is not None:
                jointPos = Vec3(joint.getPos())
                jointPos[0] = 0
                jointPos[1] = 0
                jointPos[2] += 0.4
                cm = CameraManager.getSingleton()
                if cm:
                    camera = cm.getActiveCamera()
                    if camera:
                        controller = camera.controller
                        if controller:
                            controller.foreachCall('setLookAtOffsetZoom0', jointPos)
        PlayerCharacterBase.avatarCreated(self)
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\PlayerProgressLogic.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.Service import Service, handle
from proto.framework.TextCatalog import TextCatalog
from proto.framework.Singleton import Singleton
from proto.framework.utilities import doMethodAfterNFrames
from client.libs.network.Protocol import FT_LAWFORD, FT_CURAM, FT_STIMATO
from client.libs.EmoteSystem import EmoteSystem
from client.libs.TextOutputDispatcher import TextOutputDispatcher
from client.libs.MiniGames import MiniGames
from client.libs.PlayerCharacterRegistry import getOwnPlayer
from client.libs.gui.RankUpEffect import RankUpEffect
from client.libs.gui.AchievementUnlockedVisualization import AchievementUnlockedVisualization
from client.libs.network.Protocol import BI_MainBag, BI_SecondaryBag, BI_TertiaryBag, BI_ToolBag, BI_InspectBag, BI_OwnDuelBag, BI_OtherDuelBag, BI_OwnTradeBag, BI_OtherTradeBag, BI_VendorBag
import client.libs.globalObjects as globalObjects

class PlayerProgressLogic(Service, Singleton):

    def __init__(self):
        Service.__init__(self, 'PlayerProgressLogic')
        self.__rankUpEffect = RankUpEffect('data/config/RankUpEffect.ini')
        self.__postponed = []
        self.activate()
        return

    def destroy(self):
        self.__rankUpEffect.destroy()
        Service.destroy(self)
        self.__postponed = []
        return

    def __getFactionName(self, factionID):
        factionName = None
        if factionID == FT_LAWFORD:
            factionName = TextCatalog.getClienttext('characterWindowFactionLAWFORD')
        elif factionID == FT_CURAM:
            factionName = TextCatalog.getClienttext('characterWindowFactionCURAM')
        elif factionID == FT_STIMATO:
            factionName = TextCatalog.getClienttext('characterWindowFactionSTIMATO')
        else:
            logging.error('playerFactionReputationRankChanged; unknown factionID %d', factionID)
        return factionName

    def __getRankName(self, eventName, rank):
        rankPrefix = eventName[len('player'):-len('Changed')]
        textID = 'characterWindow' + rankPrefix + str(rank)
        return TextCatalog.getClienttext(textID)

    def __playGainRankEmote(self, player):
        emotesystem = EmoteSystem.getSingleton()
        if emotesystem:
            emotesystem.playEmote(player, None, 'gainRank')
        else:
            logging.error('__playGainRankEmote: emotesystem not initialized')
        return

    def postpone(self, player, *args):
        mg = MiniGames.getSingleton()
        if id(player) == id(getOwnPlayer()) and mg and mg.isAMinigameActivated():
            event = args[-1]
            params = [player] + list(args[:-1])
            self.__postponed.append((event, params))
            return True
        else:
            return False
        return

    def __updateBags(self):
        itemFactory = globalObjects.itemFactory
        if itemFactory:
            for bagID in [BI_MainBag, BI_SecondaryBag, BI_TertiaryBag, BI_ToolBag, BI_InspectBag, 
             BI_OwnDuelBag, BI_OtherDuelBag, BI_OwnTradeBag, BI_OtherTradeBag, 
             BI_VendorBag]:
                itemFactory.updateEntireBag(bagID)

        return

    @handle('minigame-deactivate')
    def __executePostponeds(self, minigame):
        for (event, args) in self.__postponed:
            messenger.send(event, args)

        self.__postponed = []
        return

    @handle('playerStatisticsReady')
    def playerStatisticsReady(self, player):
        if player == getOwnPlayer():
            self.__updateBags()
        return

    @handle(('playerSkillLevelChanged', 'playerSkillLevelChanged'))
    def playerSkillLevelChanged(self, player, delta, skillLevel, eventName):
        if not self.postpone(player, delta, skillLevel, eventName):
            if delta > 0 and player:
                self.__playGainRankEmote(player)
                self.__rankUpEffect.showEffect(eventName, player)
                if player == getOwnPlayer():
                    TextOutputDispatcher.writeClienttext(eventName, skill_level=skillLevel)
                    messenger.send('playerSkillLevelUp', [skillLevel])
                    self.__updateBags()
                else:
                    TextOutputDispatcher.writeClienttext('other' + eventName, skill_level=skillLevel, player=player.getName())
        return

    @handle(('playerDuellistRankChanged', 'playerDuellistRankChanged'), ('playerPopularityRankChanged',
                                                                         'playerPopularityRankChanged'), ('playerCoolnessRankChanged',
                                                                                                          'playerCoolnessRankChanged'), ('playerLeadershipRankChanged',
                                                                                                                                         'playerLeadershipRankChanged'))
    def playerGenericRankChanged(self, player, delta, newRank, eventName):
        if not self.postpone(player, delta, newRank, eventName):
            rankName = self.__getRankName(eventName, newRank)
            if delta > 0 and player and rankName:
                self.__playGainRankEmote(player)
                if player == getOwnPlayer():
                    TextOutputDispatcher.writeClienttext(eventName, rank=rankName)
                    self.__rankUpEffect.showEffect(eventName, player)
                    self.__updateBags()
                else:
                    TextOutputDispatcher.writeClienttext('other' + eventName, rank=rankName, player=player.getName())
        return

    @handle(('playerFactionReputationRankChanged', 'playerFactionReputationRankChanged'))
    def playerFactionReputationRankChanged(self, player, delta, factionReputationRank, factionID, eventName):
        if not self.postpone(player, delta, factionReputationRank, factionID, eventName):
            factionName = self.__getFactionName(factionID)
            rankName = self.__getRankName(eventName, factionReputationRank)
            if delta > 0 and player and factionName and rankName:
                self.__playGainRankEmote(player)
                if player == getOwnPlayer():
                    TextOutputDispatcher.writeClienttext(eventName, rank=rankName, factionName=factionName)
                    self.__rankUpEffect.showEffect(eventName, player)
                else:
                    TextOutputDispatcher.writeClienttext('other' + eventName, rank=rankName, factionName=factionName, player=player.getName())
        return

    @handle(('playerSkillPointsChanged', 'playerSkillPointsChanged'), ('playerSkillPointsChangedByGroupMember',
                                                                       'playerSkillPointsChangedByGroupMember'), ('playerDuellistPointsGained',
                                                                                                                  'playerDuellistPointsGained'), ('playerDuellistPointsLost',
                                                                                                                                                  'playerDuellistPointsLost'), ('playerPopularityPointsChanged',
                                                                                                                                                                                'playerPopularityPointsChanged'), ('playerCoolnessPointsGained',
                                                                                                                                                                                                                   'playerCoolnessPointsGained'), ('playerCoolnessPointsLost',
                                                                                                                                                                                                                                                   'playerCoolnessPointsLost'), ('playerLeadershipPointsChanged',
                                                                                                                                                                                                                                                                                 'playerLeadershipPointsChanged'))
    def playerGenericPointsChanged(self, player, delta, current, eventName):
        if not self.postpone(player, delta, current, eventName):
            if delta > 0 and player:
                if player == getOwnPlayer():
                    TextOutputDispatcher.writeClienttext(eventName, delta=delta)
        return

    @handle(('playerFactionReputationPointsChanged', 'playerFactionReputationPointsChanged'))
    def playerFactionReputationPointsChanged(self, player, delta, current, factionID, eventName):
        if not self.postpone(player, delta, current, factionID, eventName):
            factionName = self.__getFactionName(factionID)
            if delta > 0 and player and factionName:
                if player == getOwnPlayer():
                    TextOutputDispatcher.writeClienttext(eventName, delta=delta, factionName=factionName)
        return

    @handle(('achievementUnlockedBronze', 'achievementUnlockedBronze'), ('achievementUnlockedSilver',
                                                                         'achievementUnlockedSilver'), ('achievementUnlockedGold',
                                                                                                        'achievementUnlockedGold'), ('achievementUnlockedDiamond',
                                                                                                                                     'achievementUnlockedDiamond'))
    def achievementUnlocked(self, player, name, title, eventName):
        if not self.postpone(player, name, title, eventName):
            if player:
                doMethodAfterNFrames(2, self.playAchievementEffect, args=[player, name, title, eventName])
        return

    def playAchievementEffect(self, player, name, title, eventName):
        self.__rankUpEffect.showEffect(eventName, player, surpressIfEffectPlaying=True)
        if player == getOwnPlayer():
            TextOutputDispatcher.writeClienttext('achievementEarned', achievementName=name)
            auv = AchievementUnlockedVisualization.getSingleton()
            if auv:
                auv.displayAchievementUnlockedWidget(eventName, name, title)
        else:
            TextOutputDispatcher.writeClienttext('otherAchievementEarned', achievementName=name, playerName=player.getName())
        return


# return  # was bare module-level return

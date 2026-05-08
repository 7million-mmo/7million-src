# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\socialnetworks\SocialNetworkTextFormatter.pyo
# Compiled at: 2009-12-01 03:22:32
import datetime
from client.libs.PlayerCharacterRegistry import getOwnPlayer
from client.libs.Quest import Quest
import client.libs.globalObjects as globalObjects
from proto.framework.TextCatalog import TextCatalog

def _playerName():
    ownPlayer = getOwnPlayer()
    if ownPlayer is not None:
        name = ownPlayer.getName()
        if name:
            return name
    return ''


class SocialNetworkTextFormatter:

    def __init__(self, socialNetworkAccount):
        self.__account = socialNetworkAccount
        return

    def textForLevelUp(self, skillLevel):
        return self.__text('LevelUp', level=str(skillLevel))

    def textForQuestFinished(self, questStableID):
        questName = Quest.getTitleForStableID(questStableID, client_language=self.__language())
        return self.__text('QuestFinished', quest=questName)

    def textForLogin(self):
        return self.__text('Login')

    def textForLogout(self):
        return self.__text('Logout')

    def textForCurrentLocation(self, sectorID):
        sector = globalObjects.sectorRegistry.sectors.get(sectorID, None)
        if sector:
            sectorName = sector.getName(client_language=self.__language())
        else:
            sectorName = TextCatalog.getClienttext('default', client_language=self.__language())
        return self.__text('CurrentLocation', sector=sectorName)

    def textForAchievementEarned(self, ac):
        achievementValue = ac.getValueAsName(client_language=self.__language())
        achievementName = ac.getName(client_language=self.__language())
        return self.__text('AchievementEarned', achievementValue=achievementValue, achievement=achievementName)

    def chatTextForLoginFailed(self):
        return self.__clientText('chatSocialNetworkLoginFailed', network=self.__network())

    def chatTextForAnnouncement(self, text):
        marker = self.__clientText('chatMarker' + self.__network())
        return marker + text

    def chatTextForInactiveNetwork(self):
        return self.__clientText('chatSocialNetworkInactive', network=self.__network())

    def __text(self, announcement, **kw):
        topic = 'announce' + self.__network() + announcement
        kw['client_language'] = self.__language()
        kw['time'] = self.__now()
        return self.__clientText(topic, **kw)

    def __now(self):
        now = datetime.datetime.now()
        return '%02d:%02d:%02d' % (now.hour, now.minute, now.second)

    def __clientText(self, topic, **kw):
        kw['player'] = _playerName()
        return TextCatalog.getClienttext(topic, **kw)

    def __language(self):
        return self.__account.language()

    def __network(self):
        return self.__account.network()


# return  # was bare module-level return

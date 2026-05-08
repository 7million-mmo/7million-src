# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\socialnetworks\SocialNetworkAnnouncementFilter.pyo
# Compiled at: 2009-12-01 03:22:32
from client.libs.PlayerCharacterRegistry import getOwnPlayer

class SocialNetworkAnnouncementFilter:

    @staticmethod
    def makeForTwitter(options):
        return SocialNetworkAnnouncementFilter(options, 'Twitter')

    @staticmethod
    def makeForFacebook(options):
        return SocialNetworkAnnouncementFilter(options, 'Facebook')

    def __init__(self, options, network):
        self.options = options
        self.keys = [x for x in [1, 2, 3, 4, 5, 6]]
        return

    def shallAnnounceLevelUp(self):
        return self.__getOwnPlayerValue(0)

    def shallAnnounceAchievementEarned(self):
        return self.__getOwnPlayerValue(1)

    def shallAnnounceQuestFinished(self):
        return self.__getOwnPlayerValue(2)

    def shallAnnounceLogin(self):
        return self.__getOwnPlayerValue(3)

    def shallAnnounceLogout(self):
        return self.__getOwnPlayerValue(4)

    def shallAnnounceCurrentLocation(self):
        return self.__getOwnPlayerValue(5)

    def __getOwnPlayerValue(self, index):
        playerName = self.__playerName()
        defaultValue = index <= 1
        if playerName:
            result = self.options.localSettings.getValueInChildDict(playerName, self.keys[index], defaultValue)
            return result
        return defaultValue

    def __playerName(self):
        ownPlayer = getOwnPlayer()
        if ownPlayer is not None:
            name = ownPlayer.getName()
            if name:
                return name
        return 'UNKNOWN_PLAYER_NAME'


# return  # was bare module-level return

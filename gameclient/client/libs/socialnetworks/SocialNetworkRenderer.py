# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\socialnetworks\SocialNetworkRenderer.pyo
# Compiled at: 2009-12-01 03:22:32
from client.libs.PlayerCharacterRegistry import getOwnPlayer
from proto.framework.TextCatalog import TextCatalog
from proto.framework.Service import Service, handle

class SocialNetworkRenderer(Service):

    def __init__(self, announcementFilter, socialNetworkAnnouncer):
        Service.__init__(self, 'SocialNetworkRenderer' + str(id(self)))
        self.activate()
        self.announcementFilter = announcementFilter
        self.announcer = socialNetworkAnnouncer
        return

    def destroy(self):
        Service.destroy(self)
        self.announcer.destroy()
        self.announcementFilter = None
        self.announcer = None
        return

    @handle('playerSkillLevelUp')
    def handlePlayerSkillLevelUp(self, skillLevel):
        self.__handleEvent('shallAnnounceLevelUp', 'announceLevelUp', skillLevel)
        return

    @handle('completeQuest')
    def handleCompleteQuest(self, questStableID):
        self.__handleEvent('shallAnnounceQuestFinished', 'announceQuestFinished', questStableID)
        return

    @handle('playerHasLoggedIn')
    def handlePlayerHasLoggedIn(self):
        self.__handleEvent('shallAnnounceLogin', 'announceLogin')
        return

    @handle('playerHasLoggedOut')
    def handlePlayerHasLoggedOut(self):
        self.__handleEvent('shallAnnounceLogout', 'announceLogout')
        return

    @handle('enterSector')
    def handleEnterSector(self, sectorID):
        self.__handleEvent('shallAnnounceCurrentLocation', 'announceCurrentLocation', sectorID)
        return

    @handle('achievementUnlocked')
    def handleAchievementUnlocked(self, player, ac):
        if getOwnPlayer() == player:
            self.__handleEvent('shallAnnounceAchievementEarned', 'announceAchievementEarned', ac)
        return

    def __handleEvent(self, filterFuncName, announceFuncName, *args):
        filterFunc = getattr(self.announcementFilter, filterFuncName)
        announceFunc = getattr(self.announcer, announceFuncName)
        if filterFunc():
            announceFunc(*args)
        return


# return  # was bare module-level return

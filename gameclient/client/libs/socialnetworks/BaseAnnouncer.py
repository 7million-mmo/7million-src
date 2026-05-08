# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\socialnetworks\BaseAnnouncer.pyo
# Compiled at: 2009-12-01 03:22:32
import _thread, logging
from client.libs.Chat import Chat
from client.libs.socialnetworks.SocialNetworkTextFormatter import SocialNetworkTextFormatter
from proto.framework.Service import Service

def announceUsingThread(announceFunc):

    def catchingFunction(self, text):
        try:
            announceFunc(self, text)
        except Exception as e:
            logging.warning('A %s exception occured: %s', self.account.network(), e)

        return

    def new_announceFunc(self, text):
        _thread.start_new_thread(catchingFunction, (self, text))
        return

    return new_announceFunc


class BaseAnnouncer(Service):

    def __init__(self, account, textFormatter=SocialNetworkTextFormatter):
        Service.__init__(self, account.network() + 'Announcer' + str(id(self)))
        self.activate()
        self.__formatter = textFormatter(account)
        return

    def destroy(self):
        Service.destroy(self)
        self.__formatter = None
        return

    def announceLevelUp(self, skillLevel):
        text = self.__formatter.textForLevelUp(skillLevel)
        self._announce(text)
        return

    def announceQuestFinished(self, questStableID):
        text = self.__formatter.textForQuestFinished(questStableID)
        self._announce(text)
        return

    def announceLogin(self):
        text = self.__formatter.textForLogin()
        self._announce(text)
        return

    def announceLogout(self):
        text = self.__formatter.textForLogout()
        self._announce(text)
        return

    def announceCurrentLocation(self, sectorID):
        text = self.__formatter.textForCurrentLocation(sectorID)
        self._announce(text)
        return

    def announceAchievementEarned(self, ac):
        text = self.__formatter.textForAchievementEarned(ac)
        self._announce(text)
        return

    def chatLoginFailed(self):
        text = self.__formatter.chatTextForLoginFailed()
        Chat.writeSayChannelWarning(text)
        return

    def _announceMessage(self, text):
        if self._api():
            self._announce(text)
            self._chatAnnouncement(text)
        else:
            self._chatInactiveNetwork()
        return

    def _chatAnnouncement(self, announcement):
        text = self.__formatter.chatTextForAnnouncement(announcement)
        Chat.writeSayChannelInformation(text)
        return

    def _chatInactiveNetwork(self):
        text = self.__formatter.chatTextForInactiveNetwork()
        Chat.writeSayChannelWarning(text)
        return


# return  # was bare module-level return

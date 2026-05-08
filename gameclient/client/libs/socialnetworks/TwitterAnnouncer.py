# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\socialnetworks\TwitterAnnouncer.pyo
# Compiled at: 2009-12-01 03:22:32
import logging
from client.libs.socialnetworks.BaseAnnouncer import BaseAnnouncer, announceUsingThread
from client.libs.socialnetworks.SocialNetworkAccount import SocialNetworkAccount
from client.libs.socialnetworks.TwitterAPI import makeTwitterAPI
from proto.framework.Service import handle

class TwitterAnnouncer(BaseAnnouncer):

    @staticmethod
    def login(username, password):
        if username and password:
            api = makeTwitterAPI()
            if api.setAccessToken(username, password):
                return api
        return

    def __init__(self, options):
        self.account = SocialNetworkAccount.makeForTwitter(options)
        BaseAnnouncer.__init__(self, self.account)
        self.api = None
        self.__login()
        return

    def destroy(self):
        BaseAnnouncer.destroy(self)
        self.account = None
        self.api = None
        return

    @handle('announceTwitterMessage')
    def announceTwitterMessage(self, text):
        self._announceMessage(text)
        return

    @handle('setTwitterApi')
    def setTwitterApi(self, api):
        self.account.hasAccountChanged()
        self.api = api
        return

    @announceUsingThread
    def _announce(self, text):
        if self.account.hasAccountChanged():
            self.__login()
        if self.api:
            self.api.postUpdate(text)
        return

    def __login(self):
        self.api = None
        if self.account.isValidAccount():
            self.api = TwitterAnnouncer.login(self.account.username(), self.account.password())
            if self.api:
                logging.info('Twitter login with username %s', self.account.username())
            else:
                self.chatLoginFailed()
        return

    def _api(self):
        return self.api


# return  # was bare module-level return

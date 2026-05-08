# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\socialnetworks\FacebookAnnouncer.pyo
# Compiled at: 2009-12-01 03:22:32
import facebook, logging
from client.libs.socialnetworks.BaseAnnouncer import BaseAnnouncer, announceUsingThread
from client.libs.socialnetworks.SocialNetworkAccount import SocialNetworkAccount
from proto.framework.Service import handle

class FacebookAnnouncer(BaseAnnouncer):

    def __init__(self, options):
        self.account = SocialNetworkAccount.makeForFacebook(options)
        BaseAnnouncer.__init__(self, self.account)
        self.fb = None
        self.__login()
        return

    def destroy(self):
        BaseAnnouncer.destroy(self)
        self.account = None
        self.fb = None
        return

    @handle('announceFacebookMessage')
    def announceFacebookMessage(self, text):
        self._announceMessage(text)
        return

    @handle('setFacebookApi')
    def setFacebookApi(self, fb):
        self.account.hasAccountChanged()
        self.fb = fb
        return

    def __isValidAccount(self):
        return self.account.isValidAccount() and self.account.sessionKey()

    def __login(self):
        if self.__isValidAccount():
            self.fb = facebook.Facebook('d8a559f16b32633129f03cc982d6875a', '9825d35695a6b96dc7c3ba797c927a13')
            self.fb.session_key = self.account.sessionKey()
            self.fb.secret = self.account.password()
            userID = self.account.username()
            self.fb.uid = int(userID)
            logging.info('Facebook login for userID %s', userID)
        else:
            self.fb = None
        return

    @announceUsingThread
    def _announce(self, text):
        if self.account.hasAccountChanged():
            self.__login()
        if self.fb:
            self.fb.stream.publish(text)
        return

    def _api(self):
        return self.fb


# return  # was bare module-level return

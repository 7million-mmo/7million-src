# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\socialnetworks\SocialNetworkAccount.pyo
# Compiled at: 2009-12-01 03:22:32
from client.libs.PlayerCharacterRegistry import getOwnPlayer

class SocialNetworkAccount:

    @staticmethod
    def makeForTwitter(options):
        return SocialNetworkAccount(options, 'Twitter')

    @staticmethod
    def makeForFacebook(options):
        return SocialNetworkAccount(options, 'Facebook')

    def __init__(self, options, network):
        self.__options = options
        self.__network = network
        self.keys = [x for x in ['userName', 'password', 'language', 'sessionKey']]
        self.__oldUsername = self.username()
        self.__oldPassword = self.password()
        self.__oldSessionKey = self.sessionKey()
        return

    def isValidAccount(self):
        return self.__oldUsername and self.__oldPassword

    def hasAccountChanged(self):
        username = self.username()
        password = self.password()
        sessionKey = self.sessionKey()
        if username != self.__oldUsername or password != self.__oldPassword or sessionKey != self.__oldSessionKey:
            self.__oldUsername = username
            self.__oldPassword = password
            self.__oldSessionKey = sessionKey
            return True
        else:
            return False
        return

    def network(self):
        return self.__network

    def username(self):
        return self.__decodeOwnPlayerValue(0)

    def password(self):
        return self.__decodeOwnPlayerValue(1)

    def language(self):
        return self.__decodeOwnPlayerValue(2, decodeHex=False, defaultValue='eng')

    def sessionKey(self):
        return self.__decodeOwnPlayerValue(3)

    def __decodeOwnPlayerValue(self, index, decodeHex=True, defaultValue=''):
        playerName = self.__playerName()
        result = defaultValue
        if playerName:
            result = self.__options.localSettings.getValueInChildDict(playerName, self.keys[index], defaultValue)
        if decodeHex:
            return self.__decodeHex(result)
        return result

    def __decodeHex(self, s):
        try:
            return s.decode('hex')
        except:
            return ''

        return

    def __playerName(self):
        ownPlayer = getOwnPlayer()
        if ownPlayer is not None:
            name = ownPlayer.getName()
            if name:
                return name
        return ''


# return  # was bare module-level return

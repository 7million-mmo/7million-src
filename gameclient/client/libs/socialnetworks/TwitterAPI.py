# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\socialnetworks\TwitterAPI.pyo
# Compiled at: 2009-12-01 03:22:32


def makeTwitterAPI():
    import tweepy
    consumer_key = 'mLrlVaVV2L6GOofpQ6Q'
    consumer_secret = 'vTuVmA6rM4ontkUZ7ucm2fi2TAiDYfhTMN8Ve1GwJ1A'
    auth = tweepy.OAuthHandler(consumer_key, consumer_secret)
    api = tweepy.API(auth)
    return TwitterAPI(auth, api)


class TwitterAPI:

    def __init__(self, auth, api):
        self.__auth = auth
        self.__api = api
        return

    def openAuthorizationUrl(self):
        try:
            import webbrowser
            webbrowser.open(self.__auth.get_authorization_url())
            return True
        except:
            return False

        return

    def verifyPin(self, pin):
        try:
            self.__auth.get_access_token(verifier=pin)
            return True
        except:
            return False

        return

    def getAccessToken(self):
        accessToken = self.__auth.access_token
        return (accessToken.key, accessToken.secret)

    def setAccessToken(self, key, secret):
        try:
            self.__auth.set_access_token(key, secret)
            self.__api.user_timeline(count=1)
            return self.__api.verify_credentials()
        except:
            return False

        return

    def postUpdate(self, text):
        self.__api.update_status(status=text[0:140])
        return


# return  # was bare module-level return

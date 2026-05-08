# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: tweepy\models.pyo
# Compiled at: 2009-10-15 17:39:28
from tweepy.error import TweepError

class Model(object):

    def __getstate__(self):
        pickle = {}
        for (k, v) in self.__dict__.items():
            if k == '_api':
                continue
            pickle[k] = v

        return pickle

    @staticmethod
    def _validate(model, attributes):
        missing = []
        for attr in attributes:
            if not hasattr(model, attr):
                missing.append(attr)

        if len(missing) > 0:
            raise TweepError('Missing required attribute(s) %s' % str(missing).strip('[]'))
        return

    def validate(self):
        return


class Status(Model):

    @staticmethod
    def _validate(status):
        Model._validate(status, [
         1, 2, 3, 4, 5, 6, 
         7, 8, 9])
        if hasattr(status, 'user'):
            User._validate(status.user)
        return

    def validate(self):
        Status._validate(self)
        return

    def destroy(self):
        return self._api.destroy_status(self.id)

    def retweet(self):
        return self._api.retweet(self.id)

    def retweets(self):
        return self._api.retweets(self.id)

    def favorite(self):
        return self._api.create_favorite(self.id)


class User(Model):

    @staticmethod
    def _validate(user):
        Model._validate(user, [
         1, 2, 3, 4, 5, 6, 
         7, 8, 9, 
         10, 
         11, 12, 
         13, 14, 
         15, 
         16, 17, 18, 
         19, 
         20, 
         21, 22, 23])
        if hasattr(user, 'status'):
            Status._validate(user.status)
        return

    def validate(self):
        User._validate(self)
        return

    def timeline(self, **kargs):
        return self._api.user_timeline(**kargs)

    def mentions(self, **kargs):
        return self._api.mentions(**kargs)

    def friends(self, **kargs):
        return self._api.friends(self.id, **kargs)

    def followers(self, **kargs):
        return self._api.followers(self.id, **kargs)

    def follow(self):
        self._api.create_friendship(user_id=self.id)
        self.following = True
        return

    def unfollow(self):
        self._api.destroy_friendship(user_id=self.id)
        self.following = False
        return


class DirectMessage(Model):

    def destroy(self):
        return self._api.destroy_direct_message(id=self.id)


class Friendship(Model):
    pass


class SavedSearch(Model):
    pass


class SearchResult(Model):
    pass


class Retweet(Model):
    pass


models = {'status': Status, 
   'user': User, 
   'direct_message': DirectMessage, 
   'friendship': Friendship, 
   'saved_search': SavedSearch, 
   'search_result': SearchResult, 
   'retweet': Retweet}
# return  # was bare module-level return

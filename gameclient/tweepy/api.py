# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: tweepy\api.pyo
# Compiled at: 2009-10-15 17:39:28
import os, mimetypes
from tweepy.binder import bind_api
from tweepy.error import TweepError
from tweepy.auth import BasicAuthHandler, OAuthHandler
from tweepy.parsers import *

class API(object):

    def __init__(self, auth_handler=None, host='twitter.com', cache=None, secure=False, api_root='', validate=True, retry_count=0, retry_delay=0, retry_errors=None):
        self.auth_handler = auth_handler
        self.host = host
        self.api_root = api_root
        self.cache = cache
        self.secure = secure
        self.validate = validate
        self.retry_count = retry_count
        self.retry_delay = retry_delay
        self.retry_errors = retry_errors
        self._username = None
        return

    @staticmethod
    def new(auth='basic', *args, **kargs):
        if auth == 'basic':
            return API(BasicAuthHandler(*args, **kargs))
        elif auth == 'oauth':
            return API(OAuthHandler(*args, **kargs))
        else:
            raise TweepError('Invalid auth type')
        return

    public_timeline = bind_api(path='/statuses/public_timeline.json', parser=parse_statuses, allowed_param=[])
    home_timeline = bind_api(path='/statuses/home_timeline.json', parser=parse_statuses, allowed_param=[
     'since_id', 'max_id', 'count', 'page'], require_auth=True)
    friends_timeline = bind_api(path='/statuses/friends_timeline.json', parser=parse_statuses, allowed_param=[
     'since_id', 'max_id', 'count', 'page'], require_auth=True)
    user_timeline = bind_api(path='/statuses/user_timeline.json', parser=parse_statuses, allowed_param=[
     18, 19, 20, 11, 
     12, 13, 14])
    mentions = bind_api(path='/statuses/mentions.json', parser=parse_statuses, allowed_param=[
     'since_id', 'max_id', 'count', 'page'], require_auth=True)
    retweeted_by_me = bind_api(path='/statuses/retweeted_by_me.json', parser=parse_statuses, allowed_param=[
     'since_id', 'max_id', 'count', 'page'], require_auth=True)
    retweeted_to_me = bind_api(path='/statuses/retweeted_to_me.json', parser=parse_statuses, allowed_param=[
     'since_id', 'max_id', 'count', 'page'], require_auth=True)
    retweets_of_me = bind_api(path='/statuses/retweets_of_me.json', parser=parse_statuses, allowed_param=[
     'since_id', 'max_id', 'count', 'page'], require_auth=True)
    get_status = bind_api(path='/statuses/show.json', parser=parse_status, allowed_param=[
     'id'])
    update_status = bind_api(path='/statuses/update.json', method='POST', parser=parse_status, allowed_param=[
     'status', 'in_reply_to_status_id', 'lat', 'long'], require_auth=True)
    destroy_status = bind_api(path='/statuses/destroy.json', method='DELETE', parser=parse_status, allowed_param=[
     'id'], require_auth=True)
    retweet = bind_api(path='/statuses/retweet/id.json', method='POST', parser=parse_status, allowed_param=[
     'id'], require_auth=True)

    def retweets(self, id, *args, **kargs):
        return bind_api(path='/statuses/retweets/%s.json' % id, parser=parse_retweets, allowed_param=[
         'count'], require_auth=True)(self, *args, **kargs)

    get_user = bind_api(path='/users/show.json', parser=parse_user, allowed_param=[
     'id', 'user_id', 'screen_name'])

    def me(self):
        if self._username is None:
            if self.auth_handler is None:
                raise TweepError('Authentication required')
            try:
                user = bind_api(path='/account/verify_credentials.json', parser=parse_user)(self)
            except TweepError as e:
                raise TweepError('Failed to fetch username: %s' % e)
            else:
                self._username = user.screen_name
        return self.get_user(screen_name=self._username)

    friends = bind_api(path='/statuses/friends.json', parser=parse_users, allowed_param=[
     18, 19, 20, 14, 40])
    followers = bind_api(path='/statuses/followers.json', parser=parse_users, allowed_param=[
     18, 19, 20, 14, 40], require_auth=True)
    direct_messages = bind_api(path='/direct_messages.json', parser=parse_directmessages, allowed_param=[
     'since_id', 'max_id', 'count', 'page'], require_auth=True)
    sent_direct_messages = bind_api(path='/direct_messages/sent.json', parser=parse_directmessages, allowed_param=[
     'since_id', 'max_id', 'count', 'page'], require_auth=True)
    send_direct_message = bind_api(path='/direct_messages/new.json', method='POST', parser=parse_dm, allowed_param=[
     'user', 'text'], require_auth=True)
    destroy_direct_message = bind_api(path='/direct_messages/destroy.json', method='DELETE', parser=parse_dm, allowed_param=[
     'id'], require_auth=True)
    create_friendship = bind_api(path='/friendships/create.json', method='POST', parser=parse_user, allowed_param=[
     'id', 'user_id', 'screen_name', 'follow'], require_auth=True)
    destroy_friendship = bind_api(path='/friendships/destroy.json', method='DELETE', parser=parse_user, allowed_param=[
     'id', 'user_id', 'screen_name'], require_auth=True)
    exists_friendship = bind_api(path='/friendships/exists.json', parser=parse_json, allowed_param=[
     'user_a', 'user_b'])
    show_friendship = bind_api(path='/friendships/show.json', parser=parse_friendship, allowed_param=[
     'source_id', 'source_screen_name',
     'target_id', 'target_screen_name'])
    friends_ids = bind_api(path='/friends/ids.json', parser=parse_ids, allowed_param=[
     'id', 'user_id', 'screen_name', 'cursor'])
    followers_ids = bind_api(path='/followers/ids.json', parser=parse_ids, allowed_param=[
     'id', 'user_id', 'screen_name', 'cursor'])

    def verify_credentials(self):
        try:
            return bind_api(path='/account/verify_credentials.json', parser=parse_return_true, require_auth=True)(self)
        except TweepError:
            return False

        return

    rate_limit_status = bind_api(path='/account/rate_limit_status.json', parser=parse_json)
    set_delivery_device = bind_api(path='/account/update_delivery_device.json', method='POST', allowed_param=[
     'device'], parser=parse_user, require_auth=True)
    update_profile_colors = bind_api(path='/account/update_profile_colors.json', method='POST', parser=parse_user, allowed_param=[
     66, 67, 
     68, 69, 
     70], require_auth=True)

    def update_profile_image(self, filename):
        (headers, post_data) = API._pack_image(filename, 700)
        bind_api(path='/account/update_profile_image.json', method='POST', parser=parse_none, require_auth=True)(self, post_data=post_data, headers=headers)
        return

    def update_profile_background_image(self, filename, *args, **kargs):
        (headers, post_data) = API._pack_image(filename, 800)
        bind_api(path='/account/update_profile_background_image.json', method='POST', parser=parse_none, allowed_param=[
         'tile'], require_auth=True)(self, post_data=post_data, headers=headers)
        return

    update_profile = bind_api(path='/account/update_profile.json', method='POST', parser=parse_user, allowed_param=[
     74, 75, 76, 77, 78], require_auth=True)
    favorites = bind_api(path='/favorites.json', parser=parse_statuses, allowed_param=[
     'id', 'page'])

    def create_favorite(self, id):
        return bind_api(path='/favorites/create/%s.json' % id, method='POST', parser=parse_status, allowed_param=[
         'id'], require_auth=True)(self, id)

    def destroy_favorite(self, id):
        return bind_api(path='/favorites/destroy/%s.json' % id, method='DELETE', parser=parse_status, allowed_param=[
         'id'], require_auth=True)(self, id)

    enable_notifications = bind_api(path='/notifications/follow.json', method='POST', parser=parse_user, allowed_param=[
     'id', 'user_id', 'screen_name'], require_auth=True)
    disable_notifications = bind_api(path='/notifications/leave.json', method='POST', parser=parse_user, allowed_param=[
     'id', 'user_id', 'screen_name'], require_auth=True)
    create_block = bind_api(path='/blocks/create.json', method='POST', parser=parse_user, allowed_param=[
     'id'], require_auth=True)
    destroy_block = bind_api(path='/blocks/destroy.json', method='DELETE', parser=parse_user, allowed_param=[
     'id'], require_auth=True)

    def exists_block(self, *args, **kargs):
        try:
            bind_api(path='/blocks/exists.json', parser=parse_none, allowed_param=[
             'id', 'user_id', 'screen_name'], require_auth=True)(self, *args, **kargs)
        except TweepError:
            return False

        return True

    blocks = bind_api(path='/blocks/blocking.json', parser=parse_users, allowed_param=[
     'page'], require_auth=True)
    blocks_ids = bind_api(path='/blocks/blocking/ids.json', parser=parse_json, require_auth=True)
    report_spam = bind_api(path='/report_spam.json', method='POST', parser=parse_user, allowed_param=[
     'id', 'user_id', 'screen_name'], require_auth=True)
    saved_searches = bind_api(path='/saved_searches.json', parser=parse_saved_searches, require_auth=True)

    def get_saved_search(self, id):
        return bind_api(path='/saved_searches/show/%s.json' % id, parser=parse_saved_search, require_auth=True)(self)

    create_saved_search = bind_api(path='/saved_searches/create.json', method='POST', parser=parse_saved_search, allowed_param=[
     'query'], require_auth=True)

    def destroy_saved_search(self, id):
        return bind_api(path='/saved_searches/destroy/%s.json' % id, method='DELETE', parser=parse_saved_search, allowed_param=[
         'id'], require_auth=True)(self)

    def test(self):
        try:
            return bind_api(path='/help/test.json', parser=parse_return_true)(self)
        except TweepError:
            return False

        return

    def search(self, *args, **kargs):
        return bind_api(host='search.' + self.host, path='/search.json', parser=parse_search_results, allowed_param=[
         7, 8, 9, 10, 11, 12, 13, 14])(self, *args, **kargs)

    search.pagination_mode = 'page'

    def trends(self):
        return bind_api(host='search.' + self.host, path='/trends.json', parser=parse_json)(self)

    def trends_current(self, *args, **kargs):
        return bind_api(host='search.' + self.host, path='/trends/current.json', parser=parse_json, allowed_param=[
         'exclude'])(self, *args, **kargs)

    def trends_daily(self, *args, **kargs):
        return bind_api(host='search.' + self.host, path='/trends/daily.json', parser=parse_json, allowed_param=[
         'date', 'exclude'])(self, *args, **kargs)

    def trends_weekly(self, *args, **kargs):
        return bind_api(host='search.' + self.host, path='/trends/weekly.json', parser=parse_json, allowed_param=[
         'date', 'exclude'])(self, *args, **kargs)

    @staticmethod
    def _pack_image(filename, max_size):
        try:
            if os.path.getsize(filename) > max_size * 1024:
                raise TweepError('File is too big, must be less than 700kb.')
        except os.error as e:
            raise TweepError('Unable to access file')

        file_type = mimetypes.guess_type(filename)
        if file_type is None:
            raise TweepError('Could not determine file type')
        file_type = file_type[0]
        if file_type not in ('image/gif', 'image/jpeg', 'image/png'):
            raise TweepError('Invalid file type for image: %s' % file_type)
        fp = open(filename, 'rb')
        BOUNDARY = 'Tw3ePy'
        body = []
        body.append('--' + BOUNDARY)
        body.append('Content-Disposition: form-data; name="image"; filename="%s"' % filename)
        body.append('Content-Type: %s' % file_type)
        body.append('')
        body.append(fp.read())
        body.append('--' + BOUNDARY + '--')
        body.append('')
        fp.close()
        body = ('\r\n').join(body)
        headers = {'Content-Type': 'multipart/form-data; boundary=Tw3ePy', 
           'Content-Length': (len(body))}
        return (
         headers, body)


# return  # was bare module-level return

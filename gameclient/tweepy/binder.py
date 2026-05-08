# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: tweepy\binder.pyo
# Compiled at: 2009-10-15 17:39:28
import httplib, urllib, time
from tweepy.parsers import parse_error
from tweepy.error import TweepError
try:
    import json
except ImportError:
    try:
        import simplejson as json
    except ImportError:
        try:
            from django.utils import simplejson as json
        except ImportError:
            raise ImportError("Can't load a json library")

def bind_api(path, parser, allowed_param=[], method='GET', require_auth=False, timeout=None, host=None):

    def _call(api, *args, **kargs):
        if require_auth and not api.auth_handler:
            raise TweepError('Authentication required!')
        post_data = kargs.pop('post_data', None)
        retry_count = kargs.pop('retry_count', api.retry_count)
        retry_delay = kargs.pop('retry_delay', api.retry_delay)
        retry_errors = kargs.pop('retry_errors', api.retry_errors)
        headers = kargs.pop('headers', {})
        if allowed_param:
            parameters = {}
            for (idx, arg) in enumerate(args):
                if isinstance(arg, unicode):
                    arg = arg.encode('utf-8')
                try:
                    parameters[allowed_param[idx]] = arg
                except IndexError:
                    raise TweepError('Too many parameters supplied!')

            for (k, arg) in kargs.items():
                if arg is None:
                    continue
                if k in parameters:
                    raise TweepError('Multiple values for parameter %s supplied!' % k)
                if k not in allowed_param:
                    raise TweepError('Invalid parameter %s supplied!' % k)
                if isinstance(arg, unicode):
                    arg = arg.encode('utf-8')
                parameters[k] = arg

        elif len(args) > 0 or len(kargs) > 0:
            raise TweepError('This method takes no parameters!')
        parameters = None
        if parameters:
            url = '%s?%s' % (api.api_root + path, urllib.urlencode(parameters))
        else:
            url = api.api_root + path
        if api.cache and method == 'GET':
            cache_result = api.cache.get(url, timeout)
            if cache_result:
                if isinstance(cache_result, list):
                    for result in cache_result:
                        result._api = api

                else:
                    cache_result._api = api
                return cache_result
        if api.secure:
            scheme = 'https://'
        else:
            scheme = 'http://'
        _host = host or api.host
        retries_performed = 0
        while retries_performed < retry_count + 1:
            if api.secure:
                conn = httplib.HTTPSConnection(_host)
            else:
                conn = httplib.HTTPConnection(_host)
            if api.auth_handler:
                api.auth_handler.apply_auth(scheme + _host + url, method, headers, parameters)
            try:
                conn.request(method, url, headers=headers, body=post_data)
            except Exception as e:
                raise TweepError('Failed to send request: %s' % e)

            resp = conn.getresponse()
            if retry_errors is None:
                if resp.status == 200:
                    break
            elif resp.status not in retry_errors:
                break
            time.sleep(retry_delay)
            retries_performed += 1

        api.last_response = resp
        if resp.status != 200:
            try:
                error_msg = parse_error(json.loads(resp.read()))
            except Exception:
                error_msg = 'Twitter error response: status code = %s' % resp.status
            else:
                raise TweepError(error_msg)
        try:
            jobject = json.loads(resp.read())
        except Exception as e:
            raise TweepError('Failed to parse json: %s' % e)

        if isinstance(jobject, dict):
            next_cursor = jobject.get('next_cursor')
            prev_cursor = jobject.get('previous_cursor')
        else:
            next_cursor = None
            prev_cursor = None
        try:
            if next_cursor is not None and prev_cursor is not None:
                out = (
                 parser(jobject, api), next_cursor, prev_cursor)
            else:
                out = parser(jobject, api)
        except Exception as e:
            raise TweepError('Failed to parse response: %s' % e)

        conn.close()
        if api.validate:
            if isinstance(out, list) and len(out) > 0:
                if hasattr(out[0], 'validate'):
                    for result in out:
                        result.validate()

            elif hasattr(out, 'validate'):
                out.validate()
        if api.cache and method == 'GET':
            api.cache.store(url, out)
        return out

    if 'cursor' in allowed_param:
        _call.pagination_mode = 'cursor'
    elif 'page' in allowed_param:
        _call.pagination_mode = 'page'
    return _call


# return  # was bare module-level return

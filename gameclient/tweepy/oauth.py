# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: tweepy\oauth.pyo
# Compiled at: 2009-10-15 17:39:28
import cgi, urllib, time, random, urlparse, hmac, binascii
VERSION = '1.0'
HTTP_METHOD = 'GET'
SIGNATURE_METHOD = 'PLAINTEXT'

class OAuthError(RuntimeError):

    def __init__(self, message='OAuth error occured.'):
        self.message = message
        return


def build_authenticate_header(realm=''):
    return {'WWW-Authenticate': ('OAuth realm="%s"' % realm)}


def escape(s):
    return urllib.quote(s, safe='~')


def _utf8_str(s):
    if isinstance(s, unicode):
        return s.encode('utf-8')
    else:
        return str(s)
    return


def generate_timestamp():
    return int(time.time())


def generate_nonce(length=8):
    return ('').join([i for i in range(length)])


def generate_verifier(length=8):
    return ('').join([i for i in range(length)])


class OAuthConsumer(object):
    key = None
    secret = None

    def __init__(self, key, secret):
        self.key = key
        self.secret = secret
        return


class OAuthToken(object):
    key = None
    secret = None
    callback = None
    callback_confirmed = None
    verifier = None

    def __init__(self, key, secret):
        self.key = key
        self.secret = secret
        return

    def set_callback(self, callback):
        self.callback = callback
        self.callback_confirmed = 'true'
        return

    def set_verifier(self, verifier=None):
        if verifier is not None:
            self.verifier = verifier
        else:
            self.verifier = generate_verifier()
        return

    def get_callback_url(self):
        if self.callback and self.verifier:
            parts = urlparse.urlparse(self.callback)
            (scheme, netloc, path, params, query, fragment) = parts[:6]
            if query:
                query = '%s&oauth_verifier=%s' % (query, self.verifier)
            else:
                query = 'oauth_verifier=%s' % self.verifier
            return urlparse.urlunparse((scheme, netloc, path, params,
             query, fragment))
        return self.callback

    def to_string(self):
        data = {'oauth_token': (self.key), 
           'oauth_token_secret': (self.secret)}
        if self.callback_confirmed is not None:
            data['oauth_callback_confirmed'] = self.callback_confirmed
        return urllib.urlencode(data)

    def from_string(s):
        params = cgi.parse_qs(s, keep_blank_values=False)
        key = params['oauth_token'][0]
        secret = params['oauth_token_secret'][0]
        token = OAuthToken(key, secret)
        try:
            token.callback_confirmed = params['oauth_callback_confirmed'][0]
        except KeyError:
            pass

        return token

    from_string = staticmethod(from_string)

    def __str__(self):
        return self.to_string()


class OAuthRequest(object):
    parameters = None
    http_method = HTTP_METHOD
    http_url = None
    version = VERSION

    def __init__(self, http_method=HTTP_METHOD, http_url=None, parameters=None):
        self.http_method = http_method
        self.http_url = http_url
        self.parameters = parameters or {}
        return

    def set_parameter(self, parameter, value):
        self.parameters[parameter] = value
        return

    def get_parameter(self, parameter):
        try:
            return self.parameters[parameter]
        except:
            raise OAuthError('Parameter not found: %s' % parameter)

        return

    def _get_timestamp_nonce(self):
        return (
         self.get_parameter('oauth_timestamp'),
         self.get_parameter('oauth_nonce'))

    def get_nonoauth_parameters(self):
        parameters = {}
        for (k, v) in self.parameters.iteritems():
            if k.find('oauth_') < 0:
                parameters[k] = v

        return parameters

    def to_header(self, realm=''):
        auth_header = 'OAuth realm="%s"' % realm
        if self.parameters:
            for (k, v) in self.parameters.iteritems():
                if k[:6] == 'oauth_':
                    auth_header += ', %s="%s"' % (k, escape(str(v)))

        return {'Authorization': auth_header}

    def to_postdata(self):
        return ('&').join([k for (k, v) in self.parameters.iteritems()])

    def to_url(self):
        return '%s?%s' % (self.get_normalized_http_url(), self.to_postdata())

    def get_normalized_parameters(self):
        params = self.parameters
        try:
            del params['oauth_signature']
        except:
            pass

        key_values = [k for (k, v) in params.items()]
        key_values.sort()
        return ('&').join([_[2] for (k, v) in key_values])

    def get_normalized_http_method(self):
        return self.http_method.upper()

    def get_normalized_http_url(self):
        parts = urlparse.urlparse(self.http_url)
        (scheme, netloc, path) = parts[:3]
        if scheme == 'http' and netloc[-3:] == ':80':
            netloc = netloc[:-3]
        elif scheme == 'https' and netloc[-4:] == ':443':
            netloc = netloc[:-4]
        return '%s://%s%s' % (scheme, netloc, path)

    def sign_request(self, signature_method, consumer, token):
        self.set_parameter('oauth_signature_method', signature_method.get_name())
        self.set_parameter('oauth_signature', self.build_signature(signature_method, consumer, token))
        return

    def build_signature(self, signature_method, consumer, token):
        return signature_method.build_signature(self, consumer, token)

    def from_request(http_method, http_url, headers=None, parameters=None, query_string=None):
        if parameters is None:
            parameters = {}
        if headers and 'Authorization' in headers:
            auth_header = headers['Authorization']
            if auth_header[:6] == 'OAuth ':
                auth_header = auth_header[6:]
                try:
                    header_params = OAuthRequest._split_header(auth_header)
                    parameters.update(header_params)
                except:
                    raise OAuthError('Unable to parse OAuth parameters from Authorization header.')

        if query_string:
            query_params = OAuthRequest._split_url_string(query_string)
            parameters.update(query_params)
        param_str = urlparse.urlparse(http_url)[4]
        url_params = OAuthRequest._split_url_string(param_str)
        parameters.update(url_params)
        if parameters:
            return OAuthRequest(http_method, http_url, parameters)
        return

    from_request = staticmethod(from_request)

    def from_consumer_and_token(oauth_consumer, token=None, callback=None, verifier=None, http_method=HTTP_METHOD, http_url=None, parameters=None):
        if not parameters:
            parameters = {}
        defaults = {'oauth_consumer_key': (oauth_consumer.key), 'oauth_timestamp': (generate_timestamp()), 
           'oauth_nonce': (generate_nonce()), 
           'oauth_version': (OAuthRequest.version)}
        defaults.update(parameters)
        parameters = defaults
        if token:
            parameters['oauth_token'] = token.key
            if token.callback:
                parameters['oauth_callback'] = token.callback
            if verifier:
                parameters['oauth_verifier'] = verifier
        elif callback:
            parameters['oauth_callback'] = callback
        return OAuthRequest(http_method, http_url, parameters)

    from_consumer_and_token = staticmethod(from_consumer_and_token)

    def from_token_and_callback(token, callback=None, http_method=HTTP_METHOD, http_url=None, parameters=None):
        if not parameters:
            parameters = {}
        parameters['oauth_token'] = token.key
        if callback:
            parameters['oauth_callback'] = callback
        return OAuthRequest(http_method, http_url, parameters)

    from_token_and_callback = staticmethod(from_token_and_callback)

    def _split_header(header):
        params = {}
        parts = header.split(',')
        for param in parts:
            if param.find('realm') > -1:
                continue
            param = param.strip()
            param_parts = param.split('=', 1)
            params[param_parts[0]] = urllib.unquote(param_parts[1].strip('"'))

        return params

    _split_header = staticmethod(_split_header)

    def _split_url_string(param_str):
        parameters = cgi.parse_qs(param_str, keep_blank_values=False)
        for (k, v) in parameters.iteritems():
            parameters[k] = urllib.unquote(v[0])

        return parameters

    _split_url_string = staticmethod(_split_url_string)


class OAuthServer(object):
    timestamp_threshold = 300
    version = VERSION
    signature_methods = None
    data_store = None

    def __init__(self, data_store=None, signature_methods=None):
        self.data_store = data_store
        self.signature_methods = signature_methods or {}
        return

    def set_data_store(self, data_store):
        self.data_store = data_store
        return

    def get_data_store(self):
        return self.data_store

    def add_signature_method(self, signature_method):
        self.signature_methods[signature_method.get_name()] = signature_method
        return self.signature_methods

    def fetch_request_token(self, oauth_request):
        try:
            token = self._get_token(oauth_request, 'request')
        except OAuthError:
            version = self._get_version(oauth_request)
            consumer = self._get_consumer(oauth_request)
            try:
                callback = self.get_callback(oauth_request)
            except OAuthError:
                callback = None
            else:
                self._check_signature(oauth_request, consumer, None)
                token = self.data_store.fetch_request_token(consumer, callback)

        return token

    def fetch_access_token(self, oauth_request):
        version = self._get_version(oauth_request)
        consumer = self._get_consumer(oauth_request)
        try:
            verifier = self._get_verifier(oauth_request)
        except OAuthError:
            verifier = None

        token = self._get_token(oauth_request, 'request')
        self._check_signature(oauth_request, consumer, token)
        new_token = self.data_store.fetch_access_token(consumer, token, verifier)
        return new_token

    def verify_request(self, oauth_request):
        version = self._get_version(oauth_request)
        consumer = self._get_consumer(oauth_request)
        token = self._get_token(oauth_request, 'access')
        self._check_signature(oauth_request, consumer, token)
        parameters = oauth_request.get_nonoauth_parameters()
        return (consumer, token, parameters)

    def authorize_token(self, token, user):
        return self.data_store.authorize_request_token(token, user)

    def get_callback(self, oauth_request):
        return oauth_request.get_parameter('oauth_callback')

    def build_authenticate_header(self, realm=''):
        return {'WWW-Authenticate': ('OAuth realm="%s"' % realm)}

    def _get_version(self, oauth_request):
        try:
            version = oauth_request.get_parameter('oauth_version')
        except:
            version = VERSION

        if version and version != self.version:
            raise OAuthError('OAuth version %s not supported.' % str(version))
        return version

    def _get_signature_method(self, oauth_request):
        try:
            signature_method = oauth_request.get_parameter('oauth_signature_method')
        except:
            signature_method = SIGNATURE_METHOD

        try:
            signature_method = self.signature_methods[signature_method]
        except:
            signature_method_names = (', ').join(self.signature_methods.keys())
            raise OAuthError('Signature method %s not supported try one of the following: %s' % (
             signature_method, signature_method_names))

        return signature_method

    def _get_consumer(self, oauth_request):
        consumer_key = oauth_request.get_parameter('oauth_consumer_key')
        consumer = self.data_store.lookup_consumer(consumer_key)
        if not consumer:
            raise OAuthError('Invalid consumer.')
        return consumer

    def _get_token(self, oauth_request, token_type='access'):
        token_field = oauth_request.get_parameter('oauth_token')
        token = self.data_store.lookup_token(token_type, token_field)
        if not token:
            raise OAuthError('Invalid %s token: %s' % (token_type, token_field))
        return token

    def _get_verifier(self, oauth_request):
        return oauth_request.get_parameter('oauth_verifier')

    def _check_signature(self, oauth_request, consumer, token):
        (timestamp, nonce) = oauth_request._get_timestamp_nonce()
        self._check_timestamp(timestamp)
        self._check_nonce(consumer, token, nonce)
        signature_method = self._get_signature_method(oauth_request)
        try:
            signature = oauth_request.get_parameter('oauth_signature')
        except:
            raise OAuthError('Missing signature.')

        valid_sig = signature_method.check_signature(oauth_request, consumer, token, signature)
        if not valid_sig:
            (key, base) = signature_method.build_signature_base_string(oauth_request, consumer, token)
            raise OAuthError('Invalid signature. Expected signature base string: %s' % base)
        built = signature_method.build_signature(oauth_request, consumer, token)
        return

    def _check_timestamp(self, timestamp):
        timestamp = int(timestamp)
        now = int(time.time())
        lapsed = now - timestamp
        if lapsed > self.timestamp_threshold:
            raise OAuthError('Expired timestamp: given %d and now %s has a greater difference than threshold %d' % (
             timestamp, now, self.timestamp_threshold))
        return

    def _check_nonce(self, consumer, token, nonce):
        nonce = self.data_store.lookup_nonce(consumer, token, nonce)
        if nonce:
            raise OAuthError('Nonce already used: %s' % str(nonce))
        return


class OAuthClient(object):
    consumer = None
    token = None

    def __init__(self, oauth_consumer, oauth_token):
        self.consumer = oauth_consumer
        self.token = oauth_token
        return

    def get_consumer(self):
        return self.consumer

    def get_token(self):
        return self.token

    def fetch_request_token(self, oauth_request):
        raise NotImplementedError
        return

    def fetch_access_token(self, oauth_request):
        raise NotImplementedError
        return

    def access_resource(self, oauth_request):
        raise NotImplementedError
        return


class OAuthDataStore(object):

    def lookup_consumer(self, key):
        raise NotImplementedError
        return

    def lookup_token(self, oauth_consumer, token_type, token_token):
        raise NotImplementedError
        return

    def lookup_nonce(self, oauth_consumer, oauth_token, nonce):
        raise NotImplementedError
        return

    def fetch_request_token(self, oauth_consumer, oauth_callback):
        raise NotImplementedError
        return

    def fetch_access_token(self, oauth_consumer, oauth_token, oauth_verifier):
        raise NotImplementedError
        return

    def authorize_request_token(self, oauth_token, user):
        raise NotImplementedError
        return


class OAuthSignatureMethod(object):

    def get_name(self):
        raise NotImplementedError
        return

    def build_signature_base_string(self, oauth_request, oauth_consumer, oauth_token):
        raise NotImplementedError
        return

    def build_signature(self, oauth_request, oauth_consumer, oauth_token):
        raise NotImplementedError
        return

    def check_signature(self, oauth_request, consumer, token, signature):
        built = self.build_signature(oauth_request, consumer, token)
        return built == signature


class OAuthSignatureMethod_HMAC_SHA1(OAuthSignatureMethod):

    def get_name(self):
        return 'HMAC-SHA1'

    def build_signature_base_string(self, oauth_request, consumer, token):
        sig = (
         escape(oauth_request.get_normalized_http_method()),
         escape(oauth_request.get_normalized_http_url()),
         escape(oauth_request.get_normalized_parameters()))
        key = '%s&' % escape(consumer.secret)
        if token:
            key += escape(token.secret)
        raw = ('&').join(sig)
        return (key, raw)

    def build_signature(self, oauth_request, consumer, token):
        (key, raw) = self.build_signature_base_string(oauth_request, consumer, token)
        try:
            import hashlib
            hashed = hmac.new(key, raw, hashlib.sha1)
        except:
            import sha
            hashed = hmac.new(key, raw, sha)

        return binascii.b2a_base64(hashed.digest())[:-1]


class OAuthSignatureMethod_PLAINTEXT(OAuthSignatureMethod):

    def get_name(self):
        return 'PLAINTEXT'

    def build_signature_base_string(self, oauth_request, consumer, token):
        sig = '%s&' % escape(consumer.secret)
        if token:
            sig = sig + escape(token.secret)
        return (
         sig, sig)

    def build_signature(self, oauth_request, consumer, token):
        (key, raw) = self.build_signature_base_string(oauth_request, consumer, token)
        return key


# return  # was bare module-level return

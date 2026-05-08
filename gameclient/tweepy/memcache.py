# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: tweepy\memcache.pyo
# Compiled at: 2009-10-15 17:39:28
import sys, socket, time, os, re, types
try:
    import cPickle as pickle
except ImportError:
    import pickle

try:
    from zlib import compress, decompress
    _supports_compress = True
except ImportError:
    _supports_compress = False

    def decompress(val):
        raise _Error("received compressed data but I don't support compession (import error)")
        return


try:
    from cStringIO import StringIO
except ImportError:
    from StringIO import StringIO

from binascii import crc32
serverHashFunction = crc32
__author__ = 'Evan Martin <martine@danga.com>'
__version__ = '1.44'
__copyright__ = 'Copyright (C) 2003 Danga Interactive'
__license__ = 'Python'
SERVER_MAX_KEY_LENGTH = 250
SERVER_MAX_VALUE_LENGTH = 1024 * 1024

class _Error(Exception):
    pass


try:
    from threading import local
except ImportError:

    class local(object):
        pass


class Client(local):
    _FLAG_PICKLE = 1
    _FLAG_INTEGER = 2
    _FLAG_LONG = 4
    _FLAG_COMPRESSED = 8
    _SERVER_RETRIES = 10

    class MemcachedKeyError(Exception):
        pass

    class MemcachedKeyLengthError(MemcachedKeyError):
        pass

    class MemcachedKeyCharacterError(MemcachedKeyError):
        pass

    class MemcachedKeyNoneError(MemcachedKeyError):
        pass

    class MemcachedKeyTypeError(MemcachedKeyError):
        pass

    class MemcachedStringEncodingError(Exception):
        pass

    def __init__(self, servers, debug=0, pickleProtocol=0, pickler=pickle.Pickler, unpickler=pickle.Unpickler, pload=None, pid=None):
        local.__init__(self)
        self.set_servers(servers)
        self.debug = debug
        self.stats = {}
        self.pickleProtocol = pickleProtocol
        self.pickler = pickler
        self.unpickler = unpickler
        self.persistent_load = pload
        self.persistent_id = pid
        file = StringIO()
        try:
            pickler = self.pickler(file, protocol=self.pickleProtocol)
            self.picklerIsKeyword = True
        except TypeError:
            self.picklerIsKeyword = False

        return

    def set_servers(self, servers):
        self.servers = [s for s in servers]
        self._init_buckets()
        return

    def get_stats(self):
        data = []
        for s in self.servers:
            if not s.connect():
                continue
            if s.family == socket.AF_INET:
                name = '%s:%s (%s)' % (s.ip, s.port, s.weight)
            else:
                name = 'unix:%s (%s)' % (s.address, s.weight)
            s.send_cmd('stats')
            serverData = {}
            data.append((name, serverData))
            readline = s.readline
            while 1:
                line = readline()
                if not line or line.strip() == 'END':
                    break
                stats = line.split(' ', 2)
                serverData[stats[1]] = stats[2]

        return data

    def get_slabs(self):
        data = []
        for s in self.servers:
            if not s.connect():
                continue
            if s.family == socket.AF_INET:
                name = '%s:%s (%s)' % (s.ip, s.port, s.weight)
            else:
                name = 'unix:%s (%s)' % (s.address, s.weight)
            serverData = {}
            data.append((name, serverData))
            s.send_cmd('stats items')
            readline = s.readline
            while 1:
                line = readline()
                if not line or line.strip() == 'END':
                    break
                item = line.split(' ', 2)
                slab = item[1].split(':', 2)
                if slab[1] not in serverData:
                    serverData[slab[1]] = {}
                serverData[slab[1]][slab[2]] = item[2]

        return data

    def flush_all(self):
        for s in self.servers:
            if not s.connect():
                continue
            s.send_cmd('flush_all')
            s.expect('OK')

        return

    def debuglog(self, str):
        if self.debug:
            sys.stderr.write('MemCached: %s\n' % str)
        return

    def _statlog(self, func):
        if func not in self.stats:
            self.stats[func] = 1
        else:
            self.stats[func] += 1
        return

    def forget_dead_hosts(self):
        for s in self.servers:
            s.deaduntil = 0

        return

    def _init_buckets(self):
        self.buckets = []
        for server in self.servers:
            for i in range(server.weight):
                self.buckets.append(server)

        return

    def _get_server(self, key):
        if type(key) == types.TupleType:
            (serverhash, key) = key
        else:
            serverhash = serverHashFunction(key)
        for i in range(Client._SERVER_RETRIES):
            server = self.buckets[serverhash % len(self.buckets)]
            if server.connect():
                return (server, key)
            serverhash = serverHashFunction(str(serverhash) + str(i))

        return (None, None)

    def disconnect_all(self):
        for s in self.servers:
            s.close_socket()

        return

    def delete_multi(self, keys, time=0, key_prefix=''):
        self._statlog('delete_multi')
        (server_keys, prefixed_to_orig_key) = self._map_and_prefix_keys(keys, key_prefix)
        dead_servers = []
        rc = 1
        for server in server_keys.iterkeys():
            bigcmd = []
            write = bigcmd.append
            if time != None:
                for key in server_keys[server]:
                    write('delete %s %d\r\n' % (key, time))

            else:
                for key in server_keys[server]:
                    write('delete %s\r\n' % key)

            try:
                server.send_cmds(('').join(bigcmd))
            except socket.error as msg:
                rc = 0
                if type(msg) is types.TupleType:
                    msg = msg[1]
                server.mark_dead(msg)
                dead_servers.append(server)

        for server in dead_servers:
            del server_keys[server]

        notstored = []
        for (server, keys) in server_keys.iteritems():
            try:
                for key in keys:
                    server.expect('DELETED')

            except socket.error as msg:
                if type(msg) is types.TupleType:
                    msg = msg[1]
                server.mark_dead(msg)
                rc = 0

        return rc

    def delete(self, key, time=0):
        check_key(key)
        (server, key) = self._get_server(key)
        if not server:
            return 0
        self._statlog('delete')
        if time != None:
            cmd = 'delete %s %d' % (key, time)
        else:
            cmd = 'delete %s' % key
        try:
            server.send_cmd(cmd)
            server.expect('DELETED')
        except socket.error as msg:
            if type(msg) is types.TupleType:
                msg = msg[1]
            server.mark_dead(msg)
            return 0

        return 1

    def incr(self, key, delta=1):
        return self._incrdecr('incr', key, delta)

    def decr(self, key, delta=1):
        return self._incrdecr('decr', key, delta)

    def _incrdecr(self, cmd, key, delta):
        check_key(key)
        (server, key) = self._get_server(key)
        if not server:
            return 0
        self._statlog(cmd)
        cmd = '%s %s %d' % (cmd, key, delta)
        try:
            server.send_cmd(cmd)
            line = server.readline()
            return int(line)
        except socket.error as msg:
            if type(msg) is types.TupleType:
                msg = msg[1]
            server.mark_dead(msg)
            return

        return

    def add(self, key, val, time=0, min_compress_len=0):
        return self._set('add', key, val, time, min_compress_len)

    def append(self, key, val, time=0, min_compress_len=0):
        return self._set('append', key, val, time, min_compress_len)

    def prepend(self, key, val, time=0, min_compress_len=0):
        return self._set('prepend', key, val, time, min_compress_len)

    def replace(self, key, val, time=0, min_compress_len=0):
        return self._set('replace', key, val, time, min_compress_len)

    def set(self, key, val, time=0, min_compress_len=0):
        return self._set('set', key, val, time, min_compress_len)

    def _map_and_prefix_keys(self, key_iterable, key_prefix):
        key_extra_len = len(key_prefix)
        if key_prefix:
            check_key(key_prefix)
        server_keys = {}
        prefixed_to_orig_key = {}
        for orig_key in key_iterable:
            if type(orig_key) is types.TupleType:
                str_orig_key = str(orig_key[1])
                (server, key) = self._get_server((orig_key[0], key_prefix + str_orig_key))
            else:
                str_orig_key = str(orig_key)
                (server, key) = self._get_server(key_prefix + str_orig_key)
            check_key(str_orig_key, key_extra_len=key_extra_len)
            if not server:
                continue
            if server not in server_keys:
                server_keys[server] = []
            server_keys[server].append(key)
            prefixed_to_orig_key[key] = orig_key

        return (server_keys, prefixed_to_orig_key)

    def set_multi(self, mapping, time=0, key_prefix='', min_compress_len=0):
        self._statlog('set_multi')
        (server_keys, prefixed_to_orig_key) = self._map_and_prefix_keys(mapping.iterkeys(), key_prefix)
        dead_servers = []
        for server in server_keys.iterkeys():
            bigcmd = []
            write = bigcmd.append
            try:
                for key in server_keys[server]:
                    store_info = self._val_to_store_info(mapping[prefixed_to_orig_key[key]], min_compress_len)
                    write('set %s %d %d %d\r\n%s\r\n' % (key, store_info[0], time, store_info[1], store_info[2]))

                server.send_cmds(('').join(bigcmd))
            except socket.error as msg:
                if type(msg) is types.TupleType:
                    msg = msg[1]
                server.mark_dead(msg)
                dead_servers.append(server)

        for server in dead_servers:
            del server_keys[server]

        if not server_keys:
            return mapping.keys()
        notstored = []
        for (server, keys) in server_keys.iteritems():
            try:
                for key in keys:
                    line = server.readline()
                    if line == 'STORED':
                        continue
                    else:
                        notstored.append(prefixed_to_orig_key[key])

            except (_Error, socket.error) as msg:
                if type(msg) is types.TupleType:
                    msg = msg[1]
                server.mark_dead(msg)

        return notstored

    def _val_to_store_info(self, val, min_compress_len):
        flags = 0
        if isinstance(val, str):
            pass
        elif isinstance(val, int):
            flags |= Client._FLAG_INTEGER
            val = '%d' % val
            min_compress_len = 0
        elif isinstance(val, long):
            flags |= Client._FLAG_LONG
            val = '%d' % val
            min_compress_len = 0
        else:
            flags |= Client._FLAG_PICKLE
            file = StringIO()
            if self.picklerIsKeyword:
                pickler = self.pickler(file, protocol=self.pickleProtocol)
            else:
                pickler = self.pickler(file, self.pickleProtocol)
            if self.persistent_id:
                pickler.persistent_id = self.persistent_id
            pickler.dump(val)
            val = file.getvalue()
        lv = len(val)
        if min_compress_len and _supports_compress and lv > min_compress_len:
            comp_val = compress(val)
            if len(comp_val) < lv:
                flags |= Client._FLAG_COMPRESSED
                val = comp_val
        if len(val) >= SERVER_MAX_VALUE_LENGTH:
            return 0
        return (
         flags, len(val), val)

    def _set(self, cmd, key, val, time, min_compress_len=0):
        check_key(key)
        (server, key) = self._get_server(key)
        if not server:
            return 0
        self._statlog(cmd)
        store_info = self._val_to_store_info(val, min_compress_len)
        if not store_info:
            return 0
        fullcmd = '%s %s %d %d %d\r\n%s' % (cmd, key, store_info[0], time, store_info[1], store_info[2])
        try:
            server.send_cmd(fullcmd)
            return server.expect('STORED') == 'STORED'
        except socket.error as msg:
            if type(msg) is types.TupleType:
                msg = msg[1]
            server.mark_dead(msg)

        return 0

    def get(self, key):
        check_key(key)
        (server, key) = self._get_server(key)
        if not server:
            return
        self._statlog('get')
        try:
            server.send_cmd('get %s' % key)
            (rkey, flags, rlen) = self._expectvalue(server)
            if not rkey:
                return
            value = self._recv_value(server, flags, rlen)
            server.expect('END')
        except (_Error, socket.error) as msg:
            if type(msg) is types.TupleType:
                msg = msg[1]
            server.mark_dead(msg)
            return

        return value

    def get_multi(self, keys, key_prefix=''):
        self._statlog('get_multi')
        (server_keys, prefixed_to_orig_key) = self._map_and_prefix_keys(keys, key_prefix)
        dead_servers = []
        for server in server_keys.iterkeys():
            try:
                server.send_cmd('get %s' % (' ').join(server_keys[server]))
            except socket.error as msg:
                if type(msg) is types.TupleType:
                    msg = msg[1]
                server.mark_dead(msg)
                dead_servers.append(server)

        for server in dead_servers:
            del server_keys[server]

        retvals = {}
        for server in server_keys.iterkeys():
            try:
                line = server.readline()
                while line and line != 'END':
                    (rkey, flags, rlen) = self._expectvalue(server, line)
                    if rkey is not None:
                        val = self._recv_value(server, flags, rlen)
                        retvals[prefixed_to_orig_key[rkey]] = val
                    line = server.readline()

            except (_Error, socket.error) as msg:
                if type(msg) is types.TupleType:
                    msg = msg[1]
                server.mark_dead(msg)

        return retvals

    def _expectvalue(self, server, line=None):
        if not line:
            line = server.readline()
        if line[:5] == 'VALUE':
            (resp, rkey, flags, len) = line.split()
            flags = int(flags)
            rlen = int(len)
            return (rkey, flags, rlen)
        else:
            return (None, None, None)
        return

    def _recv_value(self, server, flags, rlen):
        rlen += 2
        buf = server.recv(rlen)
        if len(buf) != rlen:
            raise _Error('received %d bytes when expecting %d' % (len(buf), rlen))
        if len(buf) == rlen:
            buf = buf[:-2]
        if flags & Client._FLAG_COMPRESSED:
            buf = decompress(buf)
        if flags == 0 or flags == Client._FLAG_COMPRESSED:
            val = buf
        elif flags & Client._FLAG_INTEGER:
            val = int(buf)
        elif flags & Client._FLAG_LONG:
            val = long(buf)
        elif flags & Client._FLAG_PICKLE:
            try:
                file = StringIO(buf)
                unpickler = self.unpickler(file)
                if self.persistent_load:
                    unpickler.persistent_load = self.persistent_load
                val = unpickler.load()
            except Exception as e:
                self.debuglog('Pickle error: %s\n' % e)
                val = None

        else:
            self.debuglog('unknown flags on get: %x\n' % flags)
        return val


class _Host():
    _DEAD_RETRY = 30
    _SOCKET_TIMEOUT = 3

    def __init__(self, host, debugfunc=None):
        if isinstance(host, types.TupleType):
            (host, self.weight) = host
        else:
            self.weight = 1
        m = re.match('^(?P<proto>unix):(?P<path>.*)$', host)
        if not m:
            m = re.match('^(?P<proto>inet):(?P<host>[^:]+)(:(?P<port>[0-9]+))?$', host)
        if not m:
            m = re.match('^(?P<host>[^:]+):(?P<port>[0-9]+)$', host)
        if not m:
            raise ValueError('Unable to parse connection string: "%s"' % host)
        hostData = m.groupdict()
        if hostData.get('proto') == 'unix':
            self.family = socket.AF_UNIX
            self.address = hostData['path']
        else:
            self.family = socket.AF_INET
            self.ip = hostData['host']
            self.port = int(hostData.get('port', 11211))
            self.address = (self.ip, self.port)
        if not debugfunc:
            debugfunc = lambda x: x
        self.debuglog = debugfunc
        self.deaduntil = 0
        self.socket = None
        self.buffer = ''
        return

    def _check_dead(self):
        if self.deaduntil and self.deaduntil > time.time():
            return 1
        self.deaduntil = 0
        return 0

    def connect(self):
        if self._get_socket():
            return 1
        return 0

    def mark_dead(self, reason):
        self.debuglog('MemCache: %s: %s.  Marking dead.' % (self, reason))
        self.deaduntil = time.time() + _Host._DEAD_RETRY
        self.close_socket()
        return

    def _get_socket(self):
        if self._check_dead():
            return
        if self.socket:
            return self.socket
        s = socket.socket(self.family, socket.SOCK_STREAM)
        if hasattr(s, 'settimeout'):
            s.settimeout(self._SOCKET_TIMEOUT)
        try:
            s.connect(self.address)
        except socket.timeout as msg:
            self.mark_dead('connect: %s' % msg)
            return
        except socket.error as msg:
            if type(msg) is types.TupleType:
                msg = msg[1]
            self.mark_dead('connect: %s' % msg[1])
            return

        self.socket = s
        self.buffer = ''
        return s

    def close_socket(self):
        if self.socket:
            self.socket.close()
            self.socket = None
        return

    def send_cmd(self, cmd):
        self.socket.sendall(cmd + '\r\n')
        return

    def send_cmds(self, cmds):
        self.socket.sendall(cmds)
        return

    def readline(self):
        buf = self.buffer
        recv = self.socket.recv
        while True:
            index = buf.find('\r\n')
            if index >= 0:
                break
            data = recv(4096)
            if not data:
                self.mark_dead('Connection closed while reading from %s' % repr(self))
                break
            buf += data

        if index >= 0:
            self.buffer = buf[index + 2:]
            buf = buf[:index]
        else:
            self.buffer = ''
        return buf

    def expect(self, text):
        line = self.readline()
        if line != text:
            self.debuglog("while expecting '%s', got unexpected response '%s'" % (text, line))
        return line

    def recv(self, rlen):
        self_socket_recv = self.socket.recv
        buf = self.buffer
        while len(buf) < rlen:
            foo = self_socket_recv(4096)
            buf += foo
            if len(foo) == 0:
                raise _Error('Read %d bytes, expecting %d, read returned 0 length bytes' % (
                 len(buf), rlen))

        self.buffer = buf[rlen:]
        return buf[:rlen]

    def __str__(self):
        d = ''
        if self.deaduntil:
            d = ' (dead until %d)' % self.deaduntil
        if self.family == socket.AF_INET:
            return 'inet:%s:%d%s' % (self.address[0], self.address[1], d)
        else:
            return 'unix:%s%s' % (self.address, d)
        return


def check_key(key, key_extra_len=0):
    if type(key) == types.TupleType:
        key = key[1]
    if not key:
        raise Client.MemcachedKeyNoneError('Key is None')
    if isinstance(key, unicode):
        raise Client.MemcachedStringEncodingError("Keys must be str()'s, not unicode.  Convert your unicode strings using mystring.encode(charset)!")
    if not isinstance(key, str):
        raise Client.MemcachedKeyTypeError("Key must be str()'s")
    if isinstance(key, str):
        if len(key) + key_extra_len > SERVER_MAX_KEY_LENGTH:
            raise Client.MemcachedKeyLengthError('Key length is > %s' % SERVER_MAX_KEY_LENGTH)
        for char in key:
            if ord(char) < 32 or ord(char) == 127:
                raise Client.MemcachedKeyCharacterError('Control characters not allowed')

    return


def _doctest():
    import doctest, memcache
    servers = [
     '127.0.0.1:11211']
    mc = Client(servers, debug=1)
    globs = {'mc': mc}
    return doctest.testmod(memcache, globs=globs)


if __name__ == '__main__':
    print('Testing docstrings...')
    _doctest()
    print('Running tests:')
    print()
    serverList = [['127.0.0.1:11211']]
    if '--do-unix' in sys.argv:
        serverList.append([os.path.join(os.getcwd(), 'memcached.socket')])
    for servers in serverList:
        mc = Client(servers, debug=1)

        def to_s(val):
            if not isinstance(val, types.StringTypes):
                return '%s (%s)' % (val, type(val))
            return '%s' % val


        def test_setget(key, val):
            print("Testing set/get {'%s': %s} ..." % (to_s(key), to_s(val)), end=' ')
            mc.set(key, val)
            newval = mc.get(key)
            if newval == val:
                print('OK')
                return 1
            else:
                print('FAIL')
                return 0
            return


        class FooStruct():

            def __init__(self):
                self.bar = 'baz'
                return

            def __str__(self):
                return 'A FooStruct'

            def __eq__(self, other):
                if isinstance(other, FooStruct):
                    return self.bar == other.bar
                return 0


        test_setget('a_string', 'some random string')
        test_setget('an_integer', 42)
        if test_setget('long', long(1 << 30)):
            print('Testing delete ...', end=' ')
            if mc.delete('long'):
                print('OK')
            else:
                print('FAIL')
        print('Testing get_multi ...', end=' ')
        print(mc.get_multi(['a_string', 'an_integer']))
        print('Testing get(unknown value) ...', end=' ')
        print(to_s(mc.get('unknown_value')))
        f = FooStruct()
        test_setget('foostruct', f)
        print('Testing incr ...', end=' ')
        x = mc.incr('an_integer', 1)
        if x == 43:
            print('OK')
        else:
            print('FAIL')
        print('Testing decr ...', end=' ')
        x = mc.decr('an_integer', 1)
        if x == 42:
            print('OK')
        else:
            print('FAIL')
        print('Testing sending spaces...', end=' ')
        try:
            x = mc.set('this has spaces', 1)
        except Client.MemcachedKeyCharacterError as msg:
            print('OK')
        else:
            print('FAIL')

        print('Testing sending control characters...', end=' ')
        try:
            x = mc.set('this\x10has\x11control characters\x02', 1)
        except Client.MemcachedKeyCharacterError as msg:
            print('OK')
        else:
            print('FAIL')

        print('Testing using insanely long key...', end=' ')
        try:
            x = mc.set('a' * SERVER_MAX_KEY_LENGTH + 'aaaa', 1)
        except Client.MemcachedKeyLengthError as msg:
            print('OK')
        else:
            print('FAIL')

        print('Testing sending a unicode-string key...', end=' ')
        try:
            x = mc.set(u'keyhere', 1)
        except Client.MemcachedStringEncodingError as msg:
            print('OK', end=' ')
        else:
            print('FAIL', end=' ')

        try:
            x = mc.set((u'a' * SERVER_MAX_KEY_LENGTH).encode('utf-8'), 1)
        except:
            print('FAIL', end=' ')
        else:
            print('OK', end=' ')

        import pickle
        s = pickle.loads('V\\u4f1a\np0\n.')
        try:
            x = mc.set((s * SERVER_MAX_KEY_LENGTH).encode('utf-8'), 1)
        except Client.MemcachedKeyLengthError:
            print('OK')
        else:
            print('FAIL')

        print('Testing using a value larger than the memcached value limit...', end=' ')
        x = mc.set('keyhere', 'a' * SERVER_MAX_VALUE_LENGTH)
        if mc.get('keyhere') == None:
            print('OK', end=' ')
        else:
            print('FAIL', end=' ')
        x = mc.set('keyhere', 'a' * SERVER_MAX_VALUE_LENGTH + 'aaa')
        if mc.get('keyhere') == None:
            print('OK')
        else:
            print('FAIL')
        print('Testing set_multi() with no memcacheds running', end=' ')
        mc.disconnect_all()
        errors = mc.set_multi({'keyhere': 'a', 'keythere': 'b'})
        if errors != []:
            print('FAIL')
        else:
            print('OK')
        print('Testing delete_multi() with no memcacheds running', end=' ')
        mc.disconnect_all()
        ret = mc.delete_multi({'keyhere': 'a', 'keythere': 'b'})
        if ret != 1:
            print('FAIL')
        else:
            print('OK')

# return  # was bare module-level return

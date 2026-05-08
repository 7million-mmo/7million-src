# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: tweepy\cache.pyo
# Compiled at: 2009-10-15 17:39:28
import time, threading, os, cPickle as pickle
try:
    import hashlib
except ImportError:
    import md5 as hashlib

try:
    import fcntl
except ImportError:
    pass

from tweepy import memcache

class Cache(object):

    def __init__(self, timeout=60):
        self.timeout = timeout
        return

    def store(self, key, value):
        raise NotImplementedError
        return

    def get(self, key, timeout=None):
        raise NotImplementedError
        return

    def count(self):
        raise NotImplementedError
        return

    def cleanup(self):
        raise NotImplementedError
        return

    def flush(self):
        raise NotImplementedError
        return


class MemoryCache(Cache):

    def __init__(self, timeout=60):
        Cache.__init__(self, timeout)
        self._entries = {}
        self.lock = threading.Lock()
        return

    def __getstate__(self):
        return {'entries': (self._entries), 'timeout': (self.timeout)}

    def __setstate__(self, state):
        self.lock = threading.Lock()
        self._entries = state['entries']
        self.timeout = state['timeout']
        return

    def _is_expired(self, entry, timeout):
        return timeout > 0 and time.time() - entry[0] >= timeout

    def store(self, key, value):
        self.lock.acquire()
        self._entries[key] = (time.time(), value)
        self.lock.release()
        return

    def get(self, key, timeout=None):
        self.lock.acquire()
        try:
            entry = self._entries.get(key)
            if not entry:
                return
            if timeout is None:
                timeout = self.timeout
            if self._is_expired(entry, timeout):
                del self._entries[key]
                return
            return entry[1]
        finally:
            self.lock.release()

        return

    def count(self):
        return len(self._entries)

    def cleanup(self):
        self.lock.acquire()
        try:
            for (k, v) in self._entries.items():
                if self._is_expired(v, self.timeout):
                    del self._entries[k]

        finally:
            self.lock.release()

        return

    def flush(self):
        self.lock.acquire()
        self._entries.clear()
        self.lock.release()
        return


class FileCache(Cache):
    cache_locks = {}

    def __init__(self, cache_dir, timeout=60):
        Cache.__init__(self, timeout)
        if os.path.exists(cache_dir) is False:
            os.mkdir(cache_dir)
        self.cache_dir = cache_dir
        if cache_dir in FileCache.cache_locks:
            self.lock = FileCache.cache_locks[cache_dir]
        else:
            self.lock = threading.Lock()
            FileCache.cache_locks[cache_dir] = self.lock
        if os.name == 'posix':
            self._lock_file = self._lock_file_posix
            self._unlock_file = self._unlock_file_posix
        elif os.name == 'nt':
            self._lock_file = self._lock_file_win32
            self._unlock_file = self._unlock_file_win32
        else:
            print('Warning! FileCache locking not supported on this system!')
            self._lock_file = self._lock_file_dummy
            self._unlock_file = self._unlock_file_dummy
        return

    def _get_path(self, key):
        md5 = hashlib.md5()
        md5.update(key)
        return os.path.join(self.cache_dir, md5.hexdigest())

    def _lock_file_dummy(self, path, exclusive=True):
        return

    def _unlock_file_dummy(self, lock):
        return

    def _lock_file_posix(self, path, exclusive=True):
        lock_path = path + '.lock'
        if exclusive is True:
            f_lock = open(lock_path, 'w')
            fcntl.lockf(f_lock, fcntl.LOCK_EX)
        else:
            f_lock = open(lock_path, 'r')
            fcntl.lockf(f_lock, fcntl.LOCK_SH)
        if os.path.exists(lock_path) is False:
            f_lock.close()
            return
        return f_lock

    def _unlock_file_posix(self, lock):
        lock.close()
        return

    def _lock_file_win32(self, path, exclusive=True):
        return

    def _unlock_file_win32(self, lock):
        return

    def _delete_file(self, path):
        os.remove(path)
        if os.path.exists(path + '.lock'):
            os.remove(path + '.lock')
        return

    def store(self, key, value):
        path = self._get_path(key)
        self.lock.acquire()
        try:
            f_lock = self._lock_file(path)
            datafile = open(path, 'wb')
            pickle.dump((time.time(), value), datafile)
            datafile.close()
            self._unlock_file(f_lock)
        finally:
            self.lock.release()

        return

    def get(self, key, timeout=None):
        return self._get(self._get_path(key), timeout)

    def _get(self, path, timeout):
        if os.path.exists(path) is False:
            return
        self.lock.acquire()
        try:
            f_lock = self._lock_file(path, False)
            datafile = open(path, 'rb')
            (created_time, value) = pickle.load(datafile)
            datafile.close()
            if timeout is None:
                timeout = self.timeout
            if timeout > 0 and time.time() - created_time >= timeout:
                value = None
                self._delete_file(path)
            self._unlock_file(f_lock)
            return value
        finally:
            self.lock.release()

        return

    def count(self):
        c = 0
        for entry in os.listdir(self.cache_dir):
            if entry.endswith('.lock'):
                continue
            c += 1

        return c

    def cleanup(self):
        for entry in os.listdir(self.cache_dir):
            if entry.endswith('.lock'):
                continue
            self._get(os.path.join(self.cache_dir, entry), None)

        return

    def flush(self):
        for entry in os.listdir(self.cache_dir):
            if entry.endswith('.lock'):
                continue
            self._delete_file(os.path.join(self.cache_dir, entry))

        return


class MemCache(Cache):

    def __init__(self, servers, timeout=60):
        Cache.__init__(self, timeout)
        self.client = memcache.Client(servers)
        return

    def store(self, key, value):
        self.client.set(key, (time.time(), value), time=self.timeout)
        return

    def get(self, key, timeout=None):
        obj = self.client.get(key)
        if obj is None:
            return
        (created_time, value) = obj
        if timeout is None:
            timeout = self.timeout
        if timeout > 0 and time.time() - created_time >= timeout:
            self.client.delete(key)
            return
        return value

    def count(self):
        count = 0
        for (sid, stats) in self.client.get_stats():
            count += int(stats.get('curr_items', 0))

        return count

    def cleanup(self):
        return

    def flush(self):
        self.client.flush_all()
        return


# return  # was bare module-level return

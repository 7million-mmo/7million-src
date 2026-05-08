# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\VFSConfigurableCache.pyo
# Compiled at: 2009-12-01 03:22:54
import pickle, logging, io
from panda3d.core import VirtualFileSystem, Filename
from configparser import RawConfigParser
from proto.framework.Configurable import ConfigurableCache
from proto.framework._pyconfigshim import loadPy2ConfigPickle

class VFSConfigurableCache:
    vfs = VirtualFileSystem.getGlobalPtr()

    def __init__(self):
        self.__files = {}
        return

    def __readVfsFile(self, filepath):
        fh = self.vfs.getFile(Filename(filepath))
        if not fh:
            return None
        try:
            return fh.readFile(True)
        except Exception:
            return None

    def __readIni(self, filepath, clsName):
        # Try .ini directly through the VFS.
        data = self.__readVfsFile(filepath)
        if data is not None:
            text = data.decode('utf-8', errors='replace') if isinstance(data, bytes) else str(data)
            reader = RawConfigParser()
            reader.optionxform = str
            try:
                reader.read_string(text)
                return reader
            except Exception as e:
                logging.error("Errors parsing VFS ini '%s': %s", filepath, e)
        # Fallback: load the Py2-pickled .inc cache from the multifile.
        incPath = ConfigurableCache.getCacheFilename(filepath)
        incData = self.__readVfsFile(incPath)
        if incData is not None:
            reader = loadPy2ConfigPickle(incData)
            if reader is not None:
                return reader
        return None

    def read(self, filepath, cls):
        if filepath not in self.__files:
            reader = self.__readIni(filepath, cls.__name__)
            if reader is not None:
                self.__files[filepath] = reader
        if filepath not in self.__files:
            logging.warning("%s: no ini file '%s' found", cls.__name__, filepath)
            return None
        return self.__files[filepath]


# return  # was bare module-level return

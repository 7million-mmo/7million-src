# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\Configurable.pyo
# Compiled at: 2009-12-01 03:22:54
import logging, os, sys, pickle, copy
from configparser import RawConfigParser
from proto.framework.cast import cast
from proto.framework.fileUtilities import getFileDate

class ConfigurableCache:

    @staticmethod
    def getCacheFilename(filepath):
        (filepathInc, ext) = os.path.splitext(filepath)
        filepathInc += '.inc'
        return filepathInc

    def __init__(self):
        self.__files = {}
        return

    def __readFile(self, filepath, clsName):
        reader = RawConfigParser()
        reader.optionxform = str
        logging.info("Reading '%s'", filepath)
        # First try the real filesystem.
        try:
            if reader.read(filepath):
                return reader
        except Exception as e:
            logging.error("Errors reading the ini file '%s': %s", filepath, e)
            return

        # Try the .inc Py2 pickle cache on disk before going to VFS.
        try:
            from proto.framework._pyconfigshim import loadPy2ConfigPickle
            incPath = ConfigurableCache.getCacheFilename(filepath)
            if os.path.exists(incPath):
                with open(incPath, 'rb') as f:
                    reader_inc = loadPy2ConfigPickle(f.read())
                if reader_inc is not None:
                    return reader_inc
        except Exception:
            pass

        # Fallback: try the Panda3D VirtualFileSystem (covers .ini files packed
        # into multifiles such as data/main.mf).
        try:
            from panda3d.core import VirtualFileSystem, Filename
            from proto.framework._pyconfigshim import loadPy2ConfigPickle
            vfs = VirtualFileSystem.getGlobalPtr()
            fh = vfs.getFile(Filename(filepath))
            if fh:
                data = fh.readFile(True)
                if isinstance(data, bytes):
                    text = data.decode('utf-8', errors='replace')
                else:
                    text = str(data)
                reader2 = RawConfigParser()
                reader2.optionxform = str
                try:
                    reader2.read_string(text)
                    return reader2
                except Exception as e:
                    logging.error("Errors parsing VFS ini '%s': %s", filepath, e)
                    return
            # Fallback to the .inc Py2 pickle cached in the multifile.
            incPath = ConfigurableCache.getCacheFilename(filepath)
            fhInc = vfs.getFile(Filename(incPath))
            if fhInc:
                incData = fhInc.readFile(True)
                reader3 = loadPy2ConfigPickle(incData)
                if reader3 is not None:
                    return reader3
        except Exception:
            pass

        logging.warning("%s: no ini file '%s' found", clsName, filepath)
        return

    def read(self, filepath, cls):
        # Py3 port: the bundled `.inc` files are Py2 pickles of a Py2
        # RawConfigParser whose internal state isn't compatible with Py3's
        # configparser (missing `_interpolation`, etc.). Always read the
        # `.ini` directly and skip the pickle cache.
        if filepath not in self.__files:
            reader = self.__readFile(filepath, cls.__name__)
            self.__files[filepath] = (reader, getFileDate(filepath))
        if filepath not in self.__files or self.__files[filepath][0] is None:
            logging.warning("%s: no ini file '%s' found", cls.__name__, filepath)
            return
        return self.__files[filepath][0]


class Configurable:
    __includeStr = '__include__'
    __cache = ConfigurableCache()

    def __init__(self, path, section='Configuration', autoConfigure=False, fixupIncludePathFunc=None, overrideCache=None):
        self.__config = None
        self.__includedConfig = None
        self.__fixupIncludePathFunc = fixupIncludePathFunc
        if not hasattr(self, 'path'):
            self.path = path
            self.section = section
        self.autoConfigure = autoConfigure
        self.configuration = {}
        self.__overrideCache = overrideCache
        if path:
            self.load(path, section)
        return

    def __prepareData(self, data):
        newdata = {}
        for (k, v) in data:
            newdata[k] = cast(v)

        return newdata

    def __fixupIncludeConfigPath(self, configPath):
        if self.__fixupIncludePathFunc:
            return self.__fixupIncludePathFunc(configPath)
        return configPath

    def load(self, opath=None, osection=None):
        if self.__overrideCache is not None:
            cache = self.__overrideCache
        else:
            cache = Configurable.__cache
        self.__config = cache.read(opath or self.path, self.__class__)
        if self.__config:
            processedSections = []
            mainSection = osection or self.section
            if self.__config.has_section(mainSection):
                data = self.__config.items(mainSection)
                includePath = dict(data).get(Configurable.__includeStr)
                if includePath:
                    includedConfigurable = Configurable(self.__fixupIncludeConfigPath(includePath), fixupIncludePathFunc=self.__fixupIncludeConfigPath)
                    self.__includedConfig = includedConfigurable._getConfig()
                    self.configuration = copy.copy(includedConfigurable.configuration)
                    processedSections.append(mainSection)
                for (k, v) in data:
                    if k != Configurable.__includeStr:
                        self.configuration[k] = cast(v)

            for section in self.__config.sections():
                if section != mainSection:
                    data = self.__config.items(section)
                    if self.__includedConfig and self.__includedConfig.has_section(section):
                        includedData = self.__includedConfig.items(section)
                        includedData.extend(data)
                        data = includedData
                        self.__config.remove_section(section)
                        self.__copySection(section, data)
                        processedSections.append(section)
                    self.__loadSection(section, data)

            if self.__includedConfig:
                for section in self.__includedConfig.sections():
                    if section not in processedSections:
                        data = self.__includedConfig.items(section)
                        self.__loadSection(section, data)
                        self.__copySection(section, data)

            self.__includedConfig = None
            self.__fixupIncludePathFunc = None
        return

    def __copySection(self, section, data):
        d = dict(data)
        self.__config.add_section(section)
        for (k, v) in d.items():
            self.__config.set(section, k, v)

        return

    def __loadSection(self, section, data):
        loader = getattr(self, 'load' + section + 'Data', None)
        if loader:
            loader(self.__prepareData(data))
        else:
            self.loadData(section, self.__prepareData(data))
        return

    def _getConfig(self):
        return self.__config

    def initialize(self):
        for (k, v) in list(self.configuration.items()):
            setterName = 'set' + k[0].upper() + k[1:]
            setter = getattr(self, setterName, None)
            if setter:
                if isinstance(v, tuple):
                    setter(*v)
                else:
                    setter(v)
            elif self.autoConfigure:
                setattr(self, k, v)

        self.configuration = {}
        self.__config = None
        self.__includedConfig = None
        return

    def loadData(self, section, data):
        return

    def pop(self, attr, default=None):
        return self.configuration.pop(attr, default)

    def get(self, attr, default=None):
        return self.configuration.get(attr, default)

    def reload(self):
        self.load()
        self.initialize()
        return


# return  # was bare module-level return

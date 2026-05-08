# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\LocalSettings.pyo
# Compiled at: 2009-12-01 03:22:54
import os, copy
from proto.framework.Configurable import Configurable, ConfigurableCache

class LocalSettings(dict, Configurable):

    def __init__(self, configPath):
        dict.__init__(self)
        self.__childDicts = {}
        self.__firstTime = True
        if os.path.exists(configPath):
            self.__firstTime = False
        Configurable.__init__(self, configPath, overrideCache=ConfigurableCache())
        self.update(self.configuration)
        del self.configuration
        return

    def isFirstTime(self):
        return self.__firstTime

    def write(self):
        with open(self.path, 'w', encoding='utf-8') as f:
            f.write('[Configuration]\n')
            for (key, value) in list(self.items()):
                # Python 3 port: write text values directly (without py2-style
                # byte reprs like b'dx9') to preserve original option values.
                if isinstance(value, str):
                    f.write('%s: %s\n' % (str(key), value))
                else:
                    f.write('%s: %s\n' % (str(key), str(value)))

            for (key, value) in self.__childDicts.items():
                f.write('\n[%s]\n' % str(key))
                if isinstance(value, dict):
                    for (subKey, subValue) in value.items():
                        if isinstance(subValue, str):
                            f.write("%s: '%s'\n" % (str(subKey), subValue))
                        else:
                            f.write('%s: %s\n' % (str(subKey), str(subValue)))

        return

    def loadData(self, section, data):
        if data is None:
            self.__childDicts[section] = {}
        else:
            self.__childDicts[section] = data
        return

    def reset(self):
        if os.path.exists(self.path):
            os.remove(self.path)
        cacheFileName = ConfigurableCache.getCacheFilename(self.path)
        if os.path.exists(cacheFileName):
            os.remove(cacheFileName)
        self.__firstTime = True
        self.clear()
        return

    def setValueInChildDict(self, childDictName, key, value):
        tempDict = self.__childDicts.get(childDictName, {})
        tempDict[key] = value
        self.__childDicts[childDictName] = tempDict
        return

    def getValueInChildDict(self, childDictName, key, default=None):
        return self.__childDicts.get(childDictName, {}).get(key, default)

    def getChildDictsCopy(self):
        return copy.deepcopy(self.__childDicts)

    def replaceChildDicts(self, newDict):
        self.__childDicts = dict(newDict)
        return


# return  # was bare module-level return

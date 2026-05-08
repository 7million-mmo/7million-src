# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\ResourceManager.pyo
# Compiled at: 2009-12-01 03:22:54
from panda3d.core import LoaderOptions
from proto.framework.Singleton import Singleton
from proto.framework.Configurable import Configurable

class ResourceManager(Singleton, Configurable):

    def __init__(self, configPath=None):
        Singleton.__init__(self)
        self.__skipExport = False
        self.__resources = []
        self.__loaderOptions = LoaderOptions()
        Configurable.__init__(self, configPath)
        return

    def register(self, resource):
        return

    def unregister(self, resource):
        return

    def reload(self, forceReload=False, forceExport=False):
        for resource in self.__resources:
            resource.reload(forceReload, forceExport)

        return

    def setSkipExport(self, enable):
        self.__skipExport = enable
        return

    def getSkipExport(self):
        return self.__skipExport

    def getLoaderOptions(self):
        return self.__loaderOptions

    def setLoaderOptions(self, flags):
        self.__loaderOptions.setFlags(flags)
        return


# return  # was bare module-level return

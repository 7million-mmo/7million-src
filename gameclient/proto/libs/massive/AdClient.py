# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\libs\massive\AdClient.pyo
# Compiled at: 2009-12-01 03:22:49
import logging
from panda3d.core import Vec2, Vec3, NodePath
from proto.framework.Runnable import Runnable
from proto.framework.Configurable import Configurable
MAD_DEFAULT_CONFIG_FLAGS = 0
MAD_MANUAL_MEDIABUFFER_FLUSH = 1
MAD_DOWNLOAD_MEDIA_IMMEDIATE = 2
MAD_CREATE_DEBUG_CSV = 4
MAD_NETWORK_FAST = 32
MAD_NETWORK_SMALL = 64
MAD_LOG_LEVEL_NONE = 0
MAD_LOG_LEVEL_SEVERE = 1
MAD_LOG_LEVEL_ERROR = 2
MAD_LOG_LEVEL_WARNING = 3
MAD_LOG_LEVEL_INFO = 4
MAD_LOG_LEVEL_DEBUG = 5
MAD_LOG_LEVEL_IMPRESSION = 6
MAD_LOG_LEVEL_TRACE = 7
MAD_LOG_LEVEL_ALL = 8

class MassiveConfiguration(Configurable):

    def __init__(self, configPath):
        self.__sku = ''
        self.__impressionFlushTime = 60000
        self.__configFlags = 0
        self.__textureName = 'sign_bigad*'
        self.__logLevel = 0
        self.__geomName = 'adspace'
        self.__skuVersion = '0.0'
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def setSku(self, value):
        self.__sku = value
        return

    def getSku(self):
        return self.__sku

    def setImpressionFlushTime(self, value):
        self.__impressionFlushTime = value
        return

    def getImpressionFlushTime(self):
        return self.__impressionFlushTime

    def setConfigFlags(self, value):
        self.__configFlags = value
        return

    def getConfigFlags(self):
        return self.__configFlags

    def setTextureName(self, value):
        self.__textureName = value
        return

    def getTextureName(self):
        return self.__textureName

    def setLogLevel(self, value):
        self.__logLevel = value
        return

    def getLogLevel(self):
        return self.__logLevel

    def setGeomName(self, value):
        self.__geomName = value
        return

    def getGeomName(self):
        return self.__geomName

    def setSkuVersion(self, value):
        self.__skuVersion = value
        return

    def getSkuVersion(self):
        return self.__skuVersion


try:
    from panda3d.core import MassiveAdClient

    class AdClient(MassiveAdClient):
        config = None

        @staticmethod
        def initialize(configPath):
            global _adRunnable
            AdClient.config = MassiveConfiguration(configPath)
            if AdClient.config.getSku():
                logging.debug('Initializing massive with the following params: sku: %s version: %s, geomName: %s, textureName: %s, loglevel: %d, AdClient.configFlags: %d, flushTime: %d', AdClient.config.getSku(), AdClient.config.getSkuVersion(), AdClient.config.getGeomName(), AdClient.config.getTextureName(), AdClient.config.getLogLevel(), AdClient.config.getConfigFlags(), AdClient.config.getImpressionFlushTime())
                gptr = MassiveAdClient.initialize(AdClient.config.getSku(), AdClient.config.getSkuVersion(), render, render2d, base.camera, base.win, base.mouseWatcherNode, AdClient.config.getGeomName(), AdClient.config.getTextureName(), AdClient.config.getLogLevel(), AdClient.config.getConfigFlags(), AdClient.config.getImpressionFlushTime(), Vec3(0, -1.5, 0))
                if _adRunnable:
                    _adRunnable.deactivate()
                    _adRunnable = None
                _adRunnable = AdRunnable()
                _adRunnable.activate()
            else:
                logging.info('Got an empty sku name. Massive NOT initialized')
                gptr = None
            return gptr

        def shutdown():
            global _adRunnable
            if _adRunnable:
                _adRunnable.deactivate()
                _adRunnable = None
            MassiveAdClient.shutdown()
            return


except:

    class AdSubscriber3D:

        def __init__(self, *args, **kwds):
            return

        def getCalculatedAngle(self, *args, **kwds):
            return 0.0

        def getCalculatedSize(self, *args, **kwds):
            return 0

        def getViewState(self, *args, **kwds):
            return 0

        def getScreenSpaceMin(self, *args, **kwds):
            return Vec2(0, 0)

        def getScreenSpaceMax(self, *args, **kwds):
            return Vec2(0, 0)

        def destroy(self, *args, **kwds):
            return


    class MassiveAdClient:

        @staticmethod
        def getGlobalPtr(*args, **kwds):
            global _instance
            return _instance

        @staticmethod
        def initialize(*args, **kwds):
            return _instance

        def getState(*args, **kwds):
            return 0

        def enterZone(self, *args, **kwds):
            return 0

        def exitZone(self, *args, **kwds):
            return 0

        def update(self, *args, **kwds):
            return 0

        def shutdown(self, *args, **kwds):
            return 0

        def newSubscriber3D(self, *args, **kwds):
            return AdSubscriber3D()

        def deleteSubscriber3D(self, *args, **kwds):
            return

        def suspendAll(self, *args, **kwds):
            return

        def resumeAll(self, *args, **kwds):
            return


    class AdClient(MassiveAdClient):
        pass


    _instance = MassiveAdClient()

_adRunnable = None

def getAdRunnable():
    return _adRunnable


class AdRunnable(Runnable):

    def __init__(self, priority=0):
        self.__state = None
        self.__paused = 0
        self.madStates = [2, 
         3, 
         4, 
         5, 
         6, 
         7, 
         8, 
         9, 
         10, 
         11, 
         12, 
         13, 
         14, 
         15, 
         16, 
         17, 
         18, 
         19, 
         20, 
         21, 
         22, 
         23]
        Runnable.__init__(self, priority)
        return

    def tick(self, dt):
        adClient = AdClient.getGlobalPtr()
        if adClient:
            adClient.update()
            state = adClient.getState()
            if state != self.__state:
                self.__state = state
                logging.debug('Massive state: %s', self.madStates[self.__state])
        return

    def pause(self, reason):
        self.__paused |= reason
        if self.__paused != 0:
            self.deactivate()
            adClient = AdClient.getGlobalPtr()
            if adClient:
                adClient.suspendAll()
        return

    def unpause(self, reason):
        self.__paused &= ~reason
        if self.__paused == 0:
            self.activate()
            adClient = AdClient.getGlobalPtr()
            if adClient:
                adClient.resumeAll()
        return


# return  # was bare module-level return

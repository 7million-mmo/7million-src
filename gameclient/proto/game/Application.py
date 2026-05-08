# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\game\Application.pyo
# Compiled at: 2009-12-01 03:22:48
import sys, os, logging, re
from direct.showbase.Messenger import Messenger
from panda3d.core import loadPrcFile, loadPrcFileData, Vec4, AntialiasAttrib, WindowProperties, ConfigVariableBool, CullBinManager
from panda3d.core import MultiplexStream, Filename, Notify, VirtualFileSystem, Multifile
import direct.stdpy.file
from proto.framework.ServiceManager import ServiceManager
from proto.framework.Service import Service, Command
from proto.framework.ResourceManager import ResourceManager
from proto.framework.utilities import saveScreenshot, printRefcounts, printUnreachableGarbage, startBackgroundThread
from proto.framework.fileUtilities import switchFileFunctionsToVFS
from proto.framework.Configurable import Configurable
from proto.engine.CollisionSystem import CollisionSystem
LOCAL_CFG = 'local.cfg'

def getHomeDirectory():
    result = None
    if sys.platform == 'win32':
        result = './'
    elif sys.platform == 'darwin':
        if 'HOME' in os.environ:
            result = '%s/' % os.environ['HOME']
    return result or './'


def getLogDirectory():
    return './log'


def getLogFileName():
    basename = os.path.basename(sys.argv[0])
    basename = os.path.splitext(basename)[0]
    return basename + '.txt'


class LoggingConfiguration(Configurable, logging.Filter):

    def __init__(self, configPath):
        self.level = -1
        self.levelFilters = {}
        Configurable.__init__(self, configPath)
        logging.Filter.__init__(self)
        self.initialize()
        return

    def setLevel(self, level):
        self.level = getattr(logging, level, -1)
        return

    def __buildExpression(self, data, kword):
        expr = data.get(kword, None)
        if expr is not None:
            return re.compile(expr)
        return

    def loadData(self, sectionName, data):
        level = getattr(logging, sectionName, None)
        if level is not None:
            self.levelFilters[level] = (
             self.__buildExpression(data, 'include'), self.__buildExpression(data, 'exclude'))
        return

    def filter(self, record):
        (include, exclude) = self.levelFilters.get(record.levelno, (None, None))
        message = record.getMessage()
        if record.levelno >= self.level:
            result = 1
            if exclude and exclude.search(message):
                result = 0
        else:
            result = 0
            if include and include.search(message):
                result = 1
        return result


_loggingInitialized = False

def initializeLogging(filename=getLogFileName()):
    global _loggingInitialized
    if not _loggingInitialized:
        logFileName = os.path.join(getLogDirectory(), filename)
        config = LoggingConfiguration('logging.ini')
        logging.basicConfig(level=config.level, format='%(asctime)s %(levelname)-8s: %(message)s', datefmt='%m-%d %H:%M', filename=logFileName, filemode='w')
        _loggingInitialized = True
    return


def redirectPandaLogging(filename=getLogFileName()):
    logFileName = os.path.join(getLogDirectory(), filename)
    nout = MultiplexStream()
    nout.addFile(Filename(logFileName))
    Notify.ptr().setOstreamPtr(nout, False)
    return nout


class Application:

    def run(self):
        return

    def initializeLogging(self, filename=getLogFileName()):
        logging.warning('Application.initializeLogging: is deprecated - remove from your code')
        return


class Panda3dApplication(Application, Service):
    prc = ''
    mapping = ''

    def __init__(self, prcFileName='', mappingFileName='', enableCollision=True, enableDebugging=False, setClearColor=Vec4(0, 0, 0, 1), pos=None, size=None, fullscreen=None, display=None, showFPS=None, antialias=False, useBackgroundThread=False):
        initializeLogging()
        self.pandaLogStream = redirectPandaLogging()
        Service.__init__(self)
        skipExport = ConfigVariableBool('skip-export', False)
        self.__loadPrc(prcFileName or self.__class__.prc)
        if os.path.exists(LOCAL_CFG):
            self.__loadPrc(LOCAL_CFG)
        self.setSkipExport(skipExport.getValue())
        if pos is not None:
            loadPrcFileData('', 'win-origin %s %s' % (str(pos[0]), str(pos[1])))
        if size is not None:
            loadPrcFileData('', 'win-size %s %s' % (str(size[0]), str(size[1])))
        if fullscreen is not None:
            if fullscreen:
                loadPrcFileData('', 'fullscreen t')
            else:
                loadPrcFileData('', 'fullscreen f')
        if showFPS is not None:
            if showFPS:
                loadPrcFileData('', 'show-frame-rate-meter t')
            else:
                loadPrcFileData('', 'show-frame-rate-meter f')
        if display is not None:
            loadPrcFileData('', 'load-display panda' + display)
        if antialias:
            loadPrcFileData('', 'framebuffer-multisample t')
        self.__startupPanda3d()
        if useBackgroundThread:
            startBackgroundThread()
        self.__loadControlMapping(mappingFileName or self.__class__.mapping)
        self._collision = not enableCollision
        self._debugging = not enableDebugging
        self._enableCollision(enableCollision)
        self._enableDebugging(enableDebugging)
        self.setClearColor(setClearColor)
        self.__wireframe2DEnabled = False
        self.__texture2DEnabled = True
        self.__showingTransparency = False
        self.__showingVertexAnimation = False
        self.__aspect2dVisible = True
        self.__mouseRegionsVisible = False
        if antialias:
            render.setAntialias(AntialiasAttrib.MAuto)
        if base.win:
            base.win.setCloseRequestEvent('close_window')
        self.addCommand(Command('save screenshot', saveScreenshot))
        self.addCommand(Command('quit', self.quit))
        self.addCommand(Command('toggle debugging', self.toggleDebugging))
        self.addCommand(Command('toggle wireframe', self.toggleWireframe))
        self.addCommand(Command('toggle wireframe 2D', self.toggleWireframe2D))
        self.addCommand(Command('toggle textures', self.toggleTextures))
        self.addCommand(Command('toggle textures 2D', self.toggleTextures2D))
        self.addCommand(Command('toggle mouse regions', self.toggleMouseRegions))
        self.addCommand(Command('toggle profiling', self.toggleProfiling))
        self.addCommand(Command('toggle collision', self.toggleCollision))
        self.addCommand(Command('toggle two-sided', self.toggleTwoSided))
        self.addCommand(Command('toggle show transparency', self.toggleShowTransparency))
        self.addCommand(Command('toggle show vertexAnimation', self.toggleShowVertexAnimation))
        self.addCommand(Command('toggle gui', self.toggleGui))
        self.addCommand(Command('toggle bin', self.toggleBin))
        self.addCommand(Command('print render information', self.printRenderInformation))
        self.addCommand(Command('print scenegraph', self.printSceneGraph))
        self.addCommand(Command('print task information', self.printTaskInformation))
        self.addCommand(Command('print service information', self.printServiceInformation))
        self.addCommand(Command('print help', self.printHelp))
        self.addCommand(Command('print refcounts', self.printRefCounts))
        self.addCommand(Command('print unreachableGarbage', self.printUnreachableGarbage))
        return

    def initializeMultifile(self, mountMultifile, unmountRegularFilesystem, remountDirectories=[], localFileSystemOverrides=True):
        vfs = VirtualFileSystem.getGlobalPtr()
        self.mountMultifile = None
        if mountMultifile:
            if os.path.exists(mountMultifile):
                if unmountRegularFilesystem:
                    logging.info('Unmounting regular file system')
                    vfs.unmountAll()
                for directory in remountDirectories:
                    vfs.mount(Filename(directory), Filename(directory), VirtualFileSystem.MFReadOnly)

                logging.info('Mounting: %s', mountMultifile)
                mf = Multifile()
                mf.openRead(mountMultifile)
                vfs.mount(mf, '.', VirtualFileSystem.MFReadOnly)
                switchFileFunctionsToVFS()
                self.mountMultifile = mountMultifile
                if localFileSystemOverrides:
                    vfs.mount('.', '.', VirtualFileSystem.MFReadOnly)
            else:
                logging.info('Could not mount multifile: %s - using regular file system instead', mountMultifile)
        return

    def getWindowDimensions(self):
        origin = (-1, -1)
        size = (-1, -1)
        if base.win:
            props = base.win.getProperties()
            if sys.platform == 'darwin':
                origin = (25, 50)
            elif props.hasOrigin():
                origin = (
                 props.getXOrigin(), props.getYOrigin())
            if props.hasSize():
                size = (
                 props.getXSize(), props.getYSize())
        return (
         origin, size)

    def setWindowDimensions(self, origin, size):
        if base.win:
            props = WindowProperties()
            props.setOrigin(*origin)
            props.setSize(*size)
            base.win.requestProperties(props)
        return

    def __loadPrc(self, fileName):
        if fileName:
            loadPrcFile(fileName)
        return

    def __loadControlMapping(self, fileName):
        if fileName:
            ServiceManager.getSingleton().load(fileName)
        return

    def __startupPanda3d(self):
        # Equivalent to `import direct.directbase.DirectStart` without the
        # deprecation warning: instantiate ShowBase directly.
        import builtins
        if getattr(builtins, 'base', None) is None:
            from direct.showbase import ShowBase as _ShowBaseModule
            _ShowBaseModule.ShowBase()
        return

    def _enableCollision(self, enable):
        if self._collision != enable:
            self._collision = enable
            if enable:
                CollisionSystem.getSingleton().activate()
            else:
                CollisionSystem.getSingleton().deactivate()
            return True
        return False

    def _enableDebugging(self, enable):
        if self._debugging != enable:
            self._debugging = enable
            isVerbose = Messenger.notify.getDebug()
            if enable:
                if not isVerbose:
                    Messenger.notify.setDebug(1 - isVerbose)
                CollisionSystem.getSingleton().showCollisions()
                CollisionSystem.getSingleton().showAllCollisionObjects()
            elif isVerbose:
                Messenger.notify.setDebug(1 - isVerbose)
            CollisionSystem.getSingleton().hideCollisions()
            CollisionSystem.getSingleton().hideAllCollisionObjects()
            return True
        return False

    def run(self):
        self.activate()
        base.run()
        return

    def setWindowTitle(self, windowTitle):
        if base.win:
            props = WindowProperties()
            props.setTitle(windowTitle)
            base.win.requestProperties(props)
        return

    def setClearColor(self, setClearColor):
        if base.win:
            base.win.setClearColor(setClearColor)
        return

    def setAntialias(self, setAntialias):
        render.setAntialias(AntialiasAttrib.MAuto, setAntialias)
        return

    def setSkipExport(self, enable):
        ResourceManager.getSingleton().setSkipExport(enable)
        return

    def quit(self):
        sys.exit()
        return

    def toggleDebugging(self):
        if self._debugging:
            self._enableDebugging(False)
        else:
            self._enableDebugging(True)
        return

    def toggleCollision(self):
        if self._collision:
            self._enableCollision(False)
        else:
            self._enableCollision(True)
        return

    def toggleTwoSided(self):
        if render.getTwoSided():
            render.setTwoSided(False)
        else:
            render.setTwoSided(True)
        return

    _previousClearColorActiveState = 1

    def toggleWireframe(self):
        global _previousClearColorActiveState
        if base.win:
            if base.wireframeEnabled == 1:
                base.win.setClearColorActive(_previousClearColorActiveState)
            else:
                _previousClearColorActiveState = base.win.getClearColorActive()
                base.win.setClearColorActive(1)
        base.toggleWireframe()
        return

    def toggleWireframe2D(self):
        if base.win:
            if self.__wireframe2DEnabled == True:
                aspect2d.setRenderModeFilled()
                render2d.setRenderModeFilled()
            else:
                aspect2d.setRenderModeWireframe()
                render2d.setRenderModeWireframe()
            self.__wireframe2DEnabled = not self.__wireframe2DEnabled
        return

    def toggleMouseRegions(self):
        if self.__mouseRegionsVisible == True:
            base.mouseWatcherNode.hideRegions()
        else:
            base.mouseWatcherNode.showRegions(render2d, 'gui-popup', 10)
        self.__mouseRegionsVisible = not self.__mouseRegionsVisible
        return

    def toggleTextures(self):
        base.toggleTexture()
        return

    def toggleTextures2D(self):
        if base.win:
            if self.__texture2DEnabled == True:
                aspect2d.setTextureOff(100)
                render2d.setTextureOff(100)
            else:
                aspect2d.clearTexture()
                render2d.clearTexture()
            self.__texture2DEnabled = not self.__texture2DEnabled
        return

    def toggleProfiling(self):
        from panda3d.core import PStatClient
        if PStatClient.isConnected():
            PStatClient.disconnect()
        else:
            PStatClient.connect()
        return

    def toggleShowTransparency(self):
        if self.__showingTransparency:
            loadPrcFileData('', 'show-transparency f')
        else:
            loadPrcFileData('', 'show-transparency t')
        self.__showingTransparency = not self.__showingTransparency
        return

    def toggleShowVertexAnimation(self):
        if self.__showingVertexAnimation:
            loadPrcFileData('', 'show-vertex-animation f')
        else:
            loadPrcFileData('', 'show-vertex-animation t')
        self.__showingVertexAnimation = not self.__showingVertexAnimation
        return

    def toggleGui(self):
        if self.__aspect2dVisible:
            aspect2d.stash()
        else:
            aspect2d.unstash()
        self.__aspect2dVisible = not self.__aspect2dVisible
        return

    def toggleBin(self, name):
        cbm = CullBinManager.getGlobalPtr()
        bin = cbm.findBin(name)
        if bin != -1:
            if cbm.getBinActive(bin):
                cbm.setBinActive(bin, False)
            else:
                cbm.setBinActive(bin, True)
        else:
            logging.error("Panda3dApplication.togglebin: bin '%s' not found", name)
        return

    def printRenderInformation(self):
        render.analyze()
        return

    def printSceneGraph(self):
        render.ls()
        return

    def printTaskInformation(self):
        logging.debug(taskMgr)
        return

    def printServiceInformation(self):
        logging.debug(ServiceManager.getSingleton())
        return

    def printHelp(self):
        logging.debug(self)
        return

    def printRefCounts(self):
        printRefcounts(100)
        return

    def printUnreachableGarbage(self):
        printUnreachableGarbage()
        return


# return  # was bare module-level return

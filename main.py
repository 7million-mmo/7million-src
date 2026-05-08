import sys
import os
import time
import logging
import gc
import random
import types

# ---------------------------------------------------------------------------
# Bootstrap: make decompiled `gameclient/` importable, install Py2 stdlib
# shims and a stub for the Windows-only _ActivatorMmo.pyd, and load PRC.
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_HERE, "gameclient"))

# `dircache` was removed in Python 3.0; the decompiled fileUtilities imports it.
if "dircache" not in sys.modules:
    _dc = types.ModuleType("dircache")
    _dc.listdir = os.listdir
    _dc.opendir = os.listdir
    _dc.annotate = lambda head, lst: None
    sys.modules["dircache"] = _dc

# Py2 builtins that the decompiled code still references as bare names.
import builtins as _builtins
for _name, _val in (("unicode", str), ("basestring", str), ("long", int), ("xrange", range)):
    if not hasattr(_builtins, _name):
        setattr(_builtins, _name, _val)

# The original Win32 SWIG extension `_ActivatorMmo.pyd` is replaced by the
# pure-Python asyncio implementation in
# `gameclient/proto/libs/activator/_activator_impl.py`. We alias both module
# names to that impl so any direct `import _ActivatorMmo` keeps working.
if "_ActivatorMmo" not in sys.modules:
    from proto.libs.activator import _activator_impl as _activator_impl
    sys.modules["_ActivatorMmo"] = _activator_impl

# Load the engine PRC before any panda3d.core import that would freeze defaults.
try:
    from panda3d.core import loadPrcFile, loadPrcFileData, Filename as _Fn
    _cfg = os.path.join(_HERE, "etc", "Config.prc")
    if os.path.exists(_cfg):
        loadPrcFile(_Fn.fromOsSpecific(_cfg))
    if sys.platform != "win32":
        loadPrcFileData("__force_gl__", "load-display pandagl\naux-display p3headlessgl\nnotify-level-display info\nnotify-level-glgsg info\nnotify-level-cocoadisplay info\nframebuffer-hardware #t\nframebuffer-software #f\ndepth-bits 16\ncolor-bits 24\nalpha-bits 8\n")
        # The bundled data/config/config.prc loaded later by the engine forces
        # pandadx9; monkey-patch the loader to neutralize that line on non-Windows.
        import panda3d.core as _p3c
        _orig_loadPrcFile = _p3c.loadPrcFile

        def _patched_loadPrcFile(filename):
            try:
                from panda3d.core import VirtualFileSystem, Filename as _F2
                vfs = VirtualFileSystem.getGlobalPtr()
                fn = filename if isinstance(filename, _F2) else _F2(str(filename))
                fh = vfs.getFile(fn)
                if fh:
                    raw = fh.readFile(True)
                    if isinstance(raw, bytes):
                        text = raw.decode("utf-8", errors="replace")
                    else:
                        text = str(raw)
                    out = []
                    for line in text.splitlines():
                        s = line.strip()
                        if s.startswith("load-display") and "pandadx" in s:
                            out.append("# " + line + "  ## disabled (non-Windows)")
                            continue
                        if s.startswith("notify-level") and "fatal" in s:
                            out.append("# " + line + "  ## relaxed for debugging")
                            continue
                        out.append(line)
                    sys.stderr.write("[bootstrap] patched loadPrcFile: %s (%d lines)\n" % (str(fn), len(out)))
                    loadPrcFileData(str(fn), "\n".join(out))
                    return 1
            except Exception as e:
                sys.stderr.write("[bootstrap] patched loadPrcFile fallback: %s\n" % e)
            return _orig_loadPrcFile(filename)

        _p3c.loadPrcFile = _patched_loadPrcFile
        # Also patch panda3d.core re-export.
        try:
            import panda3d.core as _pm
            _pm.loadPrcFile = _patched_loadPrcFile
        except Exception:
            pass
except Exception:
    pass

# Redirect dead 7million.com / deepsilver.com HTTP fetches to the local
# server stack (server/http_server.py listens on 127.0.0.1:8080).
try:
    import os as _os
    import urllib.request as _ureq
    _LOCAL_HTTP = _os.environ.get("SEVENMILLION_HTTP", "http://127.0.0.1:8080")
    _orig_urlopen = _ureq.urlopen

    def _redirect_urlopen(req, *a, **kw):
        try:
            url = req.full_url if hasattr(req, "full_url") else req.get_full_url() if hasattr(req, "get_full_url") else str(req)
        except Exception:
            url = str(req)
        for host in ("dm.7million.com", "stream.deepsilver.com", "www.7million.com", "7million.com"):
            if host in url:
                # Replace scheme+host with local server, keep path+query.
                from urllib.parse import urlparse, urlunparse
                p = urlparse(url)
                local = urlparse(_LOCAL_HTTP)
                new = urlunparse((local.scheme, local.netloc, p.path, p.params, p.query, p.fragment))
                # Translate the canonical clusterlist endpoint.
                if "clusterlist" in p.path.lower():
                    new = _LOCAL_HTTP.rstrip("/") + "/clusterlist"
                sys.stderr.write("[bootstrap] urlopen redirect %s -> %s\n" % (url, new))
                if isinstance(req, _ureq.Request):
                    req = _ureq.Request(new, data=req.data, headers=dict(req.headers), method=req.get_method())
                else:
                    req = new
                break
        return _orig_urlopen(req, *a, **kw)

    _ureq.urlopen = _redirect_urlopen
except Exception:
    pass

# Patch direct.gui.OnscreenGeom to no-op transform calls when self is empty.
# Several decompiled widget configs end up handing DirectFrame a geom that
# resolves to an empty NodePath; in Panda3D 1.10 setScale/setPos/setHpr on an
# empty NodePath assert. Make those a silent no-op so the GUI still builds.
try:
    from direct.gui import OnscreenGeom as _OSG
    from panda3d.core import NodePath as _NP
    _orig_init = _OSG.OnscreenGeom.__init__

    def _safe_init(self, *a, **kw):
        try:
            _orig_init(self, *a, **kw)
        except AssertionError:
            # Leave self as the empty NodePath; widget will simply render
            # without a geom.
            pass

    _OSG.OnscreenGeom.__init__ = _safe_init
except Exception:
    pass

# Patch direct.gui.OnscreenText: in Panda3D 1.10 the getters for the `fg`,
# `bg`, `shadow`, `frame`, and `align` properties are name-mangled
# (``_OnscreenText__getFg`` etc.), so DirectGuiBase.cget('fg') — which
# expects a public ``getFg`` — raises ``AttributeError``. The decompiled
# InfoScreen.startBlink reads ``element['text_fg']`` for blink animations
# and crashes. Alias the public names back onto the class.
try:
    from direct.gui import OnscreenText as _OST
    _ost_cls = _OST.OnscreenText
    for _short in ("Fg", "Bg", "Shadow", "Frame", "Align"):
        _public = "get" + _short
        _mangled = "_OnscreenText__get" + _short
        if not hasattr(_ost_cls, _public) and hasattr(_ost_cls, _mangled):
            setattr(_ost_cls, _public, getattr(_ost_cls, _mangled))
except Exception:
    pass

from optparse import OptionParser
from direct.task.Task import TaskManager, Task
from panda3d.core import CollisionSphere, Fog
from panda3d.core import AmbientLight, DirectionalLight, LightAttrib, Vec3, Vec4
from panda3d.core import WindowProperties
from panda3d.core import Filename, BitMask32
from panda3d.core import LoaderOptions
from proto.framework.Service import handle, Command
from proto.framework.Configurable import Configurable
from proto.framework.TextCatalog import TextCatalog
from proto.framework.ResourceManager import ResourceManager
from proto.framework.utilities import createTask, removeTask, doMethodAfterNFrames
from proto.framework.fileUtilities import pathExists, switchFileFunctionsToVFS, fixPath
from proto.framework.utilities import printRefcounts, printUnreachableGarbage, getAllReferencesOfType
from proto.framework.LocalSettings import LocalSettings
from proto.libs.massive.AdClient import AdClient, getAdRunnable
from proto.engine.cameras.FollowCamera import FollowCamera
from proto.engine.StaticModel import StaticModel
from proto.engine.CollisionSystem import CollisionSystem
from proto.engine.Light import Light
from proto.game.Application import Panda3dApplication, getHomeDirectory, initializeLogging
from proto.gui.GuiElement import GuiElement
import client.libs.network.ProtocolDatatypesPrettyPrinter
import client.libs.gameobjects.LightPointClient
import client.libs.gameobjects.WayPointClient
import client.libs.TutorialObjectClient
from client.libs.AchievementLog import AchievementLog
from client.libs.AccountStateMessageHandler import AccountStateMessageHandler
from client.libs.AnimationSwitcher import AnimationSwitcher
from client.libs.Chat import Chat
from client.libs.ContainerMessageHandler import ContainerMessageHandler
from client.libs.CustomizableAvatarFactory import CustomizableAvatarFactory
from client.libs.EmoteSystem import EmoteSystem
from client.libs.GameOptions import GameOptions
from client.libs.GhostSorter import GhostSorter
from client.libs.ItemFactory import ItemFactory
from client.libs.MiniGames import MiniGames
from client.libs.Money import Money
from client.libs.NpcCategoryMessageHandler import NpcCategoryMessageHandler
from client.libs.PaymentTransactionHandler import PaymentTransactionHandler
from client.libs.DialogManager import DialogManager
from client.libs.PlayerCharacterBase import PlayerCharacterBase
from client.libs.PlayerCharacterFactory import PlayerCharacterFactory
from client.libs.PlayerCharacterRegistry import getOwnPlayer
from client.libs.PlayerGroup import PlayerGroup
from client.libs.PlayerGroupMessageHandler import PlayerGroupMessageHandler
from client.libs.PlayerProgressLogic import PlayerProgressLogic
from client.libs.PortalSystem import PortalSystem
from client.libs.ReceivedNewItemsHandler import ReceivedNewItemsHandler
from client.libs.SectorRegistry import SectorRegistry
from client.libs.TargetArrowLogic import TargetArrowLogic
from client.libs.TextOutputDispatcher import TextOutputDispatcher
from client.libs.TutorialManager import TutorialManager
from client.libs.TimeTest import TimeTest
from client.libs.Version import Version
from client.libs.BackgroundLoaderPriorities import BackgroundLoaderPriorities
from client.libs.NewspaperLogic import NewspaperLogic
from client.libs.debugUtilities import saveCurrentGameStatus, appEvent
from client.libs.gameobjects.GameObjectAnswerHandler import GameObjectAnswerHandler
from client.libs.gameobjects.GameObjectEventFilter import GameObjectEventFilter
from client.libs.gameobjects.GameObjectTooltipDisplay import GameObjectTooltipDisplay
from client.libs.gameobjects.TutorialVisualization import TutorialVisualization
from client.libs.gui.AchievementUnlockedVisualization import AchievementUnlockedVisualization
from client.libs.gui.GuiFactory import GuiFactory
from client.libs.gui.gamegui.GameGUI import GameGUI
from client.libs.gui.gamegui.LoadingScreenLogic import LoadingScreenLogic
from client.libs.gui.GuiSounds import GuiSounds
from client.libs.gui.TextPropertiesConfigurator import TextPropertiesConfigurator
from client.libs.gui.dialogs.MainMenu import MainMenu
from client.libs.gui.dialogs.SecondLoginScreen import SecondLoginScreen
from client.libs.gui.dialogs.FirstLoginScreen import FirstLoginScreen
from client.libs.gui.gamegui.ColorCodeManager import ColorCodeManager
from client.libs.gui.gamegui.DialogFactory import DialogFactory
from client.libs.gui.gamegui.GuiFacade import GuiFacade
from client.libs.network.HttpDownloader import HttpDownloader
from client.libs.network.AnswerDispatcher import AnswerDispatcher
from client.libs.network.Handler import Handler
from client.libs.network.LoginLogout import logout, LoginHandler
from client.libs.network.Message import MessageOut
from client.libs.network.MessageDispatcher import MessageDispatcher
from client.libs.network.Networking import Networking
from client.libs.network.ServerListRequestHandler import ServerListRequestHandler
from client.libs.network.Protocol import switchToServerMsg, switchToChatServerMsg, rejectedMsg, factionIDToString
from client.libs.network.ProtocolDatatypes import ResourceID, Position, Heading, String
from client.libs.gui.dialogs.BgViewerScreen import BgViewerScreen
from client.libs.gui.dialogs.CharacterCustomizeScreen import CharacterCustomizeScreen
from client.libs.gui.dialogs.CharacterSelectionScreen import CharacterSelectionScreen, CharacterSelectionInfo
from client.libs.gui.dialogs.MusicManager import MusicManager
from client.libs.gui.dialogs.CityMapDialog import CityMapLogic
from client.libs.gui.dialogs.DressingRoomDialog import DressingRoomDialog
from client.libs.TutorialLogic import TutorialLogic
from client.libs.ExternallyCreatedCharacterInfo import ExternallyCreatedCharacterInfo
from client.libs.socialnetworks.SocialNetworkRenderer import SocialNetworkRenderer
from client.libs.socialnetworks.TwitterAnnouncer import TwitterAnnouncer
from client.libs.socialnetworks.FacebookAnnouncer import FacebookAnnouncer
from client.libs.socialnetworks.SocialNetworkAnnouncementFilter import SocialNetworkAnnouncementFilter
import client.libs.globalObjects as globalObjects
from client.libs.debugging import printSceneGraphWithCallstack
try:
    from client.libs.debugging import createDebugHud
except ImportError:

    def createDebugHud(parent, pos, scale, version, currentSector, playerCharacter):
        pass


try:
    from client.libs.feedbacksystem.FeedbackSystemEventHandler import FeedbackSystemEventHandler
except ImportError:

    class FeedbackSystemEventHandler():

        @classmethod
        def instantiateSingleton(cls, *args):
            pass

        @classmethod
        def resetSingleton(cls, *args):
            pass


externallyCreatedCharacterFilename = 'TempCharacterInfo.ini'

class ClientApp(Panda3dApplication, Networking, Configurable):

    def __init__(self, configPath, serverIP, port, username, password, timetest, extraParams = ()):
        initializeLogging()
        logging.info('logging initialized')
        self.initializeMultifile(mountMultifile='data/main.mf', unmountRegularFilesystem=False)
        self.localSettings = LocalSettings(getHomeDirectory() + 'local.settings')
        self.options = GameOptions('data/config/defaultOptions.ini', self.localSettings)
        self.options.setOptionsBeforePandaStart()
        Panda3dApplication.__init__(self, prcFileName='data/config/config.prc',
                                    mappingFileName='data/config/mapping.ini',
                                    antialias=False,
                                    size=self.localSettings.get('displaySize', None),
                                    fullscreen=(False if sys.platform != 'win32' else self.localSettings.get('fullscreen', None)),
                                    display=(None if sys.platform != 'win32' else self.localSettings.get('display', None)),
                                    useBackgroundThread=True
                                    )
        self.setWindowTitle('7Million')
        self.options.setOptionsAfterPandaStart()
        self.localSettings.write()
        appEvent('Started new session')
        self.timetest = timetest
        self.__useStreaming = True
        self.__useSecureConnection = False
        self.__quitWhenNoConnection = False
        self.__fireEventsTask = None
        self.__garbageTask = None
        self.__useDebugHud = False
        self.__maxUserLevel = 1
        ResourceManager.getSingleton().setLoaderOptions(LoaderOptions.LFNoCache)
        Configurable.__init__(self, configPath)
        self.initialize()
        if self.timetest is not None:
            tt = TimeTest(fixPath(self.timetest))
            if tt.getSector():
                self.timetest = tt
                self.__quitWhenNoConnection = False
            else:
                logging.warning('Bad timetest config, skipping the timetest')
                self.timetest = None
        self.isShutDown = True
        self.camera = None
        self.guiFacade = None
        self.cityMapLogic = None
        self.receivedNewItemsHandler = None
        self.tutorialVisualization = None
        self.tal = None
        self.mainMenu = None
        self.inspector = None
        self.ghostSorter = None
        Version.instantiateSingleton('data/config/version.ini')
        base.disableMouse()
        logging.info('Loading Text Resources...')
        textCatalog = TextCatalog.instantiateSingleton('data/texts')
        textCatalog.setEncoding('utf-8')
        textCatalog.setActiveLanguage(self.localSettings['activeLanguage'])
        mode = Networking.mNormal
        dieIfNoConnection = False
        for param in extraParams:
            if param.lower() == 'record':
                logging.info('Network stream recording enabled.')
                mode = Networking.mRecord
            if param.lower() == 'dieifnoconnection':
                dieIfNoConnection = True
            if param.lower() == 'resetlocalsettin':
                self.localSettings.reset()

        ColorCodeManager.instantiateSingleton('data/config/colorCodeManager.ini')
        GuiFactory.instantiateSingleton('data/config/guiFactory.ini')
        LoadingScreenLogic.instantiateSingleton('data/config/dialogs/LoadingScreen.ini')
        GuiSounds.instantiateSingleton('data/config/guiSounds.ini')
        DialogFactory.instantiateSingleton('data/config/dialogFactory.ini')
        AnimationSwitcher.instantiateSingleton('data/config/AnimationSwitcher.ini')
        clientVersion = Version.getSingleton()
        logging.info('Starting client %s...', clientVersion)
        tpc = TextPropertiesConfigurator('data/config/textPropertiesConfigurator.ini')
        tpc = None
        GuiElement.TooltipFactory = globalObjects.getTooltipFactory()
        AdClient.initialize('data/config/massive.ini')
        self.serverListRequestHandler = ServerListRequestHandler(self.localSettings['activeLanguage'])
        errorMsg = self.serverListRequestHandler.createServerList()
        if errorMsg is None or self.timetest is not None:
            if self.timetest is None:
                server = self.serverListRequestHandler.getSelectedServer()
                if server:
                    if serverIP is None:
                        serverIP = server.getAddress()
                    if port is None:
                        port = server.getPort()
            Networking.__init__(self, serverIP, port, mode, self.__useSecureConnection)
            self.username = username
            self.password = password
            self.startLogin()
        else:
            self.showConnectionErrorMsgBox(TextCatalog.getClienttext('initialConnectionError', decodeStringEscape=True), handler=sys.exit)

    def startLogin(self):
        GuiElement.TooltipFactory = globalObjects.getTooltipFactory()
        ColorCodeManager.instantiateSingleton('data/config/colorCodeManager.ini')
        GuiFactory.instantiateSingleton('data/config/guiFactory.ini')
        LoadingScreenLogic.instantiateSingleton('data/config/dialogs/LoadingScreen.ini')
        GuiSounds.instantiateSingleton('data/config/guiSounds.ini')
        DialogFactory.instantiateSingleton('data/config/dialogFactory.ini')
        AnimationSwitcher.instantiateSingleton('data/config/AnimationSwitcher.ini')
        self.addCommand(Command('save gamestatus', saveCurrentGameStatus))
        self.addCommand(Command('collect garbage', self.garbageCollectCommand))
        if self.mountMultifile is not None:
            HttpDownloader.instantiateSingleton('data/config/httpDownloader.ini')
            BackgroundLoaderPriorities.instantiateSingleton('data/config/backgroundLoader.ini')
        self.lastResult = None
        if not self.timetest:
            self.bgViewerScreen = BgViewerScreen('data/config/dialogs/bgViewerScreen.ini')
        else:
            self.bgViewerScreen = None
        self.loginScreen = None
        self.characterCustomizeScreen = None
        self.characterSelectionScreen = None
        CustomizableAvatarFactory.instantiateSingleton('data/config/customizableAvatarFactory.ini')
        logging.info('Creating Answer- and MessageDispatcher...')
        self.messageDispatcher = MessageDispatcher()
        self.answerDispatcher = AnswerDispatcher()
        MessageOut.network = self
        MessageOut.answerProtocolHandler = self.answerDispatcher
        self.answerDispatcher.next = self.messageDispatcher
        self.cityMapLogic = CityMapLogic(self.messageDispatcher)
        globalObjects.sectorRegistry = SectorRegistry('data/config/sectorRegistry.ini', self.messageDispatcher, self.getUseStreaming())
        self.musicManager = MusicManager('data/config/dialogs/MusicManager.ini')
        TutorialLogic.instantiateSingleton(self.messageDispatcher, False)
        self.externallyCreatedCharacter = ExternallyCreatedCharacterInfo(externallyCreatedCharacterFilename)
        self.lastScreen = 'FirstLoginScreen'
        self.loginHandler = LoginHandler(self)
        if self.timetest:
            self.proceedWithLogin(self.timetest.getObjectID(), self.timetest.getName(), 0)
        elif self.username is not None and self.password is not None:
            self.localSettings['playerName'] = self.username
            self.showSecondLoginScreen(True)
            self.loginScreen.enterNameAndPassword(self.username, self.password)
        elif self.localSettings.isFirstTime() or self.localSettings.get('playerName', None) is None:
            blp = BackgroundLoaderPriorities.getSingleton()
            if blp:
                blp.startDownloading()
            if not self.externallyCreatedCharacter.hasCharacterInfo():
                self.showFirstLoginScreen()
            else:
                self.showCharacterCustomizeScreen()
        else:
            self.showSecondLoginScreen()

    def cleanUpLoginScreens(self):
        if self.loginScreen:
            self.loginScreen.destroy()
            self.loginScreen = None
        if self.characterCustomizeScreen:
            self.characterCustomizeScreen.destroy()
            self.characterCustomizeScreen = None
        if self.characterSelectionScreen:
            self.characterSelectionScreen.destroy()
            self.characterSelectionScreen = None

    def showFirstLoginScreen(self):
        self.cleanUpLoginScreens()
        self.lastScreen = 'FirstLoginScreen'
        self.loginScreen = FirstLoginScreen(self.getVersion(), self, self.showSecondLoginScreen, self.quit, self.showCharacterCustomizeScreen, self.loginHandler.doVersionCheck)

    def showSecondLoginScreen(self, characterToSelect = None):
        self.cleanUpLoginScreens()
        self.lastScreen = 'SecondLoginScreen'
        self.loginScreen = SecondLoginScreen(self.getVersion(), self, self.serverListRequestHandler, self.loginHandler, self.localSettings, self.quit, self.showCharacterSelectionScreen, self.showCharacterCustomizeScreen, characterToSelect=characterToSelect)

    def showCharacterCustomizeScreen(self, showAssignedDialog = False):
        self.cleanUpLoginScreens()
        self.characterCustomizeScreen = CharacterCustomizeScreen('data/config/dialogs/characterCustomizeScreen.ini', self, self.serverListRequestHandler, self.loginHandler, False, self.goBack, self.proceedWithLogin, self.bgViewerScreen, showAssignedDialog=showAssignedDialog, externallyCreatedCharacterInfo=self.externallyCreatedCharacter)

    def showCharacterCustomizeScreenForExistingAccount(self):
        self.cleanUpLoginScreens()
        self.characterCustomizeScreen = CharacterCustomizeScreen('data/config/dialogs/characterCustomizeScreen.ini', self, self.serverListRequestHandler, self.loginHandler, True, self.showCharacterSelectionScreenAgain, self.proceedWithLogin, self.bgViewerScreen)

    def showCharacterSelectionScreen(self, result, characterToSelect = None):
        self.lastResult = result
        self.cleanUpLoginScreens()
        characterInfos = []
        for charInfo in result:
            characterInfos.append(CharacterSelectionInfo(*charInfo))

        self.__setMaxUserLevel(characterInfos)
        self.characterSelectionScreen = CharacterSelectionScreen('data/config/dialogs/characterSelectionScreen.ini', None, self.loginHandler, self.goBack, self.proceedWithLogin, self.showCharacterCustomizeScreenForExistingAccount, self.characterSelectionDeleteCharacter, characterInfos, self.serverListRequestHandler.getSelectedServer().getName(), self.bgViewerScreen, maxUserLevelCallback=self.__setMaxUserLevel)
        if characterToSelect:
            self.characterSelectionScreen.enterCityClickHandler()

    def __setMaxUserLevel(self, characterInfos):
        self.__maxUserLevel = max([1] + [ each.skillLevel for each in characterInfos ])

    def characterSelectionDeleteCharacter(self, result):
        self.lastResult = result

    def showCharacterSelectionScreenAgain(self):
        if self.lastResult is not None:
            self.showCharacterSelectionScreen(self.lastResult, None)
        else:
            logging.error('Could not open CharacterSelectionScreen again because it has not been opened before')

    def goBack(self, logout = False):
        if logout:
            self.disconnect()
        if self.lastScreen == 'FirstLoginScreen':
            self.showFirstLoginScreen()
        elif self.lastScreen == 'SecondLoginScreen':
            self.showSecondLoginScreen()

    def taskFireEvents(self, taskdata):
        self.fireAllEvents()
        return Task.cont

    def showConnectionErrorMsgBox(self, text, handler = None):
        self.closeMsgBox()
        if handler is None:
            handler = self.shutDown
        messenger.send('InputFieldFocusIn')
        df = DialogFactory.getSingleton()
        if df:
            self.messageBox = df.createDialog(text, ['buttonOk'], [handler], [[]])
            if self.messageBox:
                df.shadeWindow()
                self.messageBox.reparentTo(globalObjects.getCenter())
                self.messageBox.setPos(-self.messageBox.getDimensions() / 2)
            else:
                logging.error('could not create msgbox dialog.')
                self.__quit()
        else:
            logging.error('DialogFactory could not create msgbox dialog.')
            self.__quit()
        return

    def failedLogin(self):
        if self.isMsgBoxOpen() and self.loginScreen is not None:
            self.closeMsgBox()
        else:
            self.showConnectionErrorMsgBox(TextCatalog.getClienttext('connectionError'))

    def proceedWithLogin(self, ownPlayerID, username, faction):
        if self.musicManager:
            self.musicManager.destroy()
            self.musicManager = None
        if self.__quitWhenNoConnection and not self.connected():
            self.showConnectionErrorMsgBox(TextCatalog.getClienttext('connectionError'))
            return
        self.cleanUpLoginScreens()
        self.externallyCreatedCharacter = None
        if os.path.exists(externallyCreatedCharacterFilename):
            os.unlink(externallyCreatedCharacterFilename)
        externallyCreatedCharacterFilenameINC = os.path.splitext(externallyCreatedCharacterFilename)[0] + '.inc'
        if os.path.exists(externallyCreatedCharacterFilenameINC):
            os.unlink(externallyCreatedCharacterFilenameINC)
        if self.bgViewerScreen is not None:
            self.bgViewerScreen.destroy()
            self.bgViewerScreen = None
        if 'playerName' in self.localSettings:
            LoadingScreenLogic.getSingleton().startLoading()
        else:
            factionName = factionIDToString.get(faction, '').lower()
            LoadingScreenLogic.getSingleton().startLoading(factionName=factionName, showHint=0)
        self.username = username
        self.localSettings['playerName'] = username
        LoadingScreenLogic.getSingleton().updateLoadingProgress(0, 1, 20)
        LoadingScreenLogic.getSingleton().updateLoadingProgress(0, 2, 20)
        self.goAnswerHandler = GameObjectAnswerHandler(self.answerDispatcher)
        logging.info('Creating the item factory')
        globalObjects.itemFactory = ItemFactory(self.messageDispatcher, self.answerDispatcher)
        globalObjects.itemFactory.createInspectContainer()
        globalObjects.itemFactory.createDuelContainers()
        globalObjects.itemFactory.createTradeContainers()
        LoadingScreenLogic.getSingleton().updateLoadingProgress(0, 3, 20)
        minigames = MiniGames.instantiateSingleton('data/config/miniGames.ini')
        LoadingScreenLogic.getSingleton().updateLoadingProgress(0, 4, 20)
        logging.info('Creating PlayerCharacterFactory')
        PlayerCharacterFactory.instantiateSingleton('data/config/playerCharacterFactory.ini', self.messageDispatcher, self.answerDispatcher, ownPlayerID, self.loginHandler.temporaryCharacter)
        ownCharacter = getOwnPlayer()
        ownCharacter.deactivate()
        self.ghostSorter = GhostSorter()
        LoadingScreenLogic.getSingleton().updateLoadingProgress(0, 5, 20)
        self.guiFacade = GuiFacade(self.messageDispatcher, self.answerDispatcher)
        LoadingScreenLogic.getSingleton().updateLoadingProgress(0, 6, 20)
        GameObjectTooltipDisplay.instantiateSingleton(globalObjects.getTooltipFactory(), 'data/config/gameObjectTooltipDisplay.ini')
        LoadingScreenLogic.getSingleton().updateLoadingProgress(0, 7, 20)
        ContainerMessageHandler.instantiateSingleton(self.messageDispatcher, self.answerDispatcher)
        PaymentTransactionHandler.instantiateSingleton('data/config/PaymentTransactionHandler.ini', self.messageDispatcher)
        LoadingScreenLogic.getSingleton().updateLoadingProgress(0, 8, 20)
        AchievementLog.instantiateSingleton(self.messageDispatcher)
        LoadingScreenLogic.getSingleton().updateLoadingProgress(0, 9, 20)
        AccountStateMessageHandler.instantiateSingleton(self.messageDispatcher)
        DialogManager.instantiateSingleton(self.messageDispatcher, self.answerDispatcher, self.localSettings)
        LoadingScreenLogic.getSingleton().updateLoadingProgress(0, 10, 20)
        self.receivedNewItemsHandler = ReceivedNewItemsHandler(self.messageDispatcher, 'data/config/receivedNewItemsHandler.ini')
        LoadingScreenLogic.getSingleton().updateLoadingProgress(0, 11, 20)
        GameObjectEventFilter.instantiateSingleton()
        FeedbackSystemEventHandler.instantiateSingleton()
        LoadingScreenLogic.getSingleton().updateLoadingProgress(0, 12, 20)
        Money.instantiateSingleton(self.messageDispatcher)
        if not self.connected():
            PlayerCharacterBase.emptyAvatar = 'data/config/avatarMaleNormal.ini'
        LoadingScreenLogic.getSingleton().updateLoadingProgress(0, 13, 20)
        self.tal = TargetArrowLogic('data/config/TargetArrowLogic.ini', self.messageDispatcher, getOwnPlayer())
        portalSystem = PortalSystem.instantiateSingleton(self.answerDispatcher, globalObjects.sectorRegistry)
        portalSystem.addPortalCollider(getOwnPlayer().collision.collisionName)
        LoadingScreenLogic.getSingleton().updateLoadingProgress(0, 14, 20)
        logging.info('Creating Group classes')
        PlayerGroup.instantiateSingleton()
        self.playerGroupMessageHandler = PlayerGroupMessageHandler(self.messageDispatcher, self.answerDispatcher)
        NpcCategoryMessageHandler.instantiateSingleton('data/config/npcCategory.ini', self.messageDispatcher)
        LoadingScreenLogic.getSingleton().updateLoadingProgress(0, 15, 20)
        self.dressingRoom = DressingRoomDialog()
        logging.info('creating mini games environment...')
        minigames.initializeMinigames(self.messageDispatcher, GameGUI.getSingleton().getMiniGameUnitFrame())
        LoadingScreenLogic.getSingleton().updateLoadingProgress(0, 16, 20)
        logging.info('Creating cameras...')
        self.camera = FollowCamera('data/cameras/follow.ini', getOwnPlayer())
        self.camera.activate()
        logging.info('Creating Chat...')
        chat = Chat.instantiateSingleton('data/config/chat.ini')
        chat.setup(self.messageDispatcher, self.username, ownCharacter=getOwnPlayer())
        TextOutputDispatcher.instantiateSingleton('data/config/TextOutputDispatcher.ini')
        EmoteSystem.instantiateSingleton('data/config/emoteSystem.ini')
        PlayerProgressLogic.instantiateSingleton()
        AchievementUnlockedVisualization.instantiateSingleton()
        LoadingScreenLogic.getSingleton().updateLoadingProgress(0, 17, 20)
        logging.info('Enabling Particle Systems...')
        base.enableParticles()
        self.addCommand(Command('toggleMainMenu', self.toggleMainMenu))
        self.mainMenu = MainMenu(self.answerDispatcher, self.options, self.shutDown, self.__quitNextFrame)
        self.isShutDown = False
        self.inspector = None
        if self.__useDebugHud:
            self.inspector = createDebugHud(globalObjects.getBottomRight(), (-285, -100), (13, -13), self.getVersion(), globalObjects.sectorRegistry.getCurrentSector(), getOwnPlayer())
        LoadingScreenLogic.getSingleton().updateLoadingProgress(0, 18, 20)
        self.tutorialVisualization = TutorialVisualization('data/config/TutorialVisualization.ini')
        TutorialManager.instantiateSingleton(self.tutorialVisualization, self.localSettings)
        npl = NewspaperLogic.instantiateSingleton('data/config/newspaper.ini', self.messageDispatcher, self.localSettings)
        npl.feedNewspaperFromIni()
        LoadingScreenLogic.getSingleton().updateLoadingProgress(0, 19, 20)
        self.messageDispatcher.registerHandler(switchToServerMsg, Handler(self.switchToServerHandler))
        self.messageDispatcher.registerHandler(switchToChatServerMsg, Handler(self.switchToChatServerHandler))
        if self.masterListener:
            self.masterListener.setMessageDispatcher(self.answerDispatcher)
        if self.masterListener:
            self.gameListener.setMessageDispatcher(self.answerDispatcher)
        LoadingScreenLogic.getSingleton().updateLoadingProgress(0, 20, 20)
        logging.info('adding task for dispatcing network events')
        self.__fireEventsTask = createTask(self.taskFireEvents, 'Fire events', -30)
        self.__garbageTask = createTask(self.garbageCollectTask)
        ownCharacter.setName(username)
        self.__setupSocialNetworks()
        if not self.connected():
            if self.timetest:
                globalObjects.sectorRegistry.enter(self.timetest.getSector(), self.timetest.getPos(), self.timetest.getHeading(), False, [], [], [], False)
                self.timetest.activate()
            else:
                globalObjects.sectorRegistry.enter(ResourceID(1), Position(0, -30, 0), Heading(0), False, [], [], [], False)

    def __setupSocialNetworks(self):
        twitterFilter = SocialNetworkAnnouncementFilter.makeForTwitter(self.options)
        twitterAnnouncer = TwitterAnnouncer(self.options)
        self.twitterSocialNetworkRenderer = SocialNetworkRenderer(twitterFilter, twitterAnnouncer)
        facebookFilter = SocialNetworkAnnouncementFilter.makeForFacebook(self.options)
        facebookAnnouncer = FacebookAnnouncer(self.options)
        self.facebookSocialNetworkRenderer = SocialNetworkRenderer(facebookFilter, facebookAnnouncer)
        messenger.send('playerHasLoggedIn')

    def __getGarbageReportLine(self, g):
        ret = '%x, %s, %r' % (id(g), type(g), g)
        if hasattr(g, 'init_stacktrace'):
            ret = ret + g.init_stacktrace
        return ret

    def __garbageCollect(self, report):
        global _checkForGarbage
        if _checkForGarbage:
            garbageCollected = gc.collect()
            garbage = gc.garbage[-garbageCollected:]
            if len(garbage) > 0:
                garbageStr = '\n'.join([ self.__getGarbageReportLine(g) for g in garbage ])
                logging.error('Garbage detected \n %s', garbageStr)
        else:
            gc.collect()

    def garbageCollectCommand(self):
        self.__garbageCollect('garbageCollectCommand')

    def garbageCollectTask(self, task):
        self.__garbageCollect('garbageCollectTask')
        logging.debug('collecting garbage')
        task.delayTime = random.randint(300, 420)
        return task.again

    def getVersion(self):
        return Version.getSingleton()

    @handle('window-event')
    def pauseAdCollection(self, window):
        ar = getAdRunnable()
        if ar:
            if window.getProperties().getForeground():
                ar.unpause(2)
            else:
                ar.pause(2)

    @handle('master_connection_dropped', 'game_connection_dropped')
    def connectionDropped(self):
        self.showConnectionErrorMsgBox(TextCatalog.getClienttext('masterServerDisconnected'))

    def isMsgBoxOpen(self):
        ret = False
        if hasattr(self, 'messageBox'):
            ret = self.messageBox is not None
        return ret

    def closeMsgBox(self):
        if self.isMsgBoxOpen():
            self.messageBox.destroy()
            self.messageBox = None

    def shutDown(self):
        messenger.send('playerHasLoggedOut')
        self.closeMsgBox()
        self.disconnect()
        self.closeMsgBox()
        self.isShutDown = True
        base.win.setClearColorActive(1)
        self.goAnswerHandler = None
        if self.twitterSocialNetworkRenderer is not None:
            self.twitterSocialNetworkRenderer.destroy()
            self.twitterSocialNetworkRenderer = None
        if self.facebookSocialNetworkRenderer is not None:
            self.facebookSocialNetworkRenderer.destroy()
            self.facebookSocialNetworkRenderer = None
        if self.cityMapLogic is not None:
            self.cityMapLogic.destroy()
            self.cityMapLogic = None
        if self.bgViewerScreen is not None:
            self.bgViewerScreen.destroy()
            self.bgViewerScreen = None
        if globalObjects.itemFactory is not None:
            globalObjects.itemFactory.destroy()
            globalObjects.itemFactory = None
        MiniGames.resetSingleton()
        if self.guiFacade is not None:
            self.guiFacade.destroy()
            self.guiFacade = None
        GameObjectTooltipDisplay.resetSingleton()
        ContainerMessageHandler.resetSingleton()
        PaymentTransactionHandler.resetSingleton()
        AchievementLog.resetSingleton()
        AccountStateMessageHandler.resetSingleton()
        DialogManager.resetSingleton()
        df = DialogFactory.getSingleton()
        if df:
            df.unShadeWindow()
        if self.receivedNewItemsHandler is not None:
            self.receivedNewItemsHandler.destroy()
            self.receivedNewItemsHandler = None
        GameObjectEventFilter.resetSingleton()
        FeedbackSystemEventHandler.resetSingleton()
        Money.resetSingleton()
        TutorialManager.resetSingleton()
        if self.tutorialVisualization is not None:
            self.tutorialVisualization.destroy()
            self.tutorialVisualization = None
        if self.tal is not None:
            self.tal.destroy()
            self.tal = None
        PortalSystem.resetSingleton()
        CollisionSystem.resetSingleton()
        collSys = CollisionSystem.instantiateSingleton()
        collSys.activate()
        PlayerGroup.resetSingleton()
        self.playerGroupMessageHandler = None
        NpcCategoryMessageHandler.resetSingleton()
        if self.camera is not None:
            self.camera.destroy()
            self.camera = None
        Chat.resetSingleton()
        TextOutputDispatcher.resetSingleton()
        EmoteSystem.resetSingleton()
        PlayerProgressLogic.resetSingleton()
        AchievementLog.resetSingleton()
        AchievementUnlockedVisualization.resetSingleton()
        if self.hasCommand('toggleMainMenu'):
            self.removeCommand('toggleMainMenu')
        if self.hasCommand('save gamestatus'):
            self.removeCommand('save gamestatus')
        if self.mainMenu is not None:
            self.mainMenu.destroy()
            self.mainMenu = None
        if self.inspector is not None:
            self.inspector.destroy()
            self.inspector = None
        NewspaperLogic.resetSingleton()
        TutorialLogic.resetSingleton()
        self.messageDispatcher.reset()
        self.answerDispatcher.reset()
        if globalObjects.sectorRegistry is not None:
            globalObjects.sectorRegistry.destroy()
            globalObjects.sectorRegistry = None
        if self.dressingRoom is not None:
            self.dressingRoom.destroy()
            self.dressingRoom = None
        PlayerCharacterFactory.resetSingleton()
        if self.ghostSorter is not None:
            self.ghostSorter.deactivate()
            self.ghostSorter = None
        self.cleanUpLoginScreens()
        self.loginHandler = None
        globalObjects.destroyPickerUpdater()
        self.__garbageCollect('ClientApp.shutDown')
        if self.__fireEventsTask:
            removeTask(self.__fireEventsTask)
            self.__fireEventsTask = None
        if self.__garbageTask:
            removeTask(self.__garbageTask)
            self.__garbageTask = None
        self.startLogin()

    def toggleMainMenu(self):
        self.mainMenu.toggle()

    def quit(self):
        if self.isShutDown:
            self.__quit()
        else:
            self.mainMenu.show()
            self.mainMenu.exitGameClickHandler()

    def __quitNextFrame(self):
        doMethodAfterNFrames(1, self.__quit, [])

    def __quit(self):
        messenger.send('playerHasLoggedOut')
        if self.hasCommand('toggleMainMenu'):
            self.removeCommand('toggleMainMenu')
        if self.__fireEventsTask:
            self.__fireEventsTask = removeTask(self.__fireEventsTask)
        if self.gameClient:
            logout(self)
        self.disconnect()
        sys.exit()

    @handle('logout')
    def logout(self, message = None):
        if message is not None:
            self.showConnectionErrorMsgBox(message)
        else:
            self.shutdown()

    def switchToServerHandler(self, address, port, token):
        logging.info('Switching to game server: %s:%s', address, port)
        self.fireAllEvents()
        answer = self.switchToGameServer(address, port, token)
        if answer is not None and not answer.getID() == rejectedMsg:
            self.gameListener.setMessageDispatcher(self.answerDispatcher)
            self.messageDispatcher.dispatch(answer)
        else:
            logging.error('Switching game servers failed. Could not switch to: %s:%s', address, port)
            self.__quit()

    def switchToChatServerHandler(self, address, port, token):
        logging.info('Switching to chat server: %s:%s', address, port)
        self.switchToChatServer(address, port, token)
        self.chatListener.setMessageDispatcher(self.answerDispatcher)

    def setUseSecureConnection(self, value):
        self.__useSecureConnection = value

    def setQuitWhenNoConnection(self, value):
        self.__quitWhenNoConnection = value

    def setUseDebugHud(self, value):
        self.__useDebugHud = value

    def setUseStreaming(self, value):
        self.__useStreaming = value

    def getUseStreaming(self):
        return self.__useStreaming


if pathExists(getHomeDirectory() + 'clientArgs.settings'):
    argSettings = LocalSettings(getHomeDirectory() + 'clientArgs.settings')
    sys.argv = argSettings['args']
    argSettings.reset()
_checkForGarbage = False
if '-gc' in sys.argv:
    gc.enable()
    gc.set_debug(gc.DEBUG_SAVEALL)
    sys.argv.remove('-gc')
    _checkForGarbage = True
parser = OptionParser()
parser.add_option('-s', '--server', action='store', type='string', dest='serverIP')
parser.add_option('-t', '--port', action='store', type='int', dest='port')
parser.add_option('-u', '--user', action='store', type='string', dest='username')
parser.add_option('-p', '--password', action='store', type='string', dest='password')
parser.add_option('', '--timetest', action='store', type='string', dest='timetest')
options, args = parser.parse_args()
# Default to the local development server stack when no overrides are given.
if options.serverIP is None:
    options.serverIP = os.environ.get("SEVENMILLION_HOST", "127.0.0.1")
if options.port is None:
    options.port = int(os.environ.get("SEVENMILLION_PORT", "8181"))
if options.username is None:
    options.username = os.environ.get("SEVENMILLION_USER", "tester")
if options.password is None:
    options.password = os.environ.get("SEVENMILLION_PASS", "secret")
app = ClientApp('data/config/client.ini', options.serverIP, options.port, options.username, options.password, options.timetest, args)
app.run()

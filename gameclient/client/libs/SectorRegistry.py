# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\SectorRegistry.pyo
# Compiled at: 2009-12-01 03:22:38
import logging, os
from panda3d.core import Vec3, Vec4, TransparencyAttrib
from direct.interval.IntervalGlobal import Sequence, LerpColorScaleInterval, Func, Wait
from proto.framework.Configurable import Configurable
from proto.framework.Runnable import Runnable
from proto.framework.utilities import snapToGrid
from proto.engine.CameraManager import CameraManager
from proto.engine.SoundSource import SoundSource
from proto.framework.fileUtilities import pathExists
from proto.framework.TextCatalog import TextCatalog
from proto.libs.massive.AdClient import AdClient
from client.libs.network.Protocol import enterSectorMsg, worldObjectsNotificationMsg, switchRepresentationMsg, cameraUpdateNotificationMsg
from client.libs.network.Protocol import clientFinishedTutorialMsg
from client.libs.network.ProtocolDatatypes import ObjectID
from client.libs.PlayerCharacterFactory import PlayerCharacterFactory
from client.libs.PlayerCharacterRegistry import getOwnPlayer, stopOwnPlayer, deactivateOwnPlayer, stashOwnPlayer
from client.libs.TargetsForSector import TargetsForSector
from client.libs.gameobjects.Camera import Camera
from client.libs.gameobjects.MiniGameTrigger import MiniGameTrigger
from client.libs.network.Handler import Handler, LookupHandler
from client.libs.network.Message import MessageOut
from client.libs.Sector import Sector
from client.libs.TutorialManager import TutorialManager
from client.libs.DialogManager import DialogManager
from client.libs.gui.gamegui.ChatBubbleManager import ChatBubbleManager
from client.libs.gui.gamegui.MiniMap import MiniMap
from client.libs.gui.gamegui.LoadingScreenLogic import LoadingScreenLogic
from client.libs.AnimationSwitcher import AnimationSwitcher
import client.libs.globalObjects as globalObjects
from client.libs.gui.gamegui.LoadingScreenLogic import LoadingScreenProgress
from client.libs.TutorialLogic import isTutorialEnabled, wasTutorialEnabled
from client.libs.gui.dialogs.StoryScreen import StoryScreen
from client.libs.gui.gamegui.DialogFactory import DialogFactory
from client.libs.gui.gamegui.GameGUI import GameGUI
from proto.gui.GuiElement import GuiElement

def getSectorNameFromID(id):
    name = None
    sr = globalObjects.sectorRegistry
    if sr:
        sector = sr.sectors.get(id)
        if sector:
            name = os.path.split(sector.getLevelPath())[1]
    return name


def enableMainGameInput(flag):
    gui = GameGUI.getSingleton()
    if gui:
        gui.enableMainGameInput(flag, GameGUI.LB_LOADING)
    return gui


def startLoadingScreen():
    loadingScreen = LoadingScreenLogic.getSingleton()
    if loadingScreen:
        loadingScreen.startLoading()
    return loadingScreen


def deactivateCameraBeforeTeleportToAvoidCameraFlight():
    camera = CameraManager.getSingleton().getActiveCamera()
    if camera:
        camera.deactivate()
    return camera


def deactivateInput():
    df = DialogFactory.getSingleton()
    if df:
        df.shadeWindow(withColor=Vec4(0, 0, 0, 1))
    enableMainGameInput(False)
    return


class SectorRegistry(Configurable, Runnable, SoundSource):

    def __init__(self, configPath, messageDispatcher, useStreaming=False):
        self.__useStreaming = useStreaming
        self.sectors = {}
        self.currentSector = None
        self.targetsForSector = None
        self.__sectorsWithAds = []
        Configurable.__init__(self, configPath)
        scenesPath = self.pop('scenes', None)
        if scenesPath:
            self.load(scenesPath)
        self.musicLoopWaitTime = 0
        self.musicRestart = True
        self.musicRestartInterval = None
        self.musicPlaying = None
        Runnable.__init__(self, priority=15)
        self.initialize()
        self.activate()
        messageDispatcher.registerHandler(enterSectorMsg, Handler(self.enterSector))
        messageDispatcher.registerHandler(worldObjectsNotificationMsg, Handler(self.worldObjectsNotification, usesReceiveTime=True))
        messageDispatcher.registerHandler(switchRepresentationMsg, LookupHandler(self.lookupObject, (lambda inst, objectId, state: inst.setVisualState(state))))
        messageDispatcher.registerHandler(cameraUpdateNotificationMsg, LookupHandler(self.lookupObject, 'movementUpdateNotification', usesReceiveTime=True))
        self.__storyScreen = None
        return

    def destroy(self):
        self.stopMusic()
        self.removeAllSounds()
        self.deactivate()
        if self.currentSector:
            self.__leaveSector()
        self.sectors = {}
        if self.targetsForSector is not None:
            self.targetsForSector.destroy()
            self.targetsForSector = None
        return

    def setMusicLoopWaitTime(self, data):
        self.musicLoopWaitTime = data
        return

    def __notifyWorldObjects(self, receivedTime, updates, handlerName):
        called = 0
        for data in updates:
            object = self.lookupObject(data[0])
            if object is not None:
                handler = getattr(object, handlerName, None)
                if callable(handler):
                    called += 1
                    handler(receivedTime, *data[1:])
                else:
                    logging.error('Could not notify worldobject %s - function %s not found', object, handlerName)

        return called

    def worldObjectsNotification(self, receivedTime, miniGameTriggerStati, lootTriggerStati, obstacleStati, cameraStati):
        totalNotifications = 0
        for stati in [miniGameTriggerStati, lootTriggerStati, obstacleStati, cameraStati]:
            totalNotifications += self.__notifyWorldObjects(receivedTime, stati, 'updateNotification')

        if totalNotifications > 0:
            messenger.send('pickerTooltipUpdate')
            mm = MiniMap.getSingleton()
            if mm and self.currentSector:
                cameras = self.currentSector.getAllObjectsOfType(Camera)
                minigames = self.currentSector.getAllObjectsOfType(MiniGameTrigger)
                mm.setCamerasInfo(cameras)
                mm.setMiniGamesInfo(minigames)
        return

    def setSectorsWithAds(self, value):
        self.__sectorsWithAds = [v for v in value]
        return

    def getSectorsWithAds(self):
        return self.__sectorsWithAds

    def getCurrentSector(self):
        return self.currentSector

    def getCurrentSectorObject(self, objectID):
        object = None
        if self.currentSector:
            object = self.currentSector.getObject(objectID)
        return object

    def lookupObject(self, *args):
        obj = None
        if self.currentSector:
            objectID = args[0]
            obj = self.currentSector.getObject(objectID)
            if obj is None:
                logging.warning("SectorRegistry.lookupObject: lookup for object '%s' failed", objectID)
        return obj

    def register(self, sectorId, scenePath, levelPath):
        sector = self.sectors.get(sectorId, None)
        if sector:
            logging.warning("SectorRegistry.register: overwriting sector definiton for sector id '%s'", str(sectorId))
            sector.remove()
            self.sectors.pop(sectorId)
        sector = Sector(sectorId, scenePath, levelPath)
        if sector:
            self.sectors[sectorId] = sector
        else:
            logging.error("SectorRegistry.register: error creating sector with scene '%s'/level '%s'", scenePath, levelPath)
        return

    def loadSectorsData(self, data):
        try:
            for (key, value) in list(data.items()):
                self.register(ObjectID(key), value[0], value[1])

        except:
            logging.error('SectorRegistry.loadSectorsData: error loading sector data (%s)', str(data))

        return

    def enterSector(self, referencedSerial, sectorId, position, heading, isInstance, mapping, waypointCoordinates, waypointConnections, ghostStatus):
        if wasTutorialEnabled():
            deactivateInput()
            stopOwnPlayer()
            deactivateOwnPlayer()
            self.__destroyStoryScreen()
            GuiElement.setTooltipShowMask(0)
            restartMusic = self.__cleanupSector(isInstance)
            self.__storyScreen = StoryScreen('data/config/dialogs/tutorialOutroScreen.ini', (lambda : None), (self.__enterAfterStoryScreen, sectorId, position, heading, isInstance, mapping, waypointCoordinates, waypointConnections, ghostStatus, restartMusic))
        else:
            self.enter(sectorId, position, heading, isInstance, mapping, waypointCoordinates, waypointConnections, ghostStatus)
        return

    def __destroyStoryScreen(self):
        if self.__storyScreen is not None:
            self.__storyScreen.destroy()
            self.__storyScreen = None
        return

    def __enterAfterStoryScreen(self, sectorId, position, heading, isInstance, mapping, waypointCoordinates, waypointConnections, ghostStatus, restartMusic):
        self.__destroyStoryScreen()
        GuiElement.setTooltipShowMask(-1)
        self.__enter(sectorId, position, heading, isInstance, mapping, waypointCoordinates, waypointConnections, ghostStatus, (lambda : restartMusic))
        enableMainGameInput(True)
        MessageOut(clientFinishedTutorialMsg)
        return

    def enter(self, sectorId, position, heading, isInstance, mapping, waypointCoordinates, waypointConnections, ghostStatus):
        self.__enter(sectorId, position, heading, isInstance, mapping, waypointCoordinates, waypointConnections, ghostStatus, (lambda : self.__cleanupSector(isInstance)))
        return

    def __getZoneName(self):
        return os.path.splitext(os.path.split(self.currentSector.scenePath)[-1])[0].lower()

    def __enter(self, sectorId, position, heading, isInstance, mapping, waypointCoordinates, waypointConnections, ghostStatus, callbackRestartMusic):
        sector = self.sectors.get(sectorId, None)
        if sector:
            ownPlayerCharacter = stashOwnPlayer()
            if sector != self.currentSector:
                if not pathExists(sector.levelPath) and not os.path.exists(sector.levelPath + '.mf'):
                    logging.warning('sector %s: %s not found or mounted; entering empty sector', sector.getName(), sector.levelPath)
                startLoadingScreen()
                restartMusic = callbackRestartMusic()
                sector.enter(mapping, isInstance, self.__useStreaming)
                if restartMusic:
                    self.startMusic(isInstance)
                self.currentSector = sector
                adClient = AdClient.getGlobalPtr()
                if adClient:
                    zone = self.__getZoneName()
                    logging.info('zone name: %s', zone)
                    if zone in self.getSectorsWithAds():
                        logging.info('Entering zone: %s', zone)
                        adClient.enterZone(zone)
                    else:
                        logging.info('Not entered zone. (zones: %s)', (',').join(self.getSectorsWithAds()))
            if position is not None and heading is not None and ownPlayerCharacter is not None:
                logging.info('Teleporting character to spawn position..')
                camera = deactivateCameraBeforeTeleportToAvoidCameraFlight()
                ownPlayerCharacter.setPos(position)
                ownPlayerCharacter.setH(heading)
                ownPlayerCharacter.unstash()
                if camera:
                    camera.activate()
            if self.__useStreaming and position is not None:
                world = self.currentSector.getWorld()
                if world:
                    progressCounter = LoadingScreenProgress(2)
                    world.preload(position, progressController=progressCounter)
            mm = MiniMap.getSingleton()
            if self.currentSector and mm:
                mm.setSectorInfo(self.currentSector.levelPath, isInstance, str(self.currentSector.getName()), [coord for (coord,) in waypointCoordinates], waypointConnections)
            animationSwitcher = AnimationSwitcher.getSingleton()
            if animationSwitcher:
                if self.currentSector.isInstance():
                    animationSwitcher.switchAnims(ownPlayerCharacter, 'StealthOn')
                else:
                    animationSwitcher.switchAnims(ownPlayerCharacter, 'StealthOff')
            messenger.send('enterSector', [sectorId])
            messenger.send('lookForPlayerDialogReloadDropDowns')
        else:
            logging.warning('SectorRegistry.enter: failed to enter unknown sector %s - staying in current sector', sectorId)
        return

    def __leaveSector(self):
        adClient = AdClient.getGlobalPtr()
        if adClient:
            zone = self.__getZoneName()
            if zone in self.getSectorsWithAds():
                logging.info('Exiting zone: %s', zone)
                adClient.exitZone(zone)
        self.currentSector.leave()
        self.currentSector = None
        return

    def __cleanupSector(self, isInstance):
        pickerUpdater = globalObjects.getPickerUpdater()
        if pickerUpdater:
            pickerUpdater.unselect()
        tutorialManager = TutorialManager.getSingleton()
        if tutorialManager:
            tutorialManager.resetAllTutorialObjects()
        chatBubbleManager = ChatBubbleManager.getSingleton()
        if chatBubbleManager:
            chatBubbleManager.deleteAllChatBubbles()
        dialogManager = DialogManager.getSingleton()
        if dialogManager:
            dialogManager.closeAllDialogs(includingServerMessages=False)
        restartMusic = True
        if self.currentSector:
            if self.currentSector.inInstance != isInstance:
                self.stopMusic()
            else:
                restartMusic = False
            self.currentSector.leave()
            self.currentSector = None
            if PlayerCharacterFactory.getSingleton() is not None:
                PlayerCharacterFactory.getSingleton().destroyAllPlayers()
        return restartMusic

    def __getMusic(self, isInstance):
        if isInstance:
            return 'breakin'
        else:
            return 'theme'
        return

    def startMusic(self, isInstance):
        if self.musicRestart:
            if self.musicPlaying:
                self.stopMusic()
            musicName = self.__getMusic(isInstance)
            self.musicPlaying = self.getSound(musicName)
            if self.musicPlaying:
                self.playSound(musicName)
                if self.musicRestartInterval is None:
                    self.musicRestartInterval = Sequence(Wait(self.musicPlaying.length() + self.musicLoopWaitTime), Func(self.startMusic, isInstance))
                self.musicRestartInterval.start()
        return

    def stopMusic(self):
        if self.musicPlaying:
            self.musicPlaying.stop()
            self.musicPlaying = None
        if self.musicRestartInterval:
            self.musicRestart = False
            self.musicRestartInterval.finish()
            self.musicRestartInterval = None
            self.musicRestart = True
        return

    def tick(self, dt):
        if self.currentSector and self.__useStreaming:
            pc = getOwnPlayer()
            if pc:
                world = self.currentSector.getWorld()
                if world:
                    world.updateStreaming(pc.getPos())
        return

    def getOuterSectorIDsWithNameSorted(self):
        return self.targetsForSector.getOuterSectorIDsWithNameSorted()

    def getOuterSectorIDToSelect(self):
        return self.targetsForSector.getOuterSectorIDToSelect()

    def getTargetsForOuterSectorSorted(self, outerSectorID):
        return self.targetsForSector.getTargetsForOuterSectorSorted(outerSectorID)

    def setTargetsForSector(self, configPath):
        self.targetsForSector = TargetsForSector(configPath, self)
        return

    def getSectorByStableID(self, stableID):
        sectorID = self.targetsForSector.getSectorIDforStableID(stableID)
        if sectorID:
            return self.sectors.get(sectorID)
        else:
            return
        return


# return  # was bare module-level return

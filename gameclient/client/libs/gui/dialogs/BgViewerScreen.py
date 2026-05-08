# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\BgViewerScreen.pyo
# Compiled at: 2009-12-01 03:22:27
import os, logging
from panda3d.core import Vec3
from proto.framework.Configurable import Configurable
from proto.framework.fileUtilities import pathExists, fixedJoin
from proto.engine.WorldManager import WorldManager
from proto.engine.cameras.FixedCamera import FixedCamera
from proto.engine.Scene import Scene
from proto.engine.LightSet import LightSet
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.MsgBoxMixin import MsgBoxMixin
from client.libs.utilities import getCorrectedPath
from client.libs.gameobjects import manipulators

class BgViewerScreen(Configurable):

    def __init__(self, configPath):
        self.bgWorldManager = None
        self.bgCamera = None
        self.bgLightSet = None
        self.bgScene = None
        self.bgWorldManagers = {}
        self.bgCameras = {}
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def destroy(self):
        if self.bgScene:
            self.bgScene.clear()
        self.bgScene = None
        if self.bgCamera is not None:
            self.bgCamera.destroy()
            self.bgCamera = None
        for bgCamera in list(self.bgCameras.values()):
            bgCamera.destroy()

        self.bgCameras = {}
        if self.bgWorldManagers:
            for worldmanager in list(self.bgWorldManagers.values()):
                worldmanager.clear()

            self.bgWorldManagers = {}
            self.bgWorldManager = None
        if self.bgWorldManager:
            self.bgWorldManager.clear()
            self.bgWorldManager = None
        return

    def hide(self):
        if self.bgCamera:
            self.bgCamera.deactivate()
        if self.bgWorldManager:
            self.bgWorldManager.stash()
        return

    def show(self):
        if self.bgCamera:
            self.bgCamera.activate()
        if self.bgWorldManager:
            self.bgWorldManager.unstash()
        return

    def deactivate(self, avatar):
        if avatar:
            self.deactivateLights(avatar)
        if self.bgCamera:
            self.bgCamera.deactivate()
        if self.bgWorldManager:
            self.bgWorldManager.stash()
        if self.bgScene:
            self.bgScene.hide()
            base.win.setClearColorActive(True)
        return

    def activate(self, avatar):
        if self.bgCamera:
            self.bgCamera.activate()
        if self.bgWorldManager:
            for entity in self.bgWorldManager.getAllEntities():
                if isinstance(entity, LightSet) and entity.getName() == 'CHARACTERS_LIGHTSET':
                    self.bgLightSet = entity

            self.bgWorldManager.unstash()
        if self.bgScene:
            self.bgScene.show()
            base.win.setClearColorActive(False)
        if avatar:
            self.activateLights(avatar)
        return

    def switchScene(self, sceneName, avatar=None):
        self.deactivate(avatar)
        self.bgCamera = self.bgCameras.get(sceneName, None)
        self.bgWorldManager = self.bgWorldManagers.get(sceneName, None)
        self.activate(avatar)
        return

    def activateLights(self, avatar):
        if self.bgLightSet:
            self.bgLightSet.activate(avatar)
        return

    def deactivateLights(self, avatar):
        if self.bgLightSet:
            self.bgLightSet.deactivate(avatar)
        return

    def setBgScene(self, levelPath):
        levelPath = getCorrectedPath(self, levelPath)
        if self.bgWorldManager:
            self.bgWorldManager.clear()
        self.bgWorldManager = WorldManager()
        optPath = fixedJoin(levelPath, '__optimized__')
        if pathExists(optPath):
            levelPath = optPath
            logging.info('BgViewerScreen.setBgScene: loading optimized world')
        self.bgWorldManager.load(levelPath)
        for entity in self.bgWorldManager.getAllEntities():
            manipulators.updateBuilding(entity)
            manipulators.animateEntity(entity)
            if isinstance(entity, LightSet):
                if entity.getName() == 'CHARACTERS_LIGHTSET':
                    self.bgLightSet = self.bgLightSet or entity
                else:
                    logging.warning('BgViewerScreen.setBgScene: second characters light set found?!')

        return

    def setBgCamera(self, configPath):
        levelPath = getCorrectedPath(self, configPath)
        if self.bgCamera is not None:
            self.bgCamera.destroy()
        self.bgCamera = FixedCamera(configPath, Vec3(0, 0, 0))
        activated = self.bgCamera.activate()
        if not activated:
            logging.warning('could not activate camera')
        return

    def setScene(self, data):
        self.bgScene = Scene(data)
        self.bgScene.hide()
        base.win.setClearColorActive(True)
        return

    def loadBgScenesData(self, data):
        sceneNames = list(data.keys())
        for sceneName in sceneNames:
            self.setBgScene(data[sceneName])
            self.bgWorldManagers[sceneName] = self.bgWorldManager
            if self.bgWorldManager:
                self.bgWorldManager.stash()
                self.bgWorldManager = None

        return

    def loadBgCamerasData(self, data):
        cameraNames = list(data.keys())
        for cameraName in cameraNames:
            self.setBgCamera(data[cameraName])
            self.bgCameras[cameraName] = self.bgCamera
            if self.bgCamera:
                self.bgCamera.deactivate()
                self.bgCamera = None

        return


# return  # was bare module-level return

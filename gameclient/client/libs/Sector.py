# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\Sector.pyo
# Compiled at: 2009-12-01 03:22:38
import os, logging, gc
from panda3d.core import NodePath, VirtualFileSystem, Filename, Multifile
from proto.engine.Scene import Scene
from proto.engine.StreamingWorldManager import StreamingWorldManager
from proto.engine.WorldManager import WorldManager
from proto.engine.Entity import Entity
from proto.engine.LightSet import LightSet
from proto.framework.utilities import forEachCallMethodByName
from proto.framework.fileUtilities import fixedJoin, pathExists
from proto.framework.TextCatalog import TextCatalog
from proto.framework.Configurable import Configurable
from client.libs.PlayerCharacterFactory import PlayerCharacterFactory
from client.libs.gameobjects import manipulators
from client.libs.gui.gamegui.LoadingScreenLogic import LoadingScreenProgress
try:
    # expansion: client-side cosmetic ambience (traffic, fountains, neon, audio)
    from client.libs.WorldAmbience import WorldAmbience
except Exception:
    logging.exception('Sector: WorldAmbience unavailable')
    WorldAmbience = None

class Sector:

    def __init__(self, id, scenePath, levelPath):
        self.id = id
        self.scenePath = scenePath
        self.levelPath = levelPath
        self.mountedFiles = []
        self.scene = None
        self.world = None
        self.lightSet = None
        self.inInstance = False
        self.__allObjectsWithID = {}
        return

    def isInstance(self):
        return self.inInstance

    def getId(self):
        return self.id

    def getScenePath(self):
        return self.scenePath

    def getName(self, client_language=None):
        name = TextCatalog.getClienttext('default', client_language=client_language)
        if self.levelPath:
            tmpSplit = self.levelPath.split('/')
            if len(tmpSplit) > 0:
                levelName = TextCatalog.getClienttext(tmpSplit[-1], client_language=client_language)
                if levelName and len(levelName) > 0 and levelName != TextCatalog.getBackupText():
                    name = levelName
        return name

    def getLevelPath(self):
        return self.levelPath

    def getScene(self):
        return self.scene

    def getWorld(self):
        return self.world

    def hide(self):
        if self.scene:
            self.scene.hide()
        if self.world:
            self.world.stash()
        if WorldAmbience is not None:
            WorldAmbience.onSectorHide(self, True)
        return

    def show(self):
        if self.scene:
            self.scene.show()
        if self.world:
            self.world.unstash()
        if WorldAmbience is not None:
            WorldAmbience.onSectorHide(self, False)
        return

    def __createWorld(self, streaming):
        if streaming:
            self.world = StreamingWorldManager('data/config/StreamingWorldManager.ini')
        else:
            self.world = WorldManager()
        if self.world is None:
            logging.error('Sector.enter: failed to create world')
        return

    def __getCharacterNode(self):
        playerCharacterFactory = PlayerCharacterFactory.getSingleton()
        if playerCharacterFactory is not None:
            return playerCharacterFactory.getCharacterNode()
        return

    def __mountSpecificMultifile(self, multifileName):
        if os.path.exists(multifileName):
            mf = Multifile()
            if mf.openRead(multifileName):
                if VirtualFileSystem.getGlobalPtr().mount(mf, '.', VirtualFileSystem.MFReadOnly):
                    self.mountedFiles.append(mf)
                    logging.info('Mounted multifile: %s', multifileName)
                    return True
                else:
                    logging.warning("Could not mount multifile: '%s'", multifileName)
            else:
                logging.warning("Could not open multifile: '%s'", multifileName)
        return False

    def __mountMultifiles(self):
        if self.__mountSpecificMultifile(self.levelPath + '.mf'):
            neighborConfig = Configurable(self.levelPath + '/__optimized__/neighbors.ini')
            for neighbor in list(neighborConfig.configuration.keys()):
                self.__mountSpecificMultifile(fixedJoin('data/scenes', neighbor) + '.mf')

        return

    def __unmountMultifiles(self):
        for mf in self.mountedFiles:
            VirtualFileSystem.getGlobalPtr().unmount(mf)

        self.mountedFiles = []
        return

    def enter(self, mapping, inInstance, streaming=False):
        receivedTime = globalClock.getRealTime()
        if self.scene is None:
            if pathExists(self.scenePath):
                self.scene = Scene(self.scenePath)
        if self.world is None:
            self.__createWorld(streaming)
            progressCounter = LoadingScreenProgress(1)
            self.__mountMultifiles()
            levelPath = fixedJoin(self.levelPath, '__optimized__')
            if pathExists(levelPath):
                logging.info('Sector.enter: loading optimized world %s', levelPath)
                self.world.load(levelPath, progressController=progressCounter)
                collisionName = fixedJoin(levelPath, 'Collision.bam.pz')
                logging.info('Sector.enter: loading collision %s', collisionName)
                self.world.loadCollision(collisionName)
            else:
                logging.info('Sector.enter: loading unoptimized world %s', self.levelPath)
                self.world.load(self.levelPath, progressController=progressCounter)
            dictMapping = {}
            for (oldId, newId) in mapping:
                dictMapping[oldId] = newId

            if len(dictMapping) != len(mapping):
                logging.error('Sector.enter: some ids might be not unique')
            for entity in self.world.getAllEntities():
                if hasattr(entity, 'getObjectID'):
                    if entity.getObjectID() in dictMapping:
                        entity.setOriginalObjectID(entity.getObjectID())
                        entity.setObjectID(dictMapping[entity.getObjectID()])
                    manipulators.updateBuilding(entity)
                    manipulators.animateEntity(entity)
                # Py3 port: the decompiler nested this under the getObjectID
                # branch (LightSets have no object id, GameObjects are not
                # LightSets) so the character light set was never activated
                # and every GameObject logged a bogus warning.  Mirrors
                # BgViewerScreen.setBgScene.
                if isinstance(entity, LightSet) and entity.getName() == 'CHARACTERS_LIGHTSET':
                    if self.lightSet is None:
                        self.lightSet = entity
                        self.lightSet.activate(self.__getCharacterNode())
                    else:
                        logging.warning('Sector.enter: second character light set found?!')

            self.__cacheObjects()
            self.inInstance = inInstance
            messenger.send('showAlarmLevelIndicators', [self.inInstance])
            if WorldAmbience is not None:
                WorldAmbience.onSectorEnter(self)      # no-op without data/expansion/ambience/<scene>.json
        return

    def leave(self):
        self.remove()
        return

    def remove(self):
        if WorldAmbience is not None:
            WorldAmbience.onSectorLeave(self)
        self.__unmountMultifiles()
        if self.lightSet:
            self.lightSet.deactivate(self.__getCharacterNode())
        self.lightSet = None
        if self.world:
            self.world.clear()
        self.world = None
        if self.scene:
            self.scene.clear()
        self.scene = None
        self.__allObjectsWithID = {}
        gc.collect()
        return

    def __cacheObjects(self):
        self.__allObjectsWithID = {}
        if self.world:
            # Py3 port: decompiler dropped the (key, value) pairing.
            self.__allObjectsWithID = dict([(obj.getObjectID(), obj) for obj in self.world.getAllEntities()
                                            if hasattr(obj, 'getObjectID') and obj.getObjectID() is not None])
        return

    def getObject(self, objectID):
        return self.__allObjectsWithID.get(objectID)

    def getObjects(self, objectIDs):
        result = []
        for oid in objectIDs:
            if oid in self.__allObjectsWithID:
                result.append(self.__allObjectsWithID[oid])

        return result

    def getAllObjects(self, filter=None):
        if self.world:
            return self.world.getAllEntities(filter)
        return []

    def getAllObjectsOfType(self, type):
        if self.world:
            return self.world.getAllEntities((lambda entity: isinstance(entity, type)))
        return []

    def canShowPlayerForCitymap(self):
        if self.levelPath:
            if self.__contains(self.levelPath.lower(), 'pub_', 'hq_', 'target_', 'intro_'):
                return False
        return True

    def __contains(self, path, *args):
        for each in args:
            if path.find(each) != -1:
                return True

        return False


# return  # was bare module-level return

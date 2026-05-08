# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\WorldManager.pyo
# Compiled at: 2009-12-01 03:22:48
import os, glob, logging
from proto.framework.ProgressCounter import ProgressCounter
from proto.framework.fileUtilities import pathExists, getMatchingFiles
from proto.engine.World import World
from proto.engine.lighting import EntityVertexColorCache
from proto.engine.LightSet import LightSet

class WorldManager:

    @staticmethod
    def encodeWorldCoords(pos):
        try:
            max = pow(2, 15)
            x = int(pos[0])
            y = int(pos[1])
            if x > max - 1 or x < -max or y > max - 1 or y < -max:
                logging.error("WorldManager.encodeWorldCoords: world position '%s' does break world encoding!", str(pos))
                return '--------'
            return '%04x%04x' % (x + max, y + max)
        except:
            return pos

        return

    @staticmethod
    def decodeWorldCoords(code):
        try:
            max = pow(2, 15)
            x = '0x' + code[:4]
            y = '0x' + code[4:]
            return (int(x, 16) - max, int(y, 16) - max, 0)
        except:
            return code

        return

    def __init__(self):
        self.worlds = {}
        self.collision = None
        return

    def createWorld(self, idx):
        return World()

    def __getIndex(self, pos):
        if isinstance(pos, str):
            return pos
        else:
            return (
             int(pos[0]), int(pos[1]), 0)
        return

    def getWorld(self, pos):
        idx = self.__getIndex(pos)
        if idx not in self.worlds:
            world = self.createWorld(idx)
            if 'render' in __builtins__:
                world.reparentTo(render)
            self.worlds[idx] = world
        return self.worlds[idx]

    def __getitem__(self, pos):
        idx = self.__getIndex(pos)
        if idx in self.worlds:
            return self.worlds[idx]
        return

    def __len__(self):
        allEmpty = True
        for world in self.worlds:
            if len(world):
                allEmpty = False

        if allEmpty:
            return 0
        else:
            return len(self.worlds)
        return

    def __iter__(self):
        return iter(self.worlds)

    def keys(self):
        return list(self.worlds.keys())

    def values(self):
        return list(self.worlds.values())

    def items(self):
        return list(self.worlds.items())

    def getAllEntities(self, filter=None):
        entities = []
        for world in list(self.worlds.values()):
            entities += world.getAllEntities(filter)

        return entities

    def hasEntity(self, entity):
        for world in list(self.worlds.values()):
            if world.hasEntity(entity):
                return True

        return False

    def clear(self):
        for world in list(self.worlds.values()):
            world.clear()
            world.removeNode()

        if self.collision:
            self.collision.removeNode()
            self.collision = None
        self.worlds = {}
        return

    def stash(self):
        for world in list(self.worlds.values()):
            world.stash()

        return

    def unstash(self):
        for world in list(self.worlds.values()):
            world.unstash()

        return

    def _iterateWorlds(self, path, progressController, processFunc, func, *args):
        worlds = getMatchingFiles(path, '*.lvl')
        if not worlds:
            return
        progressController.start(len(worlds), 0)
        for worldName in worlds:
            processFunc(worldName, func, *args)
            progressController.increase(1)

        progressController.finish()
        return

    def _processWorld(self, worldName, func, *args):
        worldCoords = WorldManager.decodeWorldCoords(os.path.basename(worldName)[1:-4])
        world = self.getWorld(worldCoords)
        # Open binary so tell() works on Panda VFS streams (text-mode
        # _io.TextIOWrapper raises 'underlying stream is not seekable' on
        # tell()). World.query decodes the bytes lines itself.
        fh = open(worldName, 'rb')
        func(world, fh, *args)
        fh.close()
        return

    def load(self, path, processWorld=World.load, progressController=ProgressCounter()):
        self._iterateWorlds(path, progressController, self._processWorld, processWorld)
        return

    def query(self, path, forEachLayer=None, forEachEntity=None, progressController=ProgressCounter()):
        self._iterateWorlds(path, progressController, self._processWorld, World.query, forEachLayer, forEachEntity)
        return

    def save(self, path, progressController=ProgressCounter()):
        if not self:
            return
        progressController.start(len(self.worlds), 0)
        if not os.path.exists(path):
            os.mkdir(path)
        for (i, worldCoords) in enumerate(self.worlds):
            world = self.getWorld(worldCoords)
            if world.getAllEntities():
                fh = open(os.path.join(path, 'b%s.lvl' % WorldManager.encodeWorldCoords(worldCoords)), 'w')
                world.save(fh)
                fh.close()
            progressController.increase(1)

        progressController.finish()
        return

    def clearPath(self, path):
        files = glob.glob(os.path.join(path, '*.lvl'))
        for file in files:
            os.unlink(file)

        return

    def flatten(self, type='medium'):
        for world in list(self.worlds.values()):
            logging.debug('Flattening %s', world)
            if type == 'light':
                world.flattenLight()
            elif type == 'medium':
                world.flattenMedium()
            elif type == 'strong':
                world.flattenStrong()

        return

    def loadCollision(self, collisionName):
        if pathExists(collisionName):
            try:
                self.collision = loader.loadModel(collisionName)
                if self.collision:
                    self.collision.reparentTo(render)
            except IOError:
                self.collision = None

        return


# return  # was bare module-level return

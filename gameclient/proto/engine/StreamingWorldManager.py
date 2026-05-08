# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\StreamingWorldManager.pyo
# Compiled at: 2009-12-01 03:22:48
import os
from panda3d.core import Vec3
from proto.framework.Configurable import Configurable
from proto.framework.ProgressCounter import ProgressCounter
from proto.framework.utilities import snapToGrid
from proto.framework.fileUtilities import fixPath, fixedJoin, pathIsdir
from proto.framework.Configurable import Configurable
from proto.engine.StreamableWorld import StreamableWorld
from proto.engine.WorldManager import WorldManager

class StreamingWorldManager(WorldManager, Configurable):
    WORLD_SIZE = 80.0
    neighborsFileName = 'neighbors.ini'

    @staticmethod
    def getWorldCoords(pos):
        bs = StreamingWorldManager.WORLD_SIZE
        coords = Vec3(*snapToGrid(pos, (bs, bs, bs))) / bs
        coords.setZ(0.0)
        return coords

    @staticmethod
    def getWorldMid(idx):
        return Vec3((idx[0] + 0.5) * StreamingWorldManager.WORLD_SIZE, (idx[1] + 0.5) * StreamingWorldManager.WORLD_SIZE, 0)

    @staticmethod
    def getWorldMin(idx):
        return Vec3(idx[0] * StreamingWorldManager.WORLD_SIZE, idx[1] * StreamingWorldManager.WORLD_SIZE, 0)

    @staticmethod
    def getWorldMax(idx):
        return StreamingWorldManager.getWorldMin(idx) + Vec3(StreamingWorldManager.WORLD_SIZE, StreamingWorldManager.WORLD_SIZE, 0)

    def __init__(self, configPath=None):
        self.setStreamingRadius(3)
        self.__loadRequestQueue = []
        self.__loadingWorlds = []
        Configurable.__init__(self, None)
        WorldManager.__init__(self)
        if configPath:
            Configurable.load(self, configPath)
        self.initialize()
        return

    def load(self, path, processWorld=StreamableWorld.load, progressController=ProgressCounter()):
        WorldManager.load(self, path, processWorld=processWorld, progressController=progressController)
        mainWorlds = list(self.keys())
        fileName = fixedJoin(path, StreamingWorldManager.neighborsFileName)
        neighbors = Configurable(fileName)
        for neighborPath in list(neighbors.configuration.values()):
            if type(neighborPath) == tuple:
                neighborPaths = neighborPath
                neighborPath = None
                i = 0
                while i < len(neighborPaths) and neighborPath is None:
                    if pathIsdir(neighborPaths[i]):
                        neighborPath = neighborPaths[i]
                    i += 1

            if neighborPath:
                if pathIsdir(neighborPath):
                    self.loadNeighbor(mainWorlds, neighborPath, progressController=progressController)

        return

    def loadNeighbor(self, mainWorlds, path, processWorld=StreamableWorld.loadNeighbor, progressController=ProgressCounter()):
        self._iterateWorlds(path, progressController, self.__processNeighborWorld, processWorld, mainWorlds)
        return

    def __processNeighborWorld(self, worldName, func, mainWorlds, *args):
        worldCoords = WorldManager.decodeWorldCoords(os.path.basename(worldName)[1:-4])
        if type(worldCoords) == tuple:
            startX = int(worldCoords[0] - self.__streamingRadius)
            endX = int(worldCoords[0] + self.__streamingRadius + 1)
            startY = int(worldCoords[1] - self.__streamingRadius)
            endY = int(worldCoords[1] + self.__streamingRadius + 1)
            needsToLoad = False
            x = startX
            while not needsToLoad and x < endX:
                y = startY
                while not needsToLoad and y < endY:
                    worldIdx = (
                     x, y, 0)
                    if worldIdx in mainWorlds:
                        needsToLoad = True
                    else:
                        y += 1

                x += 1

            if needsToLoad:
                WorldManager._processWorld(self, fixPath(worldName), func, *args)
        return

    def getWorldIdxOfInterrest(self, pos):
        ret = []
        worldCoords = StreamingWorldManager.getWorldCoords(pos)
        startX = int(worldCoords[0] - self.__streamingRadius)
        endX = int(worldCoords[0] + self.__streamingRadius + 1)
        startY = int(worldCoords[1] - self.__streamingRadius)
        endY = int(worldCoords[1] + self.__streamingRadius + 1)
        worldIdxList = []
        for x in range(startX, endX):
            for y in range(startY, endY):
                worldIdx = (
                 x, y, 0)
                if worldIdx in list(self.worlds.keys()):
                    worldIdxList.append(worldIdx)

        for idx in worldIdxList:
            worldPos = StreamingWorldManager.getWorldMid(idx)
            diff = worldPos - pos
            squareDistance = diff[0] * diff[0] + diff[1] * diff[1]
            if squareDistance < self.__streamingRadiusSquare:
                ret.append((squareDistance, idx))

        ret.sort()
        return ret

    def createWorld(self, idx):
        world = StreamableWorld(self.__finishLoadingCB)
        world.coordinates = idx
        return world

    def preload(self, pos, progressController=None):
        requests = self.getWorldIdxOfInterrest(pos)
        requestIdxList = [idx for (squareDistance, idx) in requests]
        worldsToPreload = []
        for idx in list(self.worlds.keys()):
            if isinstance(idx, str):
                worldsToPreload.append(idx)
            elif idx not in requestIdxList:
                world = self.worlds.get(idx, None)
                if world and not world.isUnloaded:
                    world.unloadimmediate()

        if progressController is not None:
            progressController.start(len(worldsToPreload) + len(requestIdxList), 0)
        for request in worldsToPreload + requestIdxList:
            self.getWorld(request).preload()
            if progressController is not None:
                progressController.increase(1)

        if progressController is not None:
            progressController.finish()
        return

    def __finishLoadingCB(self, loadedWorld):
        # __loadRequestQueue holds (squareDistance, idx) tuples; compare on idx.
        requestIdxList = [request[1] for request in self.__loadRequestQueue]
        if loadedWorld.coordinates in requestIdxList:
            del self.__loadRequestQueue[requestIdxList.index(loadedWorld.coordinates)]
        if loadedWorld in self.__loadingWorlds:
            self.__loadingWorlds.remove(loadedWorld)
        worldToLoadIdx = None
        idx = 0
        while idx < len(self.__loadRequestQueue):
            world = self.worlds.get(self.__loadRequestQueue[idx][1], None)
            if world:
                if world.isActive():
                    self.__loadRequestQueue.pop(idx)
                    idx -= 1
                elif world.isReady():
                    world.streamIn()
                if world.isLoading():
                    if world not in self.__loadingWorlds:
                        self.__loadingWorlds.append(world)
                if not world.isLoading() and worldToLoadIdx is None:
                    worldToLoadIdx = idx
            idx += 1

        if len(self.__loadingWorlds) < 1 and worldToLoadIdx is not None:
            if worldToLoadIdx < len(self.__loadRequestQueue):
                world = self.worlds.get(self.__loadRequestQueue[worldToLoadIdx][1])
                if world is not None:
                    world.streamIn()
                    self.__loadingWorlds.append(world)
                self.__loadRequestQueue.pop(worldToLoadIdx)
        return

    def clear(self):
        self.__loadRequestQueue = []
        self.__loadingWorlds = []
        WorldManager.clear(self)
        return

    def updateStreaming(self, pos):
        newRequests = self.getWorldIdxOfInterrest(pos)
        # newRequests is a list of (squareDistance, idx) tuples — we only
        # want the idx component when checking against world.coordinates.
        requestIdxList = [idx for (_squareDistance, idx) in newRequests]
        canStreamInWorld = True
        for world in list(self.worlds.values()):
            if world.coordinates not in requestIdxList and not world.isUnloaded() and not isinstance(world.coordinates, str):
                world.streamOut()
                if world in self.__loadingWorlds:
                    self.__loadingWorlds.remove(world)
            elif world.coordinates in requestIdxList:
                if world.isReady():
                    world.streamIn()
                    if world.isLoading() and world not in self.__loadingWorlds:
                        self.__loadingWorlds.append(world)

        self.__loadRequestQueue = []
        for request in newRequests:
            world = self.worlds.get(request[1], None)
            if world and not world.isActive():
                self.__loadRequestQueue.append(request)

        if len(self.__loadingWorlds) < 1 and len(self.__loadRequestQueue) > 0:
            world = self.worlds.get(self.__loadRequestQueue[0][1], None)
            self.__loadingWorlds.append(world)
            world.streamIn()
        return

    def getStreamedInWorlds(self):
        ret = []
        for world in list(self.worlds.values()):
            if world.isActive():
                ret.append(world)

        return ret

    def setStreamingRadius(self, data):
        self.__streamingRadius = data
        self.__streamingRadiusSquare = self.__streamingRadius * self.__streamingRadius * StreamingWorldManager.WORLD_SIZE * StreamingWorldManager.WORLD_SIZE
        return


# return  # was bare module-level return

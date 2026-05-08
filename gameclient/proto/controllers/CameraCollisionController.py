# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\controllers\CameraCollisionController.pyo
# Compiled at: 2009-12-01 03:22:48
from panda3d.core import Point3, Vec3, NodePath
from panda3d.core import CollisionTraverser, CollisionNode, CollisionSegment, CollisionHandlerQueue, BitMask32
from proto.framework.controller import Controller
from proto.engine.CollisionSystem import CollisionSystem
from proto.engine.config import COLLISION_WORLD
_LAST_FRAME_OK = 0
_LAST_FRAME_COLLISION = 1
_LAST_FRAME_INTERPOLATION = 2

class CameraCollisionController(Controller):

    def __init__(self, configPath, nextController=None, section=None):
        self.target = None
        self.ray = None
        self.maxAlphaDistance = 6.5
        self.minAlphaDistance = 4.4
        self.maxAlpha = 1.0
        self.minAlpha = 0.025
        self.alphaNear = 0.15
        self.targetTransparent = False
        self.originalNear = 1.0
        self.scaleFactor = self.__calcScaleFactor()
        self.floorLevel = None
        self.lastFrameState = _LAST_FRAME_OK
        self.lastFramePosition = None
        self.currentT = None
        self.interpolationTime = 0.25
        self.lookAtOffset = Vec3(0, 2.5, 5)
        self.cameraDirectionOverridesLookAtOffset = False
        Controller.__init__(self, configPath, nextController, section or 'CameraCollision')
        self.__setupCollision()
        return

    def setTarget(self, target):
        self.target = target
        return

    def setLookAtOffset(self, lookAtOffset):
        self.lookAtOffset = lookAtOffset
        return

    def getLookAtOffset(self):
        return self.lookAtOffset

    def setFloorLevel(self, floorLevel):
        self.floorLevel = floorLevel
        return

    def getFloorLevel(self):
        return self.floorLevel

    def setInterpolationTime(self, interpolationTime):
        self.interpolationTime = interpolationTime
        return

    def getInterpolationTime(self):
        return interpolationTime

    def __calcScaleFactor(self):
        distanceRange = self.maxAlphaDistance - self.minAlphaDistance
        alphaRange = self.maxAlpha - self.minAlpha
        return alphaRange / distanceRange

    def setMaxAlphaDistance(self, maxAlphaDistance):
        self.maxAlphaDistance = maxAlphaDistance
        self.scaleFactor = self.__calcScaleFactor()
        return

    def getMaxAlphaDistance(self):
        return self.maxAlphaDistance

    def setMinAlphaDistance(self, minAlphaDistance):
        self.minAlphaDistance = minAlphaDistance
        self.scaleFactor = self.__calcScaleFactor()
        return

    def getMinAlphaDistance(self):
        return self.minAlphaDistance

    def setMaxAlpha(self, maxAlpha):
        self.maxAlpha = maxAlpha
        self.scaleFactor = self.__calcScaleFactor()
        return

    def getMaxAlpha(self):
        return self.maxAlpha

    def setMinAlpha(self, minAlpha):
        self.minAlpha = minAlpha
        self.scaleFactor = self.__calcScaleFactor()
        return

    def getMinAlpha(self):
        return self.minAlpha

    def setAlphaNear(self, alphaNear):
        self.alphaNear = alphaNear
        return

    def getAlphaNear(self):
        return alphaNear

    def calcAlphaScale(self, distance):
        return max(self.maxAlpha - (self.maxAlphaDistance - distance) * self.scaleFactor, self.minAlpha)

    def setCameraDirectionOverridesLookAtOffset(self, cdolao):
        self.cameraDirectionOverridesLookAtOffset = cdolao
        return

    def getCameraDirectionOverridesLookAtOffset(self):
        return self.cameraDirectionOverridesLookAtOffset

    def __setupCollision(self):
        if camera:
            self.ray = CollisionSegment()
            co = CollisionSystem.getSingleton().addCollisionObject('cameraRay', camera.getParent(), self.ray)
            CollisionSystem.getSingleton().enableCollisionObject('cameraRay', 'queue')
            co.node().setFromCollideMask(BitMask32(COLLISION_WORLD))
        return

    def __resetState(self):
        self.lastFrameState = _LAST_FRAME_OK
        self.lastFramePosition = None
        self.currentT = None
        return

    def deactivate(self):
        self.__resetState()
        return

    def updateNode(self, nodePath, dt):
        if self.target:
            cameraPosition = nodePath.getPos()
            if not self.cameraDirectionOverridesLookAtOffset:
                targetPosition = self.target.getPos() + self.lookAtOffset
                direction = cameraPosition - targetPosition
                direction.normalize()
            else:
                cameraOrientation = nodePath.getQuat()
                direction = Vec3(cameraOrientation.xform(Vec3(0, -1, 0)))
                distance = cameraPosition - self.target.getPos()
                t = 1.0
                if abs(distance[0]) > abs(distance[1]):
                    if direction[0] != 0:
                        t = distance[0] / direction[0]
                elif direction[1] != 0:
                    t = distance[1] / direction[1]
                targetPosition = cameraPosition - direction * t
            if self.ray:
                self.ray.setPointA(cameraPosition)
                b = Point3(targetPosition + direction * 0.5)
                self.ray.setPointB(b)
            collisionHandler = CollisionSystem.getSingleton().getHandler('queue')
            collisionHandler.sortEntries()
            entries = collisionHandler.getNumEntries()
            if entries > 0:
                entry = collisionHandler.getEntry(entries - 1)
                pt = entry.getSurfacePoint(nodePath.getParent())
                nodePath.setPos(pt)
                nodePath.lookAt(targetPosition, Vec3(0, 0, 1))
                self.lastFrameState = _LAST_FRAME_COLLISION
                self.lastFramePosition = pt
            elif self.lastFrameState > _LAST_FRAME_OK and self.interpolationTime:
                direction = Vec3(cameraPosition - self.lastFramePosition)
                if self.currentT is None:
                    self.currentT = 0.0
                self.currentT = min(1.0, self.currentT + dt / self.interpolationTime)
                nodePath.setPos(self.lastFramePosition + direction * self.currentT)
                nodePath.lookAt(targetPosition, Vec3(0, 0, 1))
                if self.currentT >= 1.0:
                    self.__resetState()
            if self.floorLevel is not None:
                if nodePath.getZ() < self.floorLevel:
                    nodePath.setZ(self.floorLevel)
            self.__setTargetTransparency(nodePath, self.target)
        return nodePath

    def __setTargetTransparency(self, camera, target):
        direction = camera.getPos() - target.getPos()
        distance = direction.length()
        if distance < self.maxAlphaDistance:
            alpha = self.calcAlphaScale(distance)
        else:
            alpha = 1.0
        if hasattr(target, 'setCameraTransparency'):
            if alpha < 1.0 and self.targetTransparent == False:
                self.targetTransparent = True
                self.originalNear = base.camLens.getNear()
                base.camLens.setNear(self.alphaNear)
            elif alpha >= 1.0 and self.targetTransparent == True:
                self.targetTransparent = False
                base.camLens.setNear(self.originalNear)
            target.setCameraTransparency(alpha)
        return


# return  # was bare module-level return

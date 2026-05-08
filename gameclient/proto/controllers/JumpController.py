# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\controllers\JumpController.pyo
# Compiled at: 2009-12-01 03:22:48
from panda3d.core import CollisionTraverser, CollisionNode, CollisionRay, CollisionHandlerQueue, BitMask32
from proto.engine.config import COLLISION_GROUND
from proto.framework.controller import Controller
from proto.framework.Service import Service, State

class JumpController(Controller, Service):

    def __init__(self, configPath, nextController=None, section=None):
        self.jumping = False
        self.velocity = 0.0
        self.jumpVelocity = 7.5
        self.jumpMinVelocity = -100.0
        self.gravity = 9.8
        self.collisionTraverser = None
        Service.__init__(self)
        Controller.__init__(self, configPath, nextController, section or 'Jump')
        self.addCommand(State('jump', False))
        return

    def setVelocity(self, velocity):
        self.velocity = velocity
        return

    def getVelocity(self, velocity):
        return self.velocity

    def setJumpVelocity(self, jumpVelocity):
        self.jumpVelocity = jumpVelocity
        return

    def getJumpVelocity(self, jumpVelocity):
        return self.jumpVelocity

    def setJumpMinVelocity(self, jumpMinVelocity):
        self.jumpMinVelocity = jumpMinVelocity
        return

    def getJumpMinVelocity(self, jumpMinVelocity):
        return self.jumpMinVelocity

    def setGravity(self, gravity):
        self.gravity = gravity
        return

    def getGravity(self, gravity):
        return self.gravity

    def setupGroundCollision(self, target):
        return
        self.collisionTraverser = CollisionTraverser()
        groundRay = CollisionRay()
        groundRay.setOrigin(0, 0, 1000)
        groundRay.setDirection(0, 0, -1)
        groundCol = CollisionNode('JumController.groundRay')
        groundCol.addSolid(groundRay)
        groundCol.setFromCollideMask(BitMask32.bit(COLLISION_GROUND))
        groundCol.setIntoCollideMask(BitMask32.allOff())
        self.groundColNp = target.attachNewNode(groundCol)
        self.groundHandler = CollisionHandlerQueue()
        self.collisionTraverser.addCollider(self.groundColNp, self.groundHandler)

    def toggleCollision(self, show):
        if show:
            self.groundColNp.show()
            self.collisionTraverser.showCollisions(render)
        else:
            self.groundColNp.hide()
            self.collisionTraverser.hideCollisions()
        return

    def deactivate(self):
        self['jump'] = False
        Service.deactivate(self)
        return

    def updateNode(self, nodePath, dt):
        if self.collisionTraverser:
            position = nodePath.getPos()
            lastPosition = position
            if self['jump']:
                if not self.jumping:
                    self.velocity = self.jumpVelocity
                    self.jumping = True
            if self.jumping:
                if self.velocity > self.jumpMinVelocity:
                    self.velocity = self.velocity - self.gravity * dt
                position.setZ(position.getZ() + self.velocity * dt - self.gravity / 2 * dt * dt)
            self.collisionTraverser.traverse(render)
            entries = []
            for i in range(self.groundHandler.getNumEntries()):
                entry = self.groundHandler.getEntry(i)
                entries.append(entry)

            entries.sort(key=lambda e: -e.getSurfacePoint(render).getZ())
            if len(entries) > 0:
                z = entries[0].getSurfacePoint(render).getZ()
                if not self.jumping or position.getZ() < z:
                    position.setZ(z)
                    self.velocity = 0.0
                    self.jumping = False
            else:
                position = lastPosition
            nodePath.setPos(position)
        else:
            position = nodePath.getPos()
            if self['jump']:
                if not self.jumping:
                    self.velocity = self.jumpVelocity
                    self.jumping = True
            if self.jumping:
                if self.velocity > self.jumpMinVelocity:
                    self.velocity = self.velocity - self.gravity * dt
                position.setZ(position.getZ() + self.velocity * dt - self.gravity / 2 * dt * dt)
                if not self.jumping or position.getZ() < 0:
                    position.setZ(0)
                    self.velocity = 0.0
                    self.jumping = False
            nodePath.setPos(position)
        return nodePath


# return  # was bare module-level return

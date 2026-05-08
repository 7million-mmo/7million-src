# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\PlayerCollision.pyo
# Compiled at: 2009-12-01 03:22:38
import logging, math
from panda3d.core import CollisionSphere, BitMask32, CollisionHandlerEvent, CollisionTube, CollisionNode
from direct.showbase.DirectObject import DirectObject
from proto.engine.config import COLLISION_WORLD
from proto.engine.CollisionSystem import CollisionSystem
from client.libs.network.Protocol import updatePlayerMovementMsg
from client.libs.network.Message import MessageOutUsingConnection
from client.libs.network.NetworkConnection import NC_GAMESERVER_VISIONRANGE
from client.libs.network.ProtocolDatatypes import getXYFromNodepath, getHeadingFromNodepath, Float, Heading
import client.libs.globalObjects as globalObjects

class PlayerCollisionNull:

    def __init__(self):
        self.collisionName = None
        return

    def remove(self):
        return


class PlayerCollision:
    COLLISION_NAME = 'AvatarSpheres'
    COLLISION_HANDLER = 'pusher'
    COLLISION_PICKER = 'PickerSphere'

    def __init__(self, character, collName=COLLISION_NAME, pickable=False):
        self.collisionName = collName
        collisionSystem = CollisionSystem.getSingleton()
        radius = 1.8
        pickerSphere = CollisionSphere(0, 0, radius, radius)
        co = collisionSystem.addCollisionObject(collName, character, [pickerSphere])
        co.setScale(0.45, 0.45, 1)
        self.co = co
        self.initialize(character, pickable)
        return

    def initialize(self, character, pickable):
        self.enable()
        globalObjects.getPicker().setPickable(character, pickable)
        return

    def destroy(self):
        self.remove()
        return

    def remove(self):
        CollisionSystem.getSingleton().removeCollisionObject(self.collisionName, PlayerCollision.COLLISION_HANDLER)
        return

    def enable(self):
        self.co.node().setFromCollideMask(BitMask32(COLLISION_WORLD))
        return

    def disable(self):
        self.co.node().setFromCollideMask(BitMask32(0))
        return


class OwnPlayerCollision(PlayerCollision, DirectObject):
    COLLISION_PATTERN_IN = 'OwnPlayer-Collides-With-World-From'
    COLLISION_PATTERN_OUT = 'OwnPlayer-No-Longer-Collides-With-World-From'
    COLLISION_PATTERN_AGAIN = 'OwnPlayer-Collides-With-World-Again-From'

    def __init__(self, character):
        PlayerCollision.__init__(self, character, PlayerCollision.COLLISION_PICKER)
        self.character = character
        handler = CollisionSystem.getSingleton().getHandler(PlayerCollision.COLLISION_HANDLER)
        handler.addInPattern(OwnPlayerCollision.COLLISION_PATTERN_IN + '-%fn')
        handler.addOutPattern(OwnPlayerCollision.COLLISION_PATTERN_OUT + '-%fn')
        handler.addAgainPattern(OwnPlayerCollision.COLLISION_PATTERN_AGAIN + '-%fn')
        self.accept('%s-%s' % (OwnPlayerCollision.COLLISION_PATTERN_IN, self.collisionName), self.handlePlayerCollision)
        self.accept('%s-%s' % (OwnPlayerCollision.COLLISION_PATTERN_OUT, self.collisionName), self.handlePlayerCollisionEnds)
        self.accept('%s-%s' % (OwnPlayerCollision.COLLISION_PATTERN_AGAIN, self.collisionName), self.handlePlayerCollisionAgain)
        return

    def initialize(self, character, pickable):
        collisionSystem = CollisionSystem.getSingleton()
        self.collisionName = PlayerCollision.COLLISION_NAME
        radius = 0.63
        offset = 0.3
        collisionSphere = CollisionSphere(0, 0, radius + offset, radius)
        co = collisionSystem.addCollisionObject(self.collisionName, character, [collisionSphere])
        self.co = co
        collisionSystem.enableCollisionObject(self.collisionName, PlayerCollision.COLLISION_HANDLER)
        PlayerCollision.initialize(self, character, pickable)
        return

    def destroy(self):
        PlayerCollision.destroy(self)
        self.ignoreAll()
        return

    def handlePlayerCollision(self, collisionEntry):
        self.slidePos = self.character.getPos()
        return

    def handlePlayerCollisionEnds(self, collisionEntry):
        avatar = self.character.getAvatar()
        if avatar:
            controller = avatar.getController()
            if controller:
                controller.sendUpdatePlayerMovementMsg(self.character)
        return

    def handlePlayerCollisionAgain(self, collisionEntry):
        newPos = self.character.getPos()
        delta = newPos - self.slidePos
        defaultHeading = getHeadingFromNodepath(self.character)
        heading = self.__computeHeading(self.slidePos, newPos, defaultHeading)
        self.__sendSpeedUpdateToServer(delta, heading)
        self.slidePos = newPos
        return

    def __computeHeading(self, start, end, defaultHeading):
        dx = end.getX() - start.getX()
        dy = end.getY() - start.getY()
        radius = math.hypot(dx, dy)
        if 0.0 != radius:
            cosHeading = max(-1.0, min(1.0, -dy / radius))
            heading = math.degrees(math.acos(cosHeading))
            if dx < 0:
                heading = -heading
            return heading
        else:
            return defaultHeading
        return

    def __sendSpeedUpdateToServer(self, delta, heading):
        if self.character.getAvatar().isActivated():
            dt = taskMgr.globalClock.getDt()
            sgn = self.__getWalkDirectionAsSign()
            speed = Float(delta.length() * dt * sgn)
            if speed != Float(0.0):
                (x, y) = getXYFromNodepath(self.character)
                MessageOutUsingConnection(NC_GAMESERVER_VISIONRANGE, updatePlayerMovementMsg, speed, Float(0), x, y, Heading(heading + (sgn - 1) * 90))
        return

    def __getWalkDirectionAsSign(self):
        if self.character.getAvatar().getState('walk forward'):
            return 1
        if self.character.getAvatar().getState('walk backward'):
            return -1
        return 0


# return  # was bare module-level return

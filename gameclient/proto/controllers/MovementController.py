# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\controllers\MovementController.pyo
# Compiled at: 2009-12-01 03:22:48
import math
from panda3d.core import Vec3
from proto.framework.controller import Controller
from proto.framework.Service import Service, Command, State

class MovementController(Controller, Service):
    MOVE_TYPE_STRAFE = 0
    MOVE_TYPE_FORWARD = 1

    def __init__(self, configPath, nextController=None, section=None):
        self.runForwardSpeed = 10.0
        self.runBackwardSpeed = 6.5
        self.walkForwardSpeed = 5.0
        self.walkBackwardSpeed = 5.0
        self._turnDistanceLeftSpeed = 100.0
        self._turnDistanceRightSpeed = 100.0
        self.strafeLeftSpeed = 7.5
        self.strafeRightSpeed = 7.5
        self.speedFactor = 1.0
        self.running = False
        self.invertWalk = 1
        self.invertTurn = 1
        self.invertStrafe = 1
        Service.__init__(self, initializeHandleAttributesAsCommands=False)
        Controller.__init__(self, configPath, nextController, section or 'Movement')
        self.addCommand(State('run forward', False))
        self.addCommand(State('run backward', False))
        self.addCommand(State('walk forward', False))
        self.addCommand(State('walk backward', False))
        self.addCommand(State('turn right', False))
        self.addCommand(State('turn left', False))
        self.addCommand(State('strafe right', False))
        self.addCommand(State('strafe left', False))
        self.addCommand(Command('toggle running', self.toggleRunning))
        self.setCommandsBeingCalled()
        self._turnDistance = 0
        self._moveDistance = 0
        self._moveType = MovementController.MOVE_TYPE_FORWARD
        return

    def destroy(self):
        self.deactivate()
        Controller.destroy(self)
        Service.destroy(self)
        return

    def setInvertWalk(self, invert):
        if invert:
            self.invertWalk = -1
        else:
            self.invertWalk = 1
        return

    def getInvertWalk(self):
        return self.invertWalk == -1

    def setInvertTurn(self, invert):
        if invert:
            self.invertTurn = -1
        else:
            self.invertTurn = 1
        return

    def getInvertTurn(self):
        return self.invertTurn == -1

    def setInvertStrafe(self, invert):
        if invert:
            self.invertStrafe = -1
        else:
            self.invertStrafe = 1
        return

    def getInvertStrafe(self):
        return self.invertStrafe == -1

    def setRunForwardSpeed(self, speed):
        self.runForwardSpeed = speed
        return

    def getRunForwardSpeed(self):
        return self.runForwardSpeed

    def setRunBackwardSpeed(self, speed):
        self.runBackwardSpeed = speed
        return

    def getRunBackwardSpeed(self):
        return self.runBackwardSpeed

    def setWalkForwardSpeed(self, speed):
        self.walkForwardSpeed = speed
        return

    def getWalkForwardSpeed(self):
        return self.walkForwardSpeed

    def setWalkBackwardSpeed(self, speed):
        self.walkBackwardSpeed = speed
        return

    def getWalkBackwardSpeed(self):
        return self.walkBackwardSpeed

    def setTurnLeftSpeed(self, speed):
        self._turnDistanceLeftSpeed = speed
        return

    def getTurnLeftSpeed(self):
        return self._turnDistanceLeftSpeed

    def setTurnRightSpeed(self, speed):
        self._turnDistanceRightSpeed = speed
        return

    def getTurnRightSpeed(self):
        return self._turnDistanceRightSpeed

    def setStrafeLeftSpeed(self, speed):
        self.strafeLeftSpeed = speed
        return

    def getStrafeLeftSpeed(self, speed):
        return self.strafeLeftSpeed

    def setStrafeRightSpeed(self, speed):
        self.strafeRightSpeed = speed
        return

    def getStrafeRightSpeed(self, speed):
        return self.strafeRightSpeed

    def setSpeedFactor(self, speedFactor):
        self.speedFactor = speedFactor
        return

    def getSpeedFactor(self):
        return self.speedFactor

    def toggleRunning(self):
        self.running = not self.running
        return

    def setRunning(self, running):
        self.running = running
        return

    def getRunning(self):
        return self.running

    def deactivate(self):
        if self.isActivated():
            self.setState('turn left', False)
            self.setState('turn right', False)
            self.setState('run forward', False)
            self.setState('run backward', False)
            self.setState('walk forward', False)
            self.setState('walk backward', False)
            self.setState('strafe left', False)
            self.setState('strafe right', False)
            self._moveDistance = 0
            self._turnDistance = 0
            Service.deactivate(self)
        return

    def changeMovement(self, startPos, moveSpeed, moveType, turnSpeed):
        self._moveDistance = moveSpeed
        self._moveType = moveType
        self._turnDistance = turnSpeed
        return

    def doMovementLogic(self, nodePath, runForward, runBackward, strafeLeft, strafeRight, turnLeft, turnRight, running):
        if turnLeft and not turnRight:
            turnSpeed = self.invertTurn * self._turnDistanceLeftSpeed
        elif turnRight and not turnLeft:
            turnSpeed = -self.invertTurn * self._turnDistanceRightSpeed
        else:
            turnSpeed = 0
        if runForward and not runBackward:
            if running:
                moveSpeed = -self.invertWalk * self.runForwardSpeed * self.speedFactor
            else:
                moveSpeed = -self.invertWalk * self.walkForwardSpeed * self.speedFactor
            moveType = MovementController.MOVE_TYPE_FORWARD
        elif runBackward and not runForward:
            if running:
                moveSpeed = self.invertWalk * self.runBackwardSpeed * self.speedFactor
            else:
                moveSpeed = self.invertWalk * self.walkBackwardSpeed * self.speedFactor
            moveType = MovementController.MOVE_TYPE_FORWARD
        elif strafeLeft and not strafeRight:
            moveSpeed = self.invertStrafe * self.strafeLeftSpeed * self.speedFactor
            moveType = MovementController.MOVE_TYPE_STRAFE
        elif strafeRight and not strafeLeft:
            moveSpeed = -self.invertStrafe * self.strafeRightSpeed * self.speedFactor
            moveType = MovementController.MOVE_TYPE_STRAFE
        else:
            moveSpeed = 0
            moveType = MovementController.MOVE_TYPE_FORWARD
        self.changeMovement(nodePath.getPos(), moveSpeed, moveType, turnSpeed)
        return

    def positionX(self, x, radius, radians):
        normalX = math.cos(radians)
        posX = x + radius * normalX
        return posX

    def positionY(self, y, radius, radians):
        normalY = math.sin(radians)
        posY = y + radius * normalY
        return posY

    def updateMove(self, nodePath, dt):
        if self._turnDistance != 0 and self._moveDistance == 0:
            hpr = nodePath.getHpr()
            hpr.setX(hpr.getX() + self._turnDistance * dt)
            nodePath.setHpr(hpr)
        elif self._moveDistance != 0 and self._turnDistance == 0:
            v = nodePath.getNetTransform().getMat().getRow3(self._moveType)
            v.normalize()
            newPos = nodePath.getPos() + v * self._moveDistance * dt
            nodePath.setFluidPos(newPos)
        elif self._moveDistance != 0 and self._turnDistance != 0:
            hpr = nodePath.getHpr()
            heading = hpr.getX()
            newHeading = heading + self._turnDistance * dt
            hpr.setX(newHeading)
            nodePath.setHpr(hpr)
            radians = math.radians(heading)
            radiansNew = math.radians(newHeading)
            rotationSpeed = math.radians(self._turnDistance)
            oldpos = nodePath.getPos()
            radius = self._moveDistance / rotationSpeed
            centerX = self.positionX(oldpos[0], -radius, radians)
            centerY = self.positionY(oldpos[1], -radius, radians)
            newPosX = self.positionX(centerX, radius, radiansNew)
            newPosY = self.positionY(centerY, radius, radiansNew)
            nodePath.setFluidPos(Vec3(newPosX, newPosY, oldpos[2]))
        return

    def updateNode(self, nodePath, dt):
        if self.isActivated():
            if self.getCommandsBeingCalled():
                runForward = self.getState('run forward')
                runBackward = self.getState('run backward')
                walkForward = self.getState('walk forward')
                walkBackward = self.getState('walk backward')
                strafeLeft = self.getState('strafe left')
                strafeRight = self.getState('strafe right')
                turnLeft = self.getState('turn left')
                turnRight = self.getState('turn right')
                self.doMovementLogic(nodePath, runForward, runBackward, strafeLeft, strafeRight, turnLeft, turnRight, self.running)
                self.resetCommandsBeingCalled()
            self.updateMove(nodePath, dt)
        return nodePath


# return  # was bare module-level return

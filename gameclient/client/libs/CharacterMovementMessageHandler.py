# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\CharacterMovementMessageHandler.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from client.libs.network.ProtocolDatatypes import *
from client.libs.utilities import assertID
from functools import reduce

class CharacterMovementMessageHandler:

    def __init__(self):
        self.__controller = None
        self.__baseRunForwardSpeed = 0.0
        self.__baseRunBackwardSpeed = 0.0
        self.__baseWalkForwardSpeed = 0.0
        self.__baseWalkBackwardSpeed = 0.0
        self.__baseForwardThreshold = 0.0
        self.__baseBackwardThreshold = 0.0
        return

    def getMovementController(self):
        return self.__controller

    def setMovementController(self, chain):
        self.__controller = chain
        self.__baseRunForwardSpeed = self.callControllerMethod('getRunForwardSpeed')
        self.__baseRunBackwardSpeed = self.callControllerMethod('getRunBackwardSpeed')
        self.__baseWalkForwardSpeed = self.callControllerMethod('getWalkForwardSpeed')
        self.__baseWalkBackwardSpeed = self.callControllerMethod('getWalkBackwardSpeed')
        self.__baseForwardThreshold = (self.__baseRunForwardSpeed - self.__baseWalkForwardSpeed) / 2.0
        self.__baseBackwardThreshold = (self.__baseRunBackwardSpeed - self.__baseWalkBackwardSpeed) / 2.0
        self.__controller.setCommandsBeingCalled()
        return

    def callControllerMethod(self, *args):
        if self.__controller:
            result = self.__controller.foreachCall(*args)
            if len(result):
                return result[0]
        return

    def updateMovement(self, objectID, movementspeed, rotationspeed, positionX, positionY, heading):
        if assertID(self.getObjectID(), objectID):
            oldPos = self.getPos()
            self.setPos(Vec3(positionX, positionY, oldPos[2]))
            self.setH(heading)
            if movementspeed > 0:
                if movementspeed >= self.__baseRunForwardSpeed - self.__baseForwardThreshold:
                    self.callControllerMethod('setRunning', True)
                    self.callControllerMethod('setRunForwardSpeed', movementspeed)
                else:
                    self.callControllerMethod('setRunning', False)
                    self.callControllerMethod('setWalkForwardSpeed', movementspeed)
                self.callControllerMethod('setState', 'run forward', True)
                self.callControllerMethod('setState', 'run backward', False)
                self.callControllerMethod('setState', 'walk forward', True)
                self.callControllerMethod('setState', 'walk backward', False)
            elif movementspeed < 0:
                if -movementspeed >= self.__baseRunBackwardSpeed - self.__baseBackwardThreshold:
                    self.callControllerMethod('setRunning', True)
                    self.callControllerMethod('setRunBackwardSpeed', -movementspeed)
                else:
                    self.callControllerMethod('setRunning', False)
                    self.callControllerMethod('setWalkBackwardSpeed', -movementspeed)
                self.callControllerMethod('setState', 'run forward', False)
                self.callControllerMethod('setState', 'run backward', True)
                self.callControllerMethod('setState', 'walk forward', False)
                self.callControllerMethod('setState', 'walk backward', True)
            else:
                self.callControllerMethod('setState', 'run forward', False)
                self.callControllerMethod('setState', 'run backward', False)
                self.callControllerMethod('setState', 'walk forward', False)
                self.callControllerMethod('setState', 'walk backward', False)
            if rotationspeed < 0:
                self.callControllerMethod('setTurnRightSpeed', -rotationspeed)
                self.callControllerMethod('setState', 'turn right', True)
                self.callControllerMethod('setState', 'turn left', False)
            elif rotationspeed > 0:
                self.callControllerMethod('setTurnLeftSpeed', rotationspeed)
                self.callControllerMethod('setState', 'turn right', False)
                self.callControllerMethod('setState', 'turn left', True)
            else:
                self.callControllerMethod('setState', 'turn right', False)
                self.callControllerMethod('setState', 'turn left', False)
            if self.__controller:
                self.__controller.setCommandsBeingCalled()
        return

    def isMoving(self):
        return reduce(bool.__or__, self.getMovementControllerState())

    def getMovementControllerState(self):
        rf = self.callControllerMethod('getState', 'run forward')
        rb = self.callControllerMethod('getState', 'run backward')
        wf = self.callControllerMethod('getState', 'walk forward')
        wb = self.callControllerMethod('getState', 'walk backward')
        tr = self.callControllerMethod('getState', 'turn right')
        tl = self.callControllerMethod('getState', 'turn left')
        return (rf, rb, wf, wb, tr, tl)

    def setMovementControllerState(self, state):
        (rf, rb, wf, wb, tr, tl) = state
        self.callControllerMethod('setState', 'run forward', rf)
        self.callControllerMethod('setState', 'run backward', rb)
        self.callControllerMethod('setState', 'walk forward', wf)
        self.callControllerMethod('setState', 'walk backward', wb)
        self.callControllerMethod('setState', 'turn right', tr)
        self.callControllerMethod('setState', 'turn left', tl)
        return


# return  # was bare module-level return

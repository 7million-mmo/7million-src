# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\NetworkedAvatarController.pyo
# Compiled at: 2009-12-01 03:22:38
from proto.controllers.AvatarController import AvatarController
from client.libs.network.ProtocolDatatypes import Float, Position, Heading, getXYHeadingFromNodepath
from client.libs.network.Protocol import updatePlayerMovementMsg
from client.libs.network.Message import MessageOutUsingConnection
from client.libs.network.NetworkConnection import NC_GAMESERVER_VISIONRANGE

class NetworkedAvatarController(AvatarController):

    def __init__(self, configPath, nextController=None, section=None):
        AvatarController.__init__(self, configPath, nextController, section)
        return

    def doMovementLogic(self, nodePath, runForward, runBackward, strafeLeft, strafeRight, turnLeft, turnRight, running):
        oldTurn = self._turnDistance
        oldMove = self._moveDistance
        AvatarController.doMovementLogic(self, nodePath, runForward, runBackward, strafeLeft, strafeRight, turnLeft, turnRight, running)
        if oldMove != self._moveDistance or oldTurn != self._turnDistance:
            self.sendUpdatePlayerMovementMsg(nodePath)
        return

    def getMovementState(self, nodePath):
        (x, y, heading) = getXYHeadingFromNodepath(nodePath)
        return (Float(-self._moveDistance), Float(self._turnDistance), x, y, heading)

    def sendUpdatePlayerMovementMsg(self, nodePath):
        if self.isActivated():
            MessageOutUsingConnection(NC_GAMESERVER_VISIONRANGE, updatePlayerMovementMsg, *self.getMovementState(nodePath))
        return


# return  # was bare module-level return

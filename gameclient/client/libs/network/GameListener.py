# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\network\GameListener.pyo
# Compiled at: 2009-12-01 03:22:32
import logging
from proto.libs.activator.ActivatorMmo import ByteBufferWriter, ByteBufferReader
from proto.libs.activator.ActivatorMmo import IActivatorGameListener
from client.libs.network.Message import MessageOutToPlayer
from client.libs.network.ListenerBase import ListenerBase
from client.libs.network.Protocol import _createIncomingPacket, destroyDynamicObjectMsg, updatePlayerMovementMsg, updateMovementMsg, clientToServer
from client.libs.network.Packet import parsePacket
from client.libs.PlayerCharacterRegistry import getOwnPlayer
from client.libs.network.ProtocolDatatypes import ObjectID, Boolean

class GameListener(IActivatorGameListener, ListenerBase):

    def __init__(self):
        IActivatorGameListener.__init__(self)
        logging.debug('GameListener __init__')
        ListenerBase.__init__(self)
        return

    def onChangeInstance(self, instanceId, byteBufferReader):
        logging.debug('ChangeInstance')
        return

    def onActorEnterVision(self, actorId, byteBufferReader, isPlayer):
        logging.debug('onActorEnterVision')
        self._onReceive(byteBufferReader)
        player = getOwnPlayer()
        if player and player.getAvatar():
            logging.debug('ready to send to other..')
            controller = player.getAvatar().getController()
            MessageOutToPlayer(actorId, updatePlayerMovementMsg, *controller.getMovementState(player))
        return

    def onActorLeaveVision(self, actorId, leftGame):
        logging.debug('onActorLeaveVision')
        byteBufferWriter = ByteBufferWriter()
        _createIncomingPacket(destroyDynamicObjectMsg, byteBufferWriter, ObjectID(actorId), Boolean(leftGame))
        self._onReceive(ByteBufferReader(byteBufferWriter))
        return

    def onClientReceive(self, actorId, byteBufferReader):
        logging.debug('onClientReceive (%s)', actorId)
        (msgID, serial, data) = parsePacket(byteBufferReader, clientToServer)
        if msgID == updatePlayerMovementMsg:
            byteBufferWriter = ByteBufferWriter()
            _createIncomingPacket(updateMovementMsg, byteBufferWriter, ObjectID(actorId), *data)
            self._onReceive(ByteBufferReader(byteBufferWriter))
        else:
            logging.error('Got an unknown message in onClientReceive: %r', msgIn)
        return

    def onServerReceive(self, byteBufferReader):
        logging.debug('onServerReceive')
        self._onReceive(byteBufferReader)
        return

    def onDisconnect(self):
        logging.debug('GameListener: onDisconnect')
        messenger.send('game_connection_dropped')
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\network\GameClient.pyo
# Compiled at: 2009-12-01 03:22:32
import logging
from proto.libs.activator.ActivatorMmo import ByteBufferWriter, ActivatorGameClient
from proto.libs.activator.ActivatorMmo import GAMEEVENT_CONNECT, GAMEEVENT_DISCONNECT, GAMEEVENT_LOGINACCEPTED, GAMEEVENT_LOGINDENIED, GAMEEVENT_SERVERRECEIVE
from client.libs.network.ClientBase import ClientBase

class GameClient(ActivatorGameClient, ClientBase):

    def __init__(self, listener):
        ActivatorGameClient.__init__(self, listener, True)
        ClientBase.__init__(self, GAMEEVENT_CONNECT, GAMEEVENT_DISCONNECT, GAMEEVENT_LOGINACCEPTED, GAMEEVENT_LOGINDENIED, GAMEEVENT_SERVERRECEIVE)
        return

    def _send(self, msgID, *args):
        dg = ByteBufferWriter()
        if self._createPacket(msgID, dg, *args):
            self.sendToServer(dg)
        else:
            logging.info('creating packet failed..')
        return


# return  # was bare module-level return

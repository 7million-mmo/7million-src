# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\network\MasterClient.pyo
# Compiled at: 2009-12-01 03:22:32
import logging
from proto.libs.activator.ActivatorMmo import ActivatorBasicClient
from proto.libs.activator.ActivatorMmo import BASICEVENT_CONNECT, BASICEVENT_DISCONNECT, BASICEVENT_LOGINACCEPTED, BASICEVENT_LOGINDENIED, BASICEVENT_RECEIVE
from client.libs.network.Protocol import clientVersionMsg, loginMsg, deleteAvatarMsg
from client.libs.network.ProtocolDatatypes import Int, String, ObjectID
from client.libs.network.ClientBase import ClientBase

class MasterClient(ActivatorBasicClient, ClientBase):

    def __init__(self, listener):
        ActivatorBasicClient.__init__(self, listener, True)
        ClientBase.__init__(self, BASICEVENT_CONNECT, BASICEVENT_DISCONNECT, BASICEVENT_LOGINACCEPTED, BASICEVENT_LOGINDENIED, BASICEVENT_RECEIVE)
        return

    def versionCheck(self, ipAddress, port, major, minor, release):
        logging.info('Performing Version Check, version %d.%d.%d:', major, minor, release)
        if self._initialConnect(ipAddress, port):
            return self.synchronousSendReceive(clientVersionMsg, Int(major), Int(minor), Int(release))
        return

    def receiveAvatarsList(self, username, password):
        return self.synchronousSendReceive(loginMsg, String(username), String(password))

    def sendDeleteAvatar(self, objectID):
        return self.synchronousSendReceive(deleteAvatarMsg, ObjectID(objectID))

    def login(self, msg, *args):
        return self._login(msg, *args)


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\network\BasicClient.pyo
# Compiled at: 2009-12-01 03:22:32
from proto.libs.activator.ActivatorMmo import ActivatorBasicClient
from proto.libs.activator.ActivatorMmo import BASICEVENT_CONNECT, BASICEVENT_DISCONNECT, BASICEVENT_LOGINACCEPTED, BASICEVENT_LOGINDENIED, BASICEVENT_RECEIVE
from client.libs.network.ClientBase import ClientBase

class BasicClient(ActivatorBasicClient, ClientBase):

    def __init__(self, listener):
        ActivatorBasicClient.__init__(self, listener, True)
        ClientBase.__init__(self, BASICEVENT_CONNECT, BASICEVENT_DISCONNECT, BASICEVENT_LOGINACCEPTED, BASICEVENT_LOGINDENIED, BASICEVENT_RECEIVE)
        return


# return  # was bare module-level return

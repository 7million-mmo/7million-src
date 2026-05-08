# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\network\ListenerBase.pyo
# Compiled at: 2009-12-01 03:22:32
import logging
from client.libs.network.Message import MessageIn

class ListenerBase:

    def __init__(self):
        self.messageDispatcher = None
        return

    def setMessageDispatcher(self, messageDispatcher):
        self.messageDispatcher = messageDispatcher
        return

    def _onReceive(self, byteBufferReader):
        if self.messageDispatcher:
            self.messageDispatcher.dispatch(MessageIn(byteBufferReader))
        else:
            logging.error("can't dispatch message because the messageDispatcher wasn't set")
        return


# return  # was bare module-level return

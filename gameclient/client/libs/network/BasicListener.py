# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\network\BasicListener.pyo
# Compiled at: 2009-12-01 03:22:32
import logging
from proto.libs.activator.ActivatorMmo import IActivatorBasicListener
from client.libs.network.ListenerBase import ListenerBase

class BasicListener(IActivatorBasicListener, ListenerBase):

    def __init__(self):
        logging.debug('%s __init__', self.__class__.__name__)
        IActivatorBasicListener.__init__(self)
        ListenerBase.__init__(self)
        return

    def onReceive(self, byteBufferReader):
        logging.debug('onReceive')
        self._onReceive(byteBufferReader)
        return


# return  # was bare module-level return

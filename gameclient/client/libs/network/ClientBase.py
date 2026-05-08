# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\network\ClientBase.pyo
# Compiled at: 2009-12-01 03:22:32
import logging, time
from proto.libs.activator.ActivatorMmo import ByteBufferWriter
from proto.libs.activator.ActivatorMmo import ActivatorException
from client.libs.network.Message import MessageIn
from client.libs.network.Protocol import createPacket

class ClientBase:

    def __init__(self, eventConnect, eventDisconnect, eventLoginAccepted, eventLoginDenied, eventReceive):
        self.__eventConnect = eventConnect
        self.__eventDisconnect = eventDisconnect
        self.__eventLoginAccepted = eventLoginAccepted
        self.__eventLoginDenied = eventLoginDenied
        self.__eventReceive = eventReceive
        return

    def login(self, ipAddress, port, msg, *args):
        if self._initialConnect(ipAddress, port):
            return self._login(msg, *args)
        return

    def _initialConnect(self, ipAddress, port):
        logging.debug('performing connect: %s (type: %s), %s (type: %s)', ipAddress, type(ipAddress), port, type(port))
        try:
            self.connect(ipAddress, port)
            return self.isConnectAccepted()
        except ActivatorException as ae:
            logging.error('Connecting to server (%s, %s) failed', ipAddress, port)
            return False

        return

    def _login(self, msg, *args):
        self._send(msg, *args)
        (accepted, reason) = self.isLoginAccepted()
        if accepted:
            return self.synchronousReceive()
        elif reason is not None:
            reason = MessageIn(reason)
        return reason
        return

    def _send(self, msgID, *args):
        dg = ByteBufferWriter()
        if self._createPacket(msgID, dg, *args):
            self.send(dg)
        else:
            logging.info('creating packet failed..')
        return

    def _createPacket(self, msgID, dg, *args):
        return createPacket(msgID, dg, *args) is not None and dg.usedSize() != 0

    def __getEventSynchronous(self, timeoutSeconds=45):
        startTime = globalClock.getRealTime()
        while not self.hasEventsLeft():
            time.sleep(0.1)
            if globalClock.getRealTime() - startTime > timeoutSeconds:
                logging.warning('A timeout occured waiting for a synchronous server respond')
                return

        return self.getNextEvent()

    def isConnectAccepted(self):
        event = self.__getEventSynchronous()
        if event is not None:
            eType = event.getType()
            if eType == self.__eventConnect:
                return True
            elif eType == self.__eventDisconnect:
                logging.warning('received an initial disconect..?!')
            else:
                logging.warning('received unexpected event: %d', eType)
        return False

    def isLoginAccepted(self):
        event = self.__getEventSynchronous()
        if event is not None:
            eType = event.getType()
            if eType == self.__eventLoginAccepted:
                logging.info('%s: login accepted', self.__class__.__name__)
                return (True, None)
            elif eType == self.__eventLoginDenied:
                logging.info('%s: login denied', self.__class__.__name__)
                return (False, event.getReader())
            elif eType == self.__eventDisconnect:
                logging.info('%s: disconnect', self.__class__.__name__)
                return (False, None)
            else:
                logging.warning('%s: received unexpected event: %d', self.__class__.__name__, eType)
            return (
             False, event.getReader())
        return (False, None)

    def synchronousReceive(self):
        event = self.__getEventSynchronous()
        byteBufferReader = None
        if event is not None:
            eType = event.getType()
            if eType == self.__eventLoginAccepted:
                logging.error('%s: got a login accepted event during a synchronousReceive?!', self.__class__.__name__)
                return
            if eType == self.__eventReceive:
                logging.info('%s: receiving data', self.__class__.__name__)
                byteBufferReader = event.getReader()
            elif eType == self.__eventLoginDenied:
                logging.info('%s: login denied', self.__class__.__name__)
                byteBufferReader = event.getReader()
            elif eType == self.__eventDisconnect:
                logging.info('%s: disconnect', self.__class__.__name__)
            else:
                logging.warning('got an unexpected event during receive: %s', eType)
        if byteBufferReader is not None:
            return MessageIn(byteBufferReader)
        return

    def synchronousSendReceive(self, msgID, *args):
        logging.debug('performing synchronousSendReceive')
        self._send(msgID, *args)
        return self.synchronousReceive()


# return  # was bare module-level return

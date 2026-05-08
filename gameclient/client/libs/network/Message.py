# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\network\Message.pyo
# Compiled at: 2009-12-01 03:22:32
import logging
from proto.libs.activator.ActivatorMmo import ByteBufferReader, ByteBufferWriter, ByteBufferUnderflowException
from client.libs.network.Protocol import serverToClient, createPacket, allowedAnswersToQuestions, _createIncomingPacket
from client.libs.network.Packet import ProtocolException, hexdumpPacket, parsePacket
from client.libs.network.NetworkConnection import NC_MASTERSERVER, NC_GAMESERVER, NC_CHATSERVER

class MessageBase(object):

    def __init__(self):
        self.__serial = None
        self.__msgID = None
        self.__data = None
        return

    def getID(self):
        return self.__msgID

    def getSerial(self):
        return self.__serial

    def getData(self):
        return self.__data

    def isValid(self):
        return self.__msgID is not None and self.__serial is not None

    def isMultiMessage(self):
        return self.__msgID is not None and self.__data is not None and type(self.__data) == type([])

    def __dataAsString(self, data):
        return (', ').join([item for item in data])

    def __str__(self):
        if self.isValid:
            formattedData = ''
            if self.isMultiMessage():
                formattedData = '['
                data = self.getData()
                if data is not None:
                    for datum in self.getData():
                        if datum is not None:
                            formattedData += '[%s],' % self.__dataAsString(datum)

                formattedData += ']'
            else:
                data = self.getData()
                if data is not None:
                    formattedData = '[%s]' % self.__dataAsString(self.getData())
            return 'Header: [%r, %r], Data: %s' % (self.getID(), self.getSerial(), formattedData)
        else:
            return 'Invalid Message'
        return


class MessageIn(MessageBase):

    def __init__(self, datagram, descriptorDict=serverToClient, time=None):
        MessageBase.__init__(self)
        try:
            logging.info('Building a MessageIn.. of %d bytes', datagram.remaining())
            (msgID, serial, data) = parsePacket(datagram, descriptorDict)
            self._MessageBase__msgID = msgID
            self._MessageBase__serial = serial
            self._MessageBase__data = data
            self.__time = time
            logging.debug('Received: %s', self)
        except ByteBufferUnderflowException as d:
            logging.debug('Hexdump of bad message %s', hexdumpPacket(datagram))
        except ProtocolException as e:
            logging.error('Exception during parsePacket: %s', str(e))
            logging.debug('Hexdump of bad message %s', hexdumpPacket(datagram))

        return

    def receivedTime(self):
        return self.__time


class MessageOut(MessageBase):
    network = None
    answerProtocolHandler = None

    def __init__(self, msgID, *args):
        self._init(msgID, *args)
        self.sent = self._send(None)
        return

    def _init(self, msgID, *args):
        MessageBase.__init__(self)
        self.__dg = ByteBufferWriter()
        serial = createPacket(msgID, self.__dg, *args)
        if serial is not None and self.__dg.usedSize() != 0:
            self._MessageBase__msgID = msgID
            self._MessageBase__serial = serial
            self._MessageBase__data = args
        else:
            logging.error('Could not construct MessageOut: %s with arguments %s', msgID, args)
        return

    def _send(self, answerProtocolHandler, connection=NC_GAMESERVER):
        sent = False
        if MessageOut.network:
            if self._MessageBase__msgID != None and self.__dg.usedSize() > 0:
                logging.debug('Sent: %s', self)
                MessageOut.network.putMessage(self.__dg, connection)
                sent = True
                if self._MessageBase__msgID in list(allowedAnswersToQuestions.keys()):
                    if answerProtocolHandler:
                        answerProtocolHandler.rememberQuestion(self)
                    elif MessageOut.answerProtocolHandler:
                        MessageOut.answerProtocolHandler.rememberQuestion(self)
                    else:
                        logging.warning('Could not record an answer request for message: %s - there is no answerProtocolHandler', self.getID())
        else:
            logging.error('Could not send message (%r), because the network object has not been set', self.getID())
        return sent


class MessageOutWithAnswer(MessageOut):

    def __init__(self, answerHandler, msgID, *args):
        self._init(msgID, *args)
        self.sent = self._send(answerHandler)
        return


class MessageOutUsingConnection(MessageOut):

    def __init__(self, connectionEnum, msgID, *args):
        self._init(msgID, *args)
        self.sent = self._send(None, connectionEnum)
        return


class MessageOutToPlayer(MessageOut):

    def __init__(self, playerID, msgID, *args):
        self._init(msgID, *args)
        if MessageOut.network and MessageOut.network.gameClient:
            MessageOut.network.gameClient.sendToPlayer(playerID, self._MessageOut__dg)
        return


# return  # was bare module-level return

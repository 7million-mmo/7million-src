# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\network\Packet.pyo
# Compiled at: 2009-12-01 03:22:32
import logging
from proto.libs.activator.ActivatorMmo import ByteBufferReader, ByteBufferWriter
from client.libs.network.ProtocolDatatypes import MessageID, Serial, VariableLength, ProtocolBase
from functools import reduce

class ProtocolException(Exception):

    def __init__(self, t, message):
        self.message = message
        self.offendingType = t
        logging.error(self.message)
        return

    def __str__(self):
        return self.message


headerDescriptor = [
 MessageID, Serial]

def checkData_simple(descriptor, *args):

    def __checkType(v, t):
        if not isinstance(v, t):
            logging.error('Error encoding datagram. Expected type %s, but got a value of type %r', t, v)
            return True
        return False

    resultingTypeValuePairs = None
    if len(args) == len(descriptor):
        failure = False
        typeValuePairs = zip(descriptor, args)
        producedTVPairs = []
        for (t, v) in typeValuePairs:
            tType = type(t)
            if not failure:
                if tType == list:
                    failure = __checkType(v, tType)
                    if not failure:
                        length = len(v)
                        producedTVPairs.append((VariableLength, VariableLength(length)))
                        for element in v:
                            if not failure:
                                pairs = checkData_simple(t, *element)
                                if pairs is not None:
                                    producedTVPairs.extend(pairs)
                                else:
                                    failure = True

                elif tType == dict:
                    failure = __checkType(v, tType)
                    if not failure:
                        if len(v) == 1:
                            key = list(v.keys())[0]
                            value = list(v.values())[0]
                            if key in list(t.keys()):
                                producedTVPairs.append((type(key), key))
                                pairs = checkData_simple(t[key], *value)
                                if pairs is not None:
                                    producedTVPairs.extend(pairs)
                                else:
                                    failure = True
                            else:
                                logging.error('Error encoding datagram. Value %r not found in dictionary %s', v, t)
                                failure = True
                        else:
                            logging.error('Error encoding datagram. Dictionary passed in has length > 1: %s', v)
                            failure = True
                elif issubclass(t, ProtocolBase):
                    failure = __checkType(v, t)
                    if not failure:
                        producedTVPairs.append((t, v))
                else:
                    logging.error('Error encoding datagram. Encountered a unknown type: %s', t)
                    failure = True

        if not failure:
            resultingTypeValuePairs = producedTVPairs
    else:
        logging.error("Error encoding datagram. Descriptor length and arguments don't match: %s   vs.   %s", str(descriptor), str(args))
    return resultingTypeValuePairs


def checkData_multiMessage(descriptor, *args):
    resultingTypeValuePairs = None
    if len(args) and type(args[0]) == type(()):
        if len(args) == 1:
            accumulatedTypeValuePairs = []
            for tple in args[0]:
                if type(tple) == type(()):
                    if len(tple):
                        if type(tple[0]) != type(()):
                            result = checkData_simple(descriptor, *tple)
                            if result:
                                accumulatedTypeValuePairs.extend(result)
                            else:
                                logging.warning('Error encoding datagram in multimessage mode. Empty result will be returned')
                                accumulatedTypeValuePairs = None
                                break
                        else:
                            accumulatedTypeValuePairs = None
                            logging.error('Error encoding datagram in multimessage mode. Found nested tuples as input: %s', str(args))
                else:
                    accumulatedTypeValuePairs = None
                    logging.error('Error encoding datagram in multimessage mode. Expected a tuple inside a tuple but got something else: %s', str(args))

            if accumulatedTypeValuePairs and len(accumulatedTypeValuePairs) > 0:
                resultingTypeValuePairs = accumulatedTypeValuePairs
        else:
            logging.error('Error encoding datagram in multimessage mode. Found multiple tuples as input: %s', str(args))
    else:
        resultingTypeValuePairs = checkData_simple(descriptor, *args)
    return resultingTypeValuePairs


def encodeCheckedData(datagram, typeValuePairs):
    for (t, v) in typeValuePairs:
        v.toDatagram(datagram)

    return


class protocolSerial:

    def __init__(self):
        self.set(0)
        return

    def increment(self):
        self.serial += 1
        return

    def get(self):
        return Serial(self.serial)

    def set(self, value):
        self.serial = value
        return


sessionSerial = protocolSerial()

def encodePacket(dictionary, messageID, datagram, *args):
    global sessionSerial
    serial = None
    if messageID in dictionary:
        descriptor = dictionary[messageID]
        serial = sessionSerial.get()
        headerTV = checkData_simple(headerDescriptor, messageID, serial)
        sessionSerial.increment()
        if headerTV:
            bodyTV = checkData_multiMessage(descriptor, *args)
            if bodyTV:
                encodeCheckedData(datagram, headerTV)
                encodeCheckedData(datagram, bodyTV)
            elif args == () and descriptor == []:
                encodeCheckedData(datagram, headerTV)
            else:
                logging.error('Error building a message packet - args or descriptor are empty? for message of ID: %d', messageID)
    else:
        logging.error('Error building a message packet - encountered an unknown messageID: %d', messageID)
    return serial


def decodeData(datagramIt, descriptor):
    values = []
    for t in descriptor:
        tType = type(t)
        if tType == list:
            vl = VariableLength.fromDatagram(datagramIt)
            listResult = []
            for i in range(vl):
                listResult.append(decodeData(datagramIt, t))

            values.append(listResult)
        elif tType == dict:
            if len(t) > 0:
                firstkey = list(t.keys())[0]
                if isinstance(firstkey, ProtocolBase) and all(isinstance(k, type(firstkey)) for k in t.keys()):
                    key = firstkey.fromDatagram(datagramIt)
                    if key in t:
                        values.append({key: (decodeData(datagramIt, t[key]))})
                    else:
                        raise ProtocolException(t, 'Unknown key %r (of type %s) for dictionary %s' % (key, type(key), t))
                else:
                    raise ProtocolException(t, 'Dictionary keys are not all the same protocol datatype: %s' % list(t.keys()))
        elif issubclass(t, ProtocolBase):
            values.append(t.fromDatagram(datagramIt))
        else:
            raise ProtocolException(t, 'Incompatible / unknown type encountered: %s' % t)

    return tuple(values)


def decodeHeader(datagramIt):
    return decodeData(datagramIt, headerDescriptor)


def parsePacket(byteBufferReader, descriptorDict):
    (messageID, serial) = decodeHeader(byteBufferReader)
    logging.debug('Parsing %r', messageID)
    data = None
    if messageID in descriptorDict:
        descriptor = descriptorDict[messageID]
        data = decodeData(byteBufferReader, descriptor)
        if byteBufferReader.remaining() > 0:
            if len(descriptor) > 0:
                data = [
                 data]
                while byteBufferReader.remaining() > 0:
                    data.append(decodeData(byteBufferReader, descriptor))

            else:
                logging.error('Parse error: Packet too long. The message %s has no payload, but still there are %d bytes in the datagram', messageID, byteBufferReader.remaining())
    else:
        logging.error('Error parsing package: encountered an unknown ID: %r', messageID)
        messageID = None
        serial = None
    return (messageID, serial, data)


def hexdumpPacket(bytebuffer):
    if hasattr(bytebuffer, 'usedSize'):
        return bytebuffer.getBytes()[:bytebuffer.usedSize()].hex()
    else:
        bytebuffer.resetPosition()
        raw = bytebuffer.getBytes()
        return raw.hex()
    return


# return  # was bare module-level return

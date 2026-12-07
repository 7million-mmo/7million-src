# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\network\ProtocolDatatypes.pyo
# Compiled at: 2009-12-01 03:22:32
import logging
from math import log
from hashlib import md5
import struct, datetime
from panda3d.core import Vec2, Vec3
from proto.framework.utilities import toUnicode
from proto.libs.activator.ActivatorMmo import ByteBufferReader, ByteBufferWriter, ByteBufferUnderflowException
BYTE_MIN = 0
BYTE_MAX = 255
SIGNED_BYTE_MIN = -128
SIGNED_BYTE_MAX = 127
SHORT_MIN = -32768
SHORT_MAX = 32767
INT_MIN = -2147483648
INT_MAX = 2147483647
LONG_MIN = 0
LONG_MAX = pow(2, 65) - 1
DATAGRAM_MAX_SIZE = 65533
VL_MAX = pow(2, 15) - 1

class ProtocolBase(object):
    pass


class ProtocolBaseInt(ProtocolBase):

    def __repr__(self):
        return self.__class__.__name__ + '(' + int.__repr__(int(self)) + ')'

    def __str__(self):
        return int.__repr__(int(self))


class ProtocolBaseLong(ProtocolBase):

    def __repr__(self):
        return self.__class__.__name__ + '(' + int.__repr__(int(self)) + ')'

    def __str__(self):
        return int.__repr__(int(self))


class ProtocolBaseList(ProtocolBase):

    def __str__(self):
        return '[%s]' % (', ').join([v for v in self])

    def __repr__(self):
        return '%s([%s])' % (self.__class__.__name__, (', ').join([v for v in self]))


class ProtocolBaseValue(ProtocolBase):

    def __repr__(self):
        return '%s(%s)' % (self.__class__.__name__, str(self.value))

    def __str__(self):
        return str(self.value)

    def __eq__(self, other):
        if isinstance(other, self.__class__):
            return self.value == other.value
        elif isinstance(other, type(self.value)):
            return self.value == other
        else:
            return NotImplemented
        return

    def __ne__(self, other):
        result = self.__eq__(other)
        if result is NotImplemented:
            return result
        return not result

    def __hash__(self):
        return self.value.__hash__()


class Vector2(Vec2, ProtocolBase):

    def __init__(self, x=0, y=0):
        Vec2.__init__(self)
        self.set(x, y)
        return

    def toDatagram(self, datagram):
        datagram.writeFloat(self.getX())
        datagram.writeFloat(self.getY())
        return

    @classmethod
    def fromDatagram(cls, datagramIt):
        x = datagramIt.readFloat()
        y = datagramIt.readFloat()
        return cls(x, y)

    def __eq__(self, other):
        if isinstance(other, self.__class__):
            return self.eq(other) == 1
        else:
            return NotImplemented
        return

    def __ne__(self, other):
        result = self.__eq__(other)
        if result is NotImplemented:
            return result
        return not result

    def __str__(self):
        return '(%.3f, %.3f)' % (self.getX(), self.getY())

    def __repr__(self):
        return self.__class__.__name__ + '(%f, %f)' % (self.getX(), self.getY())


class Vector3(Vec3, ProtocolBase):

    def __init__(self, x=0, y=0, z=0):
        Vec3.__init__(self)
        self.set(x, y, z)
        return

    def toDatagram(self, datagram):
        datagram.writeFloat(self.getX())
        datagram.writeFloat(self.getY())
        datagram.writeFloat(self.getZ())
        return

    @classmethod
    def fromDatagram(cls, datagramIt):
        x = datagramIt.readFloat()
        y = datagramIt.readFloat()
        z = datagramIt.readFloat()
        return cls(x, y, z)

    def __eq__(self, other):
        if isinstance(other, self.__class__):
            return self.eq(other) == 1
        else:
            return NotImplemented
        return

    def __ne__(self, other):
        result = self.__eq__(other)
        if result is NotImplemented:
            return result
        return not result

    def __str__(self):
        return '(%.3f, %.3f, %.3f)' % (self.getX(), self.getY(), self.getZ())

    def __repr__(self):
        return self.__class__.__name__ + '(%f, %f, %f)' % (self.getX(), self.getY(), self.getZ())


class Float(ProtocolBase, float):

    def __init__(self, value):
        pass  # float is immutable; value set by __new__
        return

    def toDatagram(self, datagram):
        datagram.writeFloat(self)
        return

    @classmethod
    def fromDatagram(cls, datagramIt):
        return cls(datagramIt.readFloat())

    def __repr__(self):
        return self.__class__.__name__ + '(' + float.__repr__(float(self)) + ')'


class Int(ProtocolBaseInt, int):

    def __init__(self, value):
        pass  # int is immutable; value set by __new__
        return

    def toDatagram(self, datagram):
        datagram.writeInt(self)
        return

    @classmethod
    def fromDatagram(cls, datagramIt):
        return cls(datagramIt.readInt())


class Long(ProtocolBaseLong, int):

    def __init__(self, value):
        pass  # int is immutable; value set by __new__
        return

    def toDatagram(self, datagram):
        datagram.writeInt64(self)
        return

    @classmethod
    def fromDatagram(cls, datagramIt):
        return cls(datagramIt.readInt64())


class Short(ProtocolBaseInt, int):

    def __init__(self, value):
        pass  # int is immutable; value set by __new__
        return

    def toDatagram(self, datagram):
        datagram.writeShort(self)
        return

    @classmethod
    def fromDatagram(cls, datagramIt):
        return cls(datagramIt.readShort())


class Byte(ProtocolBaseInt, int):

    def __init__(self, value):
        pass  # int is immutable; value set by __new__
        return

    def toDatagram(self, datagram):
        datagram.writeUChar(self)
        return

    @classmethod
    def fromDatagram(cls, datagramIt):
        return cls(datagramIt.readUChar())


class SignedByte(ProtocolBaseInt, int):

    def __init__(self, value):
        pass  # int is immutable; value set by __new__
        return

    def toDatagram(self, datagram):
        datagram.writeChar(self)
        return

    @classmethod
    def fromDatagram(cls, datagramIt):
        # Py3 readChar() returns int (0..255); convert to signed -128..127.
        v = int(datagramIt.readChar())
        if v >= 128:
            v -= 256
        return cls(v)


class VariableLength(ProtocolBaseInt, int):

    def __init__(self, value):
        pass  # int is immutable; value set by __new__
        hi = value // 128
        lo = value % 128
        self.bytes = []
        if hi > 0:
            self.bytes = [
             lo + 128, hi]
        else:
            self.bytes = [
             lo]
        return

    def toDatagram(self, datagram):
        l = len(self.bytes)
        if l > 0 and l <= 2:
            for b in self.bytes:
                datagram.writeUChar(b)

        return

    @classmethod
    def fromDatagram(cls, datagramIt):
        lo = datagramIt.readUChar()
        if lo > 127:
            hi = datagramIt.readUChar()
            return cls(lo - 128 + hi * 128)
        return cls(lo)


class Bitfield(ProtocolBaseValue):

    def __init__(self, value):
        self.value = int(value)
        self.__updateBytes()
        return

    def __updateBytes(self):
        self.bytes = []
        value = self.value
        byte = value % 128
        value //= 128
        while value > 0:
            byte += 128
            self.bytes.append(byte)
            byte = value % 128
            value //= 128

        self.bytes.append(byte)
        return

    def setBit(self, num, value=True):
        if value:
            self.value = int(self.value | 1 << num)
        else:
            self.value = int(self.value & ~(1 << num))
        return

    def getBit(self, num):
        if self.value & int(1 << num) > 0:
            return True
        return False

    def toDatagram(self, datagram):
        self.__updateBytes()
        for b in self.bytes:
            datagram.writeUChar(b)

        return

    @classmethod
    def fromDatagram(cls, datagramIt):
        value = 0
        multiplicand = 1
        byte = 128
        while byte >= 128:
            byte = datagramIt.readUChar()
            value += (byte & 127) * multiplicand
            multiplicand *= 128

        return cls(value)

    def __and__(self, rhs):
        return self.value & rhs

    def __rand__(self, lhs):
        return lhs & self.value

    def __or__(self, rhs):
        return self.value | rhs

    def __ror__(self, lhs):
        return lhs | self.value

    def __str__(self):
        if self.value > 0:
            numBits = int(log(self.value, 2))
            binary = ''
            for bit in range(numBits + 1):
                if self.getBit(bit):
                    binary = '1' + binary
                else:
                    binary = '0' + binary

        else:
            binary = '0'
        return binary


class String(ProtocolBaseValue):

    def __init__(self, value, maxLength=VL_MAX):
        if maxLength > VL_MAX:
            maxLength = VL_MAX
        self.__maxLength = maxLength
        uniStr = toUnicode(value)
        if len(uniStr) > self.__maxLength:
            logging.warning('Unicode string exceeds maximum length (%d), was trimmed', self.__maxLength)
            uniStr = uniStr[:self.__maxLength]
        self.value = str(uniStr)
        self.utf8Str = self.value.encode('utf-8')
        textLength = len(self.utf8Str)
        if textLength > VL_MAX:
            raise EncodeException(type(self), VL_MAX, textLength)
        self.vl = VariableLength(textLength)
        return

    def capitalize(self):
        return String(self.value.capitalize())

    def toDatagram(self, datagram):
        self.vl.toDatagram(datagram)
        for b in self.utf8Str:
            datagram.writeChar(b)

        return

    @classmethod
    def fromDatagram(cls, datagramIt):
        vl = VariableLength.fromDatagram(datagramIt)
        # Py3: readChar() returns int (0..255); accumulate via bytearray.
        buf = bytearray()
        for i in range(vl):
            buf.append(datagramIt.readChar())

        uniStr = u''
        try:
            uniStr = bytes(buf).decode('utf-8')
        except UnicodeDecodeError:
            logging.error("Error decoding a utf-8 string: '%s'", repr(bytes(buf)))

        return cls(uniStr)

    def __repr__(self):
        return self.__class__.__name__ + '(' + repr(self.value) + ')'

    def __str__(self):
        return repr(self.value)


class Array(ProtocolBaseList, list):

    def __init__(self, value):
        list.__init__(self, value)
        return

    def toDatagram(self, datagram):
        for b in self:
            datagram.writeUChar(b)

        return

    @classmethod
    def fromDatagram(cls, datagramIt):
        length = datagramIt.remaining()
        data = []
        for i in range(length):
            data.append(int(datagramIt.readUChar()))

        return cls(data)


class ArrayVL(ProtocolBaseList, list):

    def __init__(self, value):
        list.__init__(self, value)
        self.vl = VariableLength(len(self))
        return

    def toDatagram(self, datagram):
        self.vl.toDatagram(datagram)
        for b in self:
            datagram.writeUChar(b)

        return

    @classmethod
    def fromDatagram(cls, datagramIt):
        vl = VariableLength.fromDatagram(datagramIt)
        data = []
        for i in range(vl):
            data.append(int(datagramIt.readUChar()))

        return cls(data)


class Position(Vector3):
    pass


class HPR(Vector3):
    pass


class Transform(ProtocolBase):

    def __init__(self, position, hpr):
        self.position = Vector3()
        self.position.set(position.getX(), position.getY(), position.getZ())
        self.hpr = HPR()
        self.hpr.set(hpr.getX(), hpr.getY(), hpr.getZ())
        return

    def toDatagram(self, datagram):
        self.position.toDatagram(datagram)
        self.hpr.toDatagram(datagram)
        return

    @classmethod
    def fromDatagram(cls, datagramIt):
        position = Vector3.fromDatagram(datagramIt)
        hpr = HPR.fromDatagram(datagramIt)
        return cls(position, hpr)

    def __eq__(self, other):
        if isinstance(other, Transform):
            return self.position == other.position and self.hpr == other.hpr
        else:
            return NotImplemented
        return

    def __ne__(self, other):
        result = self.__eq__(other)
        if result is NotImplemented:
            return result
        return not result

    def __repr__(self):
        return '%s(%s, %s)' % (self.__class__.__name__, repr(self.position), repr(self.hpr))

    def __str__(self):
        return '(%s, %s)' % (str(self.position), str(self.hpr))


class Heading(Float):
    pass


class Speed(Float):
    pass


class Serial(Int):
    pass


class ObjectID(Int):

    def getID(self):
        return self


class ResourceID(Int):
    pass


class MessageID(Short):
    pass


class Boolean(Byte):  # bool is not subclassable in Py3; behave like Byte/int

    def __init__(self, value):
        # Byte/int is immutable; value already set via __new__-style path
        return


class ObjectResourcePair(ProtocolBase):

    def __init__(self, objectID, resourceID):
        self.objectID = ObjectID(objectID)
        self.resourceID = ResourceID(resourceID)
        return

    def toDatagram(self, datagram):
        datagram.writeInt(self.objectID.getID())
        datagram.writeInt(self.resourceID)
        return

    @classmethod
    def fromDatagram(cls, datagramIt):
        return cls(datagramIt.readInt(), datagramIt.readInt())

    def __eq__(self, other):
        if isinstance(other, ObjectResourcePair):
            return self.objectID == other.objectID and self.resourceID == other.resourceID
        else:
            return NotImplemented
        return

    def __ne__(self, other):
        result = self.__eq__(other)
        if result is NotImplemented:
            return result
        return not result

    def __repr__(self):
        return '%s(%s, %s)' % (self.__class__.__name__, repr(self.objectID), repr(self.resourceID))

    def __str__(self):
        return '(%s, %s)' % (str(self.objectID), str(self.resourceID))


class ProgressMixin:

    def toFloat(self):
        f = 0.0
        if self.maximum > 0:
            f = min(float(self.current) / self.maximum, 1.0)
        return f

    def completed(self):
        return self.current & self.maximum == self.maximum

    def __repr__(self):
        return '%s(%s, %s)' % (self.__class__.__name__, repr(self.current), repr(self.maximum))

    def __str__(self):
        return '%s/%s' % (str(self.current), str(self.maximum))

    def __hash__(self):
        raise TypeError('Progress objects are unhashable')
        return


class ProgressInt(ProgressMixin, ProtocolBase):

    def __init__(self, current, maximum):
        if current < 0 or maximum < 0:
            logging.error('Negative values in ProgressInt %d/%d - ignoring', current, maximum)
        self.current = max(current, 0)
        self.maximum = max(maximum, 0)
        return

    def toDatagram(self, datagram):
        datagram.writeUInt(self.current)
        datagram.writeUInt(self.maximum)
        return

    @classmethod
    def fromDatagram(cls, datagramIt):
        return cls(datagramIt.readUInt(), datagramIt.readUInt())

    def getNewlySetBits(self, newProgress):
        if newProgress.current > self.maximum or newProgress.maximum != self.maximum:
            logging.error('Progress increase inconsistent: current %r, new %r', self, newProgress)
        bitDifference = self.current ^ newProgress.current
        setBits = bitDifference & ~self.current
        clearedBits = bitDifference & self.current
        if clearedBits:
            logging.error('ProgressInt update removed bits from previous value. Current: %r, previous: %r', newProgress, self)
        return [index for index in range(32) if setBits & 1 << index]

    def __eq__(self, other):
        if isinstance(other, ProgressInt):
            return (
             self.current, self.maximum) == (other.current, other.maximum)
        else:
            return NotImplemented
        return

    def __ne__(self, other):
        result = self.__eq__(other)
        if result is NotImplemented:
            return result
        return not result


class ProgressByte(ProgressMixin, ProtocolBase):

    def __init__(self, current, maximum):
        self.current = min(max(current, 0), 255)
        self.maximum = min(max(maximum, 0), 255)
        return

    def toDatagram(self, datagram):
        datagram.writeUChar(self.current)
        datagram.writeUChar(self.maximum)
        return

    @classmethod
    def fromDatagram(cls, datagramIt):
        return cls(datagramIt.readUChar(), datagramIt.readUChar())

    def __eq__(self, other):
        if isinstance(other, ProgressByte):
            return (
             self.current, self.maximum) == (other.current, other.maximum)
        else:
            return NotImplemented
        return

    def __ne__(self, other):
        result = self.__eq__(other)
        if result is NotImplemented:
            return result
        return not result


class MD5(ProtocolBaseValue):

    def __init__(self, str):
        m = md5()
        # Py3 hashlib requires bytes-like input. The decompiled callers pass
        # either a str (Grid.getMd5) or already bytes; accept both.
        if isinstance(str, (bytes, bytearray)):
            m.update(str)
        else:
            m.update(str.encode('latin-1'))
        self.value = m.digest()
        return

    def toDatagram(self, datagram):
        for b in self.value:
            # Py3: iterating bytes yields ints already.
            datagram.writeUChar(b if isinstance(b, int) else ord(b))

        return

    @staticmethod
    def fromMD5(digest):
        newMD5 = MD5('')
        newMD5.value = digest
        return newMD5

    @classmethod
    def fromDatagram(cls, datagramIt):
        newData = cls(b'')
        # Py3: store the 16 raw digest bytes as bytes, not str.
        buf = bytearray()
        for b in range(16):
            buf.append(datagramIt.readUChar())
        newData.value = bytes(buf)
        return newData

    def __str__(self):
        # Py3: bytes.hex() replaces str.encode('hex').
        v = self.value
        if isinstance(v, str):
            v = v.encode('latin-1')
        return v.hex()

    def __repr__(self):
        return "%s.fromMD5('%s')" % (self.__class__.__name__, self.value)


class Date(ProtocolBaseValue):

    def __init__(self, y, m, d):
        if y == 0 and m == 0 and d == 0 or y == 0 and m == 1 and d == 0:
            y = datetime.MINYEAR
            m = 1
            d = 1
        try:
            self.value = datetime.date(y, m, d)
        except ValueError:
            logging.warning('Date was initialized with out of range data (%d/%d/%d). returning a defaut date', y, m, d)
            self.value = datetime.date(datetime.MINYEAR, 1, 1)

        return

    def toDatagram(self, datagram):
        datagram.writeShort(self.value.year)
        datagram.writeUChar(self.value.month)
        datagram.writeUChar(self.value.day)
        return

    @classmethod
    def fromDatagram(cls, datagramIt):
        year = datagramIt.readShort()
        month = datagramIt.readUChar()
        day = datagramIt.readUChar()
        return Date(year, int(month), int(day))

    def __repr__(self):
        return '%s(%s, %s, %s)' % (self.__class__.__name__, self.value.year, self.value.month, self.value.day)


class Time(ProtocolBaseValue):

    def __init__(self, h, m, s):
        try:
            self.value = datetime.time(h, m, s)
        except ValueError:
            self.value = datetime.time(0, 0, 0)

        return

    def toDatagram(self, datagram):
        t = self.value.hour * 3600 + self.value.minute * 60 + self.value.second
        datagram.writeInt(t)
        return

    @classmethod
    def fromDatagram(cls, datagramIt):
        t = datagramIt.readInt()
        # Py3 port: integer division (datetime.time rejects floats)
        return Time(t // 3600, t % 3600 // 60, t % 60)

    def __repr__(self):
        return '%s(%s, %s, %s)' % (self.__class__.__name__, self.value.hour, self.value.minute, self.value.second)


class HeadEquip(ObjectResourcePair):
    pass


class ShirtEquip(ObjectResourcePair):
    pass


class PulloverEquip(ObjectResourcePair):
    pass


class JacketEquip(ObjectResourcePair):
    pass


class HandsEquip(ObjectResourcePair):
    pass


class LegsEquip(ObjectResourcePair):
    pass


class ShoesEquip(ObjectResourcePair):
    pass


class SocksEquip(ObjectResourcePair):
    pass


class Accessory1Equip(ObjectResourcePair):
    pass


class Accessory2Equip(ObjectResourcePair):
    pass


class FaceID(ResourceID):
    pass


class SkinID(ResourceID):
    pass


class HairID(ResourceID):
    pass


class BeardID(ResourceID):
    pass


class SideburnsID(ResourceID):
    pass


class CharacterType(Byte):
    pass


class BagID(Byte):
    pass


class SlotID(Byte):
    pass


class Price(Int):
    pass


class CoinPrice(Int):
    pass


class RequiredSkill(Int):
    pass


class Stacking(Short):
    pass


class Rarity(Byte):
    pass


class IsQuestRelevant(Boolean):
    pass


class IsBound(Boolean):
    pass


class IsLocked(Boolean):
    pass


class IsPlaceHolder(Boolean):
    pass


class IsNew(Boolean):
    pass


class Binding(Byte):
    pass


class Condition(Float):
    pass


class ConditionDecrease(Float):
    pass


class IconID(ResourceID):
    pass


class StringID(Short):
    pass


class Charges(Short):
    pass


class Cooldown(Int):
    pass


class StableID(ObjectID):
    pass


class QuestID(ObjectID):
    pass


class TournamentID(ObjectID):
    pass


class DisplayOrder(Short):
    pass


def getPositionFromNodepath(nodePath):
    nppos = nodePath.getPos()
    pos = Position(nppos.getX(), nppos.getY(), nppos.getZ())
    return pos


def getXYFromNodepath(nodePath):
    nppos = nodePath.getPos()
    return (Float(nppos.getX()), Float(nppos.getY()))


def getHeadingFromNodepath(nodePath):
    return Heading(nodePath.getH())


def getXYHeadingFromNodepath(nodePath):
    (x, y) = getXYFromNodepath(nodePath)
    return (x, y, getHeadingFromNodepath(nodePath))


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\casts\PandaBitCast.pyo
# Compiled at: 2009-12-01 03:22:54
from panda3d.core import BitMask32
from proto.framework.Caster import Caster, registerCaster
from functools import reduce

class PandaBitCast(Caster):

    def __init__(self):
        self.typeName = 'Bit'
        self.typeNameLen = len(self.typeName)
        return

    def accepted(self, value):
        return value[:self.typeNameLen] == self.typeName and value[self.typeNameLen] == '(' and value[-1] == ')'

    def __call__(self, value):
        value = value[self.typeNameLen + 1:-1]
        value = value.split(',')
        bits = []
        for n in value:
            if n:
                n = int(n)
                bits.append(BitMask32.bit(n))

        if bits:
            return reduce(BitMask32.__or__, bits)
        else:
            return BitMask32()
        return


registerCaster('PandaBitCast', 'proto.framework.casts.PandaBitCast')
# return  # was bare module-level return

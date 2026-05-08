# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\casts\ScalarCast.pyo
# Compiled at: 2009-12-01 03:22:54
from proto.framework.Caster import Caster

class ScalarCast(Caster):

    def __init__(self, typeName, classes):
        self.typeName = typeName
        self.typeNameLen = len(typeName)
        self.classes = classes
        return

    def accepted(self, value):
        return value[:self.typeNameLen] == self.typeName and value[self.typeNameLen] == '(' and value[-1] == ')'

    def __call__(self, value):
        value = value[self.typeNameLen + 1:-1]
        value = value.split(',')
        cls = self.classes[len(value) - 2]
        value = [float(n) for n in value]
        return cls(*value)


# return  # was bare module-level return

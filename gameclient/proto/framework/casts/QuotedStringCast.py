# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\casts\QuotedStringCast.pyo
# Compiled at: 2009-12-01 03:22:54
from proto.framework.Caster import Caster, registerCaster

class QuotedStringCast(Caster):

    def accepted(self, value):
        return value and value[0] == value[-1] and value[0] in ('"', "'")

    def __call__(self, value):
        return value[1:-1]


registerCaster('QuotedStringCast', 'proto.framework.casts.QuotedStringCast')
# return  # was bare module-level return

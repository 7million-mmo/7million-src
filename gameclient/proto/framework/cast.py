# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\cast.pyo
# Compiled at: 2009-12-01 03:22:54
from proto.framework.Caster import getClassRegistry

class cast(object):
    __casters__ = []

    def __new__(cls, value):
        try:
            value = int(value)
        except (ValueError, TypeError):
            try:
                value = float(value)
            except (ValueError, TypeError):
                value = str(value).strip()
                for cast in cls.__casters__:
                    if cast.accepted(value):
                        value = cast(value)
                        break

        return value


import proto.framework.casts
cast.__casters__ = [cls() for cls in getClassRegistry().queryMeta(isCaster=True)]
# return  # was bare module-level return

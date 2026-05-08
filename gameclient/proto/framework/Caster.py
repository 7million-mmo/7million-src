# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\Caster.pyo
# Compiled at: 2009-12-01 03:22:54
import logging
from proto.framework.ClassRegistry import ClassRegistry

class Caster:

    def accepted(self, value):
        logging.error('Caster.accepted called (generic class has no implementation)')
        raise NotImplemented
        return

    def __call__(self, value):
        logging.error('Caster called (generic class has no implementation)')
        raise NotImplemented
        return


def getClassRegistry():
    return ClassRegistry.instantiateSingleton()


def registerCaster(*args, **kw):
    getClassRegistry().registerClass(isCaster=True, *args, **kw)
    return


# return  # was bare module-level return

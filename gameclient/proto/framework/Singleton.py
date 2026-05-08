# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\Singleton.pyo
# Compiled at: 2009-12-01 03:22:54


class Singleton:
    _singletonInstance = None

    def __init__(self):
        if self.__class__.getSingleton() is None:
            self.__class__.resetSingleton(self)
        else:
            raise RuntimeError('Singleton already set')
        return

    @classmethod
    def instantiateSingleton(cls, *args):
        if cls.getSingleton() is None:
            cls.resetSingleton(cls(*args))
        return cls.getSingleton()

    @classmethod
    def resetSingleton(cls, inst=None):
        if cls._singletonInstance is not None and id(inst) != id(cls._singletonInstance):
            cls.destroy(cls._singletonInstance)
        cls._singletonInstance = inst
        return

    @classmethod
    def getSingleton(cls):
        return cls._singletonInstance

    def destroy(self):
        return


# return  # was bare module-level return

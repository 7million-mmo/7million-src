# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\WorldInfo.pyo
# Compiled at: 2009-12-01 03:22:38


class WorldInfo:

    def __init__(self, address, port, name, load, language, isActive):
        self.__address = address
        self.__port = port
        self.__name = name
        self.__load = load
        self.__language = language
        self.__isActive = isActive
        return

    def getAddress(self):
        return self.__address

    def getPort(self):
        return self.__port

    def getName(self):
        return self.__name

    def getLoad(self):
        return self.__load

    def getLanguage(self):
        return self.__language

    def getActive(self):
        return self.__isActive


# return  # was bare module-level return

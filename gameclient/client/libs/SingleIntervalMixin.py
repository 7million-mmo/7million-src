# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\SingleIntervalMixin.pyo
# Compiled at: 2009-12-01 03:22:38


class SingleIntervalMixin:

    def __init__(self):
        self.__interval = None
        return

    def destroy(self):
        self.finishInterval()
        return

    def finishInterval(self):
        if self.__interval:
            self.__interval.finish()
        self.__interval = None
        return

    def setInterval(self, interval, startInterval=False):
        self.finishInterval()
        self.__interval = interval
        if startInterval:
            self.__interval.start()
        return

    def getInterval(self):
        return self.__interval


# return  # was bare module-level return

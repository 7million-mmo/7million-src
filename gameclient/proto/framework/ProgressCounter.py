# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\ProgressCounter.pyo
# Compiled at: 2009-12-01 03:22:54
import inspect

class ProgressCounter:

    def __init__(self, *args, **kw):
        self.start(*args, **kw)
        return

    def start(self, max=0, current=0):
        self.__max = max
        self.__current = current
        return

    def getMax(self):
        return self.__max

    def setMax(self, max):
        self.__max = max
        return

    def getCurrent(self):
        return self.__current

    def setCurrent(self, current):
        self.__current = current
        return

    def resetCurrent(self):
        self.setCurrent(0)
        return

    def finish(self):
        self.setCurrent(self.__max)
        return

    def increase(self, value):
        current = self.__current + value
        self.setCurrent(min(current, self.__max))
        return

    def decrease(self, value):
        current = self.__current - value
        self.setCurrent(max(current, 0))
        return


class ProgressController(ProgressCounter):

    def start(self, max=0, current=0, updateFrequency=0.0):
        ProgressCounter.start(self, max, current)
        self.__updateFrequency = updateFrequency
        self.__lastUpdate = 0.0
        return

    def getUpdateFrequency(self):
        return self.updateFrequency

    def setUpdateFrequency(self, updateFrequency):
        self.updateFrequency = updateFrequency
        self.__lastUpdate = 0.0
        return

    def setCurrent(self, current):
        ProgressCounter.setCurrent(self, current)
        dt = globalClock.getDt()
        self.__lastUpdate += dt
        if self.__lastUpdate > self.__updateFrequency:
            self.__lastUpdate = 0
            sig = inspect.getfullargspec(self.update)
            args = len(sig[0])
            if args == 1:
                self.update()
            if args == 2:
                self.update(current)
            if args > 2:
                self.update(current, self.getMax())
        return

    def update(self):
        raise NotImplementedError('ProgressController.update')
        return


class RenderController(ProgressController):

    def update(self, current):
        base.graphicsEngine.renderFrame()
        return


# return  # was bare module-level return

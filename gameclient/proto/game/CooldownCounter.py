# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\game\CooldownCounter.pyo
# Compiled at: 2009-12-01 03:22:48
from direct.interval.IntervalGlobal import Sequence, Wait, Func

class CooldownCounter:

    def __init__(self, initialValue=0.0, callback=None, *callbackArgs):
        self.initialValue = initialValue
        self.callback = callback
        self.callbackArgs = callbackArgs
        self.interval = None
        self.isStopping = False
        return

    def getTime(self):
        if self.interval:
            return self.interval.getT()
        return 0.0

    def setSpeed(self, speed):
        self.speed = speed
        return

    def getSpeed(self):
        return self.speed

    def isRunning(self):
        if self.interval:
            return self.interval.isPlaying()
        return False

    def isFinished(self):
        if self.interval:
            return self.interval.isStopped() and not self.interval.isPlaying()
        return True

    def isPaused(self):
        if self.interval:
            return not self.interval.isPlaying() and not self.interval.isStopped()
        return False

    def __beginInterval(self, intervalFuncName, initialValue, callback, *callbackArgs):
        self.stop(True)
        if initialValue is not None:
            self.initialValue = initialValue
        if callback is not None:
            self.callback = callback
            self.callbackArgs = callbackArgs
        if self.callback:
            self.interval = Sequence(Wait(self.initialValue), Func(self.callback, *self.callbackArgs))
        else:
            self.interval = Sequence(Wait(self.initialValue))
        intervalFunc = getattr(self.interval, intervalFuncName, None)
        if callable(intervalFunc):
            intervalFunc()
        else:
            logging.error('Trying to call invalid interval function %s', intervalFuncName)
        return

    def start(self, initialValue=None, callback=None, *callbackArgs):
        self.__beginInterval('start', initialValue, callback, *callbackArgs)
        return

    def loop(self, initialValue=None, callback=None, *callbackArgs):
        self.__beginInterval('loop', initialValue, callback, *callbackArgs)
        return

    def stop(self, ignoreCallback=False):
        if self.interval and not self.isStopping:
            if ignoreCallback:
                self.interval.clearIntervals()
            self.isStopping = True
            self.interval.finish()
            self.interval = None
            self.isStopping = False
        return

    def pause(self):
        if self.interval:
            self.interval.pause()
        return

    def resume(self):
        if self.interval:
            self.interval.resume()
        return


# return  # was bare module-level return

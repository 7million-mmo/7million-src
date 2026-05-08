# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\IntervalQueue.pyo
# Compiled at: 2009-12-01 03:22:38
from direct.interval.IntervalGlobal import Sequence, Func

class IntervalQueue:

    def __init__(self):
        self.__reset()
        return

    def __reset(self):
        self.intervals = []
        self.__finishing = False
        return

    def __kickOffNextInterval(self):
        if not self.__finishing:
            if len(self.intervals) > 0:
                stoppedInterval = self.intervals.pop(0)
                if len(self.intervals) > 0:
                    self.intervals[0].start()
        return

    def destroy(self, completeAllIntervals=False):
        if len(self.intervals) > 0:
            self.__finishing = True
            intervalsToFinish = [
             self.intervals[0]]
            if completeAllIntervals == True:
                intervalsToFinish = self.intervals
            for interval in intervalsToFinish:
                interval.finish()

        self.__reset()
        return

    def __getModifiedInterval(self, interval):
        return Sequence(interval, Func(self.__kickOffNextInterval), name=interval.getName() + '.intervalQueueWrapped')

    def add(self, interval):
        modifiedInterval = self.__getModifiedInterval(interval)
        self.intervals.append(modifiedInterval)
        if len(self.intervals) == 1:
            self.intervals[0].start()
        return modifiedInterval

    def replaceRunningInterval(self, oldInterval, newInterval):
        if not self.isEmpty():
            if oldInterval == self.intervals[0]:
                self.__finishing = True
                oldInterval.finish()
                self.__finishing = False
                modifiedInterval = self.__getModifiedInterval(newInterval)
                self.intervals[0] = modifiedInterval
                modifiedInterval.start()
                return modifiedInterval
        return

    def remove(self, interval):
        if not self.isEmpty():
            if self.intervals[0] == interval:
                self.intervals[0].finish()
                return True
            elif interval in self.intervals:
                self.__finishing = True
                self.intervals.remove(interval)
                interval.finish()
                self.__finishing = False
                return True
        return False

    def hasInterval(self, interval):
        return interval in self.intervals

    def isEmpty(self):
        return len(self.intervals) < 1


# return  # was bare module-level return

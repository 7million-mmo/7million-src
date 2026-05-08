# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\Runnable.pyo
# Compiled at: 2009-12-01 03:22:54
from direct.task import Task
from proto.framework.utilities import createTask, removeTask

class Runnable:

    def __init__(self, priority=0):
        self.__task = None
        self.__priority = priority
        return

    def activate(self):
        if not bool(self.__task):
            self.__task = createTask(self._doTick, priority=self.__priority)
            return True
        return False

    def deactivate(self):
        if bool(self.__task):
            self.__task = removeTask(self.__task)
            return True
        return False

    def isActivated(self):
        return bool(self.__task)

    def tick(self, dt):
        raise NotImplemented('%s.tick: missing implementation' % self.__class__.__name__)
        return

    def _doTick(self, task):
        self.tick(globalClock.getDt())
        return Task.cont


# return  # was bare module-level return

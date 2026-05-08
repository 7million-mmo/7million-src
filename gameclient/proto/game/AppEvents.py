# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\game\AppEvents.pyo
# Compiled at: 2009-12-01 03:22:48
import os
from proto.framework.Singleton import Singleton
from proto.game.Application import getLogDirectory, getLogFileName

class AppEvents(Singleton):

    def __init__(self, filename='Events_' + getLogFileName()):
        self.logFile = file(os.path.join(getLogDirectory(), filename), 'w')
        return

    def log(self, message, *args):
        m = message % args
        if type(m) == unicode:
            m = m.encode('utf8')
        self.logFile.write(m + '\n')
        return


def appEvent(message, *args):
    ae = AppEvents.getSingleton()
    if ae:
        ae.log(message, *args)
    return


# return  # was bare module-level return

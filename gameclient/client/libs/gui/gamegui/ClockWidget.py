# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\ClockWidget.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from panda3d.core import NodePath, Vec3
from direct.interval.IntervalGlobal import Sequence, Wait, Func
from proto.gui.Button import Button
from proto.gui.OrderedGeom import OrderedGeom

class ClockWidget(Button):

    def __init__(self, name=None, globalTimeIcon=None, countDownTimeIcon=None, iconPos=Vec3(0, 0, 0), **kwds):
        Button.__init__(self, name, command=self.toggleTime, **kwds)
        self.initialiseoptions(ClockWidget)
        self.serverTime = 0
        self.countDownTime = 0
        self.increaseSequence = None
        self.clockButtonDict = {}
        self.clockButtonDict[True] = Button('', command=self.toggleTime, geom=OrderedGeom(countDownTimeIcon).geom, relief=None, pressEffect=0)
        self.clockButtonDict[False] = Button('', command=self.toggleTime, geom=OrderedGeom(globalTimeIcon).geom, relief=None, pressEffect=0)
        for (k, clockButton) in list(self.clockButtonDict.items()):
            clockButton.reparentTo(self)
            clockButton.setPos(iconPos)

        self.setIsInstance(False)
        return

    def destroy(self):
        if self.increaseSequence:
            self.increaseSequence.finish()
            self.increaseSequence = None
        for (k, clockButton) in list(self.clockButtonDict.items()):
            clockButton.destroy()

        self.clockButtonDict = {}
        Button.destroy(self)
        return

    def toggleTime(self):
        if self.timeToggleAllowed:
            self.setShowCountDown(not self.showCountDown)
        return

    def setIsInstance(self, isInstance):
        self.timeToggleAllowed = isInstance
        self.setShowCountDown(isInstance)
        return

    def setShowCountDown(self, showCountDown):
        self.showCountDown = showCountDown
        for (key, clockButton) in list(self.clockButtonDict.items()):
            if key == self.showCountDown:
                clockButton.show()
            else:
                clockButton.hide()

        self.showTime()
        return

    def synchronizeServerTime(self, hours, minutes):
        self.serverTime = hours * 60 + minutes
        if self.increaseSequence:
            self.increaseSequence.finish()
        self.increaseSequence = Sequence(Wait(60), Func(self.incrementServerTime))
        self.increaseSequence.loop()
        self.showTime()
        return

    def incrementServerTime(self):
        self.serverTime = self.serverTime + 1
        self.showTime()
        return

    def updateCountdown(self, time):
        self.countDownTime = time
        self.showTime()
        return

    def showTime(self):
        if self.showCountDown:
            time = self.countDownTime
        else:
            time = self.serverTime
        if time > 3600:
            self['text'] = '%0.2d:%0.2d:%0.2d' % (time / 3600, time % 3600 / 60, time % 3600 % 60)
        else:
            self['text'] = '%0.2d:%0.2d' % (time / 60, time % 60)
        return


# return  # was bare module-level return

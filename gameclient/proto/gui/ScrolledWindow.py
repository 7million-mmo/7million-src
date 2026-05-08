# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\ScrolledWindow.pyo
# Compiled at: 2009-12-01 03:22:47
import direct.gui.DirectGuiGlobals as DGG
from direct.interval.LerpInterval import LerpFunc
from direct.interval.MetaInterval import Sequence
from direct.interval.FunctionInterval import Wait, Func
from proto.gui.ScrolledFrame import ScrolledFrame
from proto.gui.Group import _Group
from proto.gui.Window import Window
from proto.gui.ClosableWindow import ClosableWindow

def findGuiElement(t, contents):
    result = None
    if contents:
        if isinstance(contents, _Group):
            for element in contents.elements:
                result = findGuiElement(t, element)
                if result:
                    return result

        elif isinstance(contents, Window):
            result = findGuiElement(t, contents.windowRoot)
        elif isinstance(contents, t):
            result = contents
    return result


class ScrolledWindow(ClosableWindow):

    def __init__(self, name=None, holder=None, scrollIncrement=1, delayBetweenIncrements=0, autoHideScrollButtons=False, **kwds):
        scrolledFrame = findGuiElement(ScrolledFrame, kwds.get('contents', None))
        self.setScrolledFrame(scrolledFrame)
        if scrolledFrame:
            scrolledFrame.setHasChangedCallback(self.__updateButtons)
        if self.scrolledFrame:
            self.verticalRange = self.scrolledFrame.verticalScroll['range']
            if autoHideScrollButtons:
                needsScroll = self.scrolledFrame['canvasSize'][3] - self.scrolledFrame['frameSize'][3]
                if not needsScroll:
                    kwds.pop('scrollDownButton', None)
                    kwds.pop('scrollUpButton', None)
                    kwds.pop('scrollEndButton', None)
        else:
            self.verticalRange = (0, 0)
        ClosableWindow.__init__(self, name=name, holder=holder, **kwds)
        self.__scrollIncrement = scrollIncrement
        self.__delayBetweenIncrements = delayBetweenIncrements
        self.__updateButtons()
        self.__scrollInterval = None
        self.scrolledHandler = None
        if name and holder:
            self.scrolledHandler = getattr(holder, name + 'ScrolledHandler', None)
        return

    def destroy(self):
        self.__destroyInterval()
        if self.scrolledFrame is not None:
            self.scrolledFrame = None
        self.scrolledHandler = None
        ClosableWindow.destroy(self)
        return

    def update(self, scrollToBottom=False):
        if self.scrolledFrame:
            self.verticalRange = self.scrolledFrame.verticalScroll['range']
            if scrollToBottom:
                self.scrolledFrame.verticalScroll['value'] = self.verticalRange[0]
        else:
            self.verticalRange = (0, 0)
        self.__updateButtons()
        return

    def __updateButtons(self):
        if self.scrolledFrame:
            if self.verticalRange == (0, 0):
                self.__enableButton(self.scrollDownButton, False)
                self.__enableButton(self.scrollUpButton, False)
                self.__enableButton(self.scrollEndButton, False)
            else:
                value = self.scrolledFrame.verticalScroll['value']
                self.__enableButton(self.scrollDownButton, not value >= self.verticalRange[0])
                self.__enableButton(self.scrollUpButton, not value <= self.verticalRange[1])
                self.__enableButton(self.scrollEndButton, not value >= self.verticalRange[0])
        else:
            self.__enableButton(self.scrollDownButton, False)
            self.__enableButton(self.scrollUpButton, False)
            self.__enableButton(self.scrollEndButton, False)
        return

    def __enableButton(self, button, enable):
        if button is not None:
            if enable:
                button['state'] = DGG.NORMAL
            else:
                button['state'] = DGG.DISABLED
        return

    def setScrolledFrame(self, frame):
        self.scrolledFrame = frame
        return

    def setScrollValue(self, value):
        if self.scrolledFrame:
            if not self.scrolledFrame.isEmpty():
                self.scrolledFrame.verticalScroll['value'] = value
            elif self.__scrollInterval:
                scrollInterval = self.__scrollInterval
                self.__scrollInterval = None
                scrollInterval.finish()
        if self.scrolledHandler:
            self.scrolledHandler(value)
        return

    def __setScrollValueInterval(self, value):
        if self.__scrollInterval is not None:
            self.setScrollValue(value)
        return

    def __incrementScrollValue(self, fromVal, toVal):
        if self.scrolledFrame:
            if toVal > fromVal:
                increment = self.__scrollIncrement
            else:
                increment = -self.__scrollIncrement
            self.setScrollValue(self.scrolledFrame.verticalScroll['value'] + increment)
        return

    def __destroyInterval(self):
        if self.__scrollInterval:
            interval = self.__scrollInterval
            self.__scrollInterval = None
            interval.finish()
            self.__updateButtons()
        return

    def __startInterval(self, fromVal, toVal):
        if self.scrolledFrame:
            self.__destroyInterval()
            if self.__delayBetweenIncrements:
                self.__scrollInterval = Sequence(Func(self.__incrementScrollValue, fromVal, toVal), Wait(self.__delayBetweenIncrements))
                self.__scrollInterval.loop()
            else:
                duration = abs(toVal - fromVal) / self.__scrollIncrement
                self.__scrollInterval = LerpFunc(self.__setScrollValueInterval, fromData=fromVal, toData=toVal, duration=duration, blendType='noBlend', extraArgs=[], name=None)
                self.__scrollInterval.start()
        return

    def scrollDownButtonPressHandler(self, mouseWatcher):
        if self.scrolledFrame:
            self.__startInterval(self.scrolledFrame.verticalScroll['value'], self.verticalRange[0])
        return

    def scrollDownButtonReleaseHandler(self, mouseWatcher):
        self.__destroyInterval()
        return

    def scrollUpButtonPressHandler(self, mouseWatcher):
        if self.scrolledFrame:
            self.__startInterval(self.scrolledFrame.verticalScroll['value'], self.verticalRange[1])
        return

    def scrollUpButtonReleaseHandler(self, mouseWatcher):
        self.__destroyInterval()
        return

    def scrollEndButtonClickHandler(self):
        if self.scrolledFrame:
            self.scrolledFrame.verticalScroll['value'] = self.verticalRange[0]
        self.__updateButtons()
        return


# return  # was bare module-level return

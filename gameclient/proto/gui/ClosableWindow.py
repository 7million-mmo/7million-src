# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\ClosableWindow.pyo
# Compiled at: 2009-12-01 03:22:47
from panda3d.core import Vec3
from proto.gui.Window import Window

class ClosableWindow(Window):

    def __init__(self, resizeHandler=None, **kwds):
        self.resizeHandler = resizeHandler
        self.closeCallBack = kwds.pop('closeCallBack', None)
        Window.__init__(self, **kwds)
        return

    def destroy(self):
        self.resizeHandler = None
        self.closeCallback = None
        Window.destroy(self)
        return

    def closeButtonClickHandler(self):
        if callable(self.closeCallBack):
            self.closeCallBack(self)
        self.frame.stash()
        if self.resizeHandler:
            self.resizeHandler(self)
        return

    def getDimensions(self):
        if self.frame.isStashed() or self.frame.isHidden():
            return Vec3(0, 0, 0)
        else:
            return Window.getDimensions(self)
        return

    def setResizeHandler(self, resizeHandler):
        self.resizeHandler = resizeHandler
        return

    def close(self):
        self.closeButtonClickHandler()
        return

    def __changeVisibility(self, func):
        func()
        if self.resizeHandler:
            self.resizeHandler(self)
        return

    def stash(self):
        if not self.frame.isStashed():
            self.__changeVisibility(self.frame.stash)
        return

    def unstash(self):
        if self.frame.isStashed():
            self.__changeVisibility(self.frame.unstash)
        return

    def show(self):
        if self.frame.isHidden():
            self.__changeVisibility(self.frame.show)
        return

    def hide(self):
        if not self.frame.isHidden():
            self.__changeVisibility(self.frame.hide)
        return

    def isHidden(self):
        return self.frame.isHidden()

    def isStashed(self):
        return self.frame.isStashed()


# return  # was bare module-level return

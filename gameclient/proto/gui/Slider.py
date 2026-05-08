# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\Slider.pyo
# Compiled at: 2009-12-01 03:22:47
from panda3d.core import Vec4, Vec3, Vec2
from direct.gui.DirectGui import DirectSlider
import direct.gui.DirectGuiGlobals as DGG
from proto.gui.GuiElement import GuiElement

class Slider(DirectSlider, GuiElement):

    def __init__(self, name=None, parent=None, holder=None, **kwds):
        self.__oldValue = kwds.pop('default', None)
        GuiElement.__init__(self, name, kwds)
        DirectSlider.__init__(self, parent, **kwds)
        self.initialiseoptions(Slider)
        self.__commandHandler = None
        if self.__oldValue is not None:
            self['value'] = self.__oldValue
        if name and holder:
            handler = getattr(holder, name + 'ChangedHandler', None)
            if handler:
                self.__commandHandler = handler
                self['command'] = self.__changedHandler
            handler = getattr(holder, name + 'ReleaseHandler', None)
            if handler:
                self.thumb.bind(DGG.B1RELEASE, handler)
        if 'frameSize' not in kwds:
            dimension = self.getDimensions()
            self['frameSize'] = (0, dimension[0], dimension[2], 0)
        return

    def destroy(self):
        self.__commandHandler = None
        self._destroy(DirectSlider)
        return

    def __changedHandler(self):
        value = self['value']
        if value != self.__oldValue:
            self.__oldValue = value
            if self.__commandHandler:
                self.__commandHandler(value)
        return

    def getDimensions(self):
        if self.isHidden():
            return Vec3(0, 0, 0)
        else:
            return GuiElement.getDimensions(self)
        return


# return  # was bare module-level return

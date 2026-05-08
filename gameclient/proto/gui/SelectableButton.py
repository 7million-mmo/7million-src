# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\SelectableButton.pyo
# Compiled at: 2009-12-01 03:22:47
from panda3d.core import Vec3
from proto.gui.Button import Button

class SelectableButton(Button):

    def __init__(self, geom=None, selected_geom=None, name=None, **kwds):
        Button.__init__(self, name=name, geom=geom, **kwds)
        self.initialiseoptions(SelectableButton)
        self.__activeGeom = geom
        self.__selectedGeom = selected_geom
        return

    def select(self, doSelect):
        if doSelect:
            self['geom'] = self.__selectedGeom
            self.disable()
        else:
            self['geom'] = self.__activeGeom
            self.enable()
        return


# return  # was bare module-level return

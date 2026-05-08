# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\Spacer.pyo
# Compiled at: 2009-12-01 03:22:47
from panda3d.core import Vec3
from proto.gui.GuiElement import GuiElement

class Spacer(GuiElement):

    def __init__(self, dimensions):
        GuiElement.__init__(self)
        self.setDimensions(dimensions)
        return

    def setDimensions(self, dimensions):
        self.dimensions = dimensions
        return

    def getDimensions(self):
        return self.dimensions

    def enable(self):
        return

    def disable(self):
        return

    def isEnabled(self):
        return True

    def hide(self):
        return

    def show(self):
        return

    def stash(self):
        return

    def unstash(self):
        return


# return  # was bare module-level return

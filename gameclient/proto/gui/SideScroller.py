# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\SideScroller.pyo
# Compiled at: 2009-12-01 03:22:47
from panda3d.core import Vec3, Vec4, NodePath
import direct.gui.DirectGuiGlobals as DGG
from proto.gui.Frame import Frame
from proto.gui.Label import Label
from proto.gui.Button import Button
from proto.gui.utilities import extractParams

class SideScroller(Frame):

    def __init__(self, holder=None, **kwds):
        buttonLeft_kwds = extractParams(kwds, 'buttonLeft_')
        buttonRight_kwds = extractParams(kwds, 'buttonRight_')
        Frame.__init__(self, **kwds)
        self.initialiseoptions(SideScroller)
        self.leftButton = Button(relief=None, holder=holder, parent=self, **buttonLeft_kwds)
        self.rightButton = Button(relief=None, holder=holder, parent=self, **buttonRight_kwds)
        return

    def enable(self):
        for element in [self, self.leftButton, self.rightButton]:
            element['state'] = DGG.NORMAL

        return

    def disable(self):
        for element in [self, self.leftButton, self.rightButton]:
            element['state'] = DGG.DISABLED

        return

    def getDimensions(self):
        if self.isHidden():
            return Vec3(0, 0, 0)
        else:
            return Frame.getDimensions(self)
        return


# return  # was bare module-level return

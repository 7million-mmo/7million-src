# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\PortraitChatWidget.pyo
# Compiled at: 2009-12-01 03:22:30
import direct.gui.DirectGuiGlobals as DGG
from panda3d.core import Vec3
from proto.gui.Window import Window
from proto.gui.Label import Label
from proto.gui.Frame import Frame
from proto.gui.HorizontalGroup import HorizontalGroup
from proto.gui.utilities import extractParams

class PortraitChatWidget(Window):

    def __init__(self, portrait, minimalWidth=0, **kwds):
        group_kwds = extractParams(kwds, 'group_')
        label_kwds = extractParams(kwds, 'label_')
        if portrait is None:
            portrait = Frame(relief=None, frameSize=(0, 64, 64, 0), suppressMouse=1, state=0)
        self.label = Label(**label_kwds)
        self.hg = HorizontalGroup(contents=[portrait, self.label], **group_kwds)
        self.hg.setMinimalDimensions(Vec3(minimalWidth, 0, 0))
        Window.__init__(self, contents=self.hg, **kwds)
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\HorizontalGroup.pyo
# Compiled at: 2009-12-01 03:22:47
from panda3d.core import Vec3
from proto.gui.Group import _Group

class HorizontalGroup(_Group):
    ATop = 0
    ABottom = 1
    ACenter = 2
    ALeft = 3
    ARight = 4
    AHorizontalCenter = 5
    Alignment = {ATop: (Vec3(0, 0, 0)), ABottom: (Vec3(0, 0, 1)), ACenter: (Vec3(0, 0, 0.5)), ALeft: (Vec3(0, 0, 0)), ARight: (Vec3(1, 0, 0)), AHorizontalCenter: (Vec3(0.5, 0, 0))}

    def __init__(self, border, spacing, contents=[], name=None, parent=None, pos=Vec3(0, 0, 0), sortOrder=0, align=ATop, elementAlignments=None, minimalDimensions=Vec3(0, 0, 0), maximalDimensions=None):
        self.directionVector = Vec3(1, 0, 0)
        self.setAlign(align)
        _Group.__init__(self, name, border, spacing, contents, parent, pos, sortOrder, elementAlignments, minimalDimensions, maximalDimensions)
        return


# return  # was bare module-level return

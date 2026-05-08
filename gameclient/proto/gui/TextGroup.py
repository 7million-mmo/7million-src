# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\TextGroup.pyo
# Compiled at: 2009-12-01 03:22:47
import logging
from panda3d.core import Vec3, Vec4
from proto.gui.VerticalGroup import VerticalGroup
from proto.gui.Label import Label

class TextGroup(VerticalGroup):

    def __init__(self, border, spacing, maxEntries=0, pos=Vec3(0, 0, 0), name=None, parent=None, contents=[], **kwds):
        if contents:
            logging.warning('Got contents for a TextGroup - ignoring.')
        VerticalGroup.__init__(self, border, spacing, pos=pos, name=name, parent=parent, contents=[])
        self.kwds = kwds
        self.text_fg = kwds.pop('text_fg', Vec4(1, 1, 1, 1))
        self.maxEntries = maxEntries
        return

    def appendText(self, text, color=None):
        if not color:
            color = self.text_fg
        label = Label(text=text, text_fg=color, **self.kwds)
        self.elements.append(label)
        if self.maxEntries:
            l = len(self.elements)
            if l > self.maxEntries:
                dropOutCount = l - self.maxEntries
                for i in range(dropOutCount):
                    self.elements[i].destroy()

                self.elements = self.elements[dropOutCount:]
        self.update()
        return


# return  # was bare module-level return

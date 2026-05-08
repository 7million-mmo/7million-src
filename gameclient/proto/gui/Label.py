# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\Label.pyo
# Compiled at: 2009-12-01 03:22:47
from direct.gui.DirectGui import DirectLabel
from panda3d.core import Vec3, TextNode
from proto.gui.GuiElement import GuiElement

class Label(DirectLabel, GuiElement):

    def __init__(self, parent=None, name=None, **kwds):
        GuiElement.__init__(self, name, kwds)
        pos = kwds.pop('pos', None)
        useMultilineCentering = kwds.pop('useMultilineCentering', False)
        DirectLabel.__init__(self, parent, **kwds)
        self.initialiseoptions(Label)
        if pos is not None:
            self.setPos(pos)
        if useMultilineCentering == True and kwds.get('text_align') == TextNode.ACenter and kwds.get('text_pos') is None:
            dim = self.getDimensions()
            self['text_pos'] = (dim[0] / 2.0, 0)
        return

    def destroy(self):
        self._destroy(DirectLabel)
        return

    def setPos(self, pos):
        if isinstance(pos, tuple):
            pos = Vec3(*pos)
        if self['text']:
            DirectLabel.setPos(self, pos + Vec3(0, 0, abs(self['text_scale'][1])))
        else:
            DirectLabel.setPos(self, pos)
        return

    def getDimensions(self):
        dim = GuiElement.getDimensions(self)
        if self['text'] and self.getTextFont():
            lineHeight = self.getTextFont().getLineHeight()
            textScale = self.getTextScale()
            if textScale > 0:
                lineHeight *= textScale
            if dim[2] < lineHeight:
                dim = Vec3(dim[0], dim[1], lineHeight)
        return dim


# return  # was bare module-level return

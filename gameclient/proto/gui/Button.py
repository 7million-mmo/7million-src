# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\Button.pyo
# Compiled at: 2009-12-01 03:22:47
from math import ceil
from panda3d.core import Vec4, Vec3, Vec2
from direct.gui.DirectGui import DirectButton
import direct.gui.DirectGuiGlobals as DGG
from proto.gui.GuiElement import GuiElement

class Button(DirectButton, GuiElement):

    def __init__(self, name=None, parent=None, holder=None, **kwds):
        geomFitToText = kwds.pop('geomFitToText', False)
        text_offset = kwds.pop('text_offset', (0, 0))
        text_pos = kwds.get('text_pos', None)
        text_scale = kwds.get('text_scale', None)
        self.text_fgNoMO = kwds.get('text_fg', None)
        text_fgMO = kwds.pop('text_fgMO', None)
        ignoreGeomSize = kwds.pop('ignoreGeomSize', False)
        GuiElement.__init__(self, name, kwds)
        DirectButton.__init__(self, parent, **kwds)
        self.initialiseoptions(Button)
        self.text_fgMO = text_fgMO
        if text_pos is None and text_scale is not None:
            dimensions = GuiElement.getDimensions(self)
            self['text_pos'] = Vec2(dimensions[0] / 2.0, dimensions[2] / 2.0 - text_scale[1] * 0.65 / 2.0)
        if geomFitToText:
            dimensions = GuiElement.getDimensions(self)
            frameDimension = self.getFrameDimension()
            if frameDimension[0] > dimensions[0]:
                scaleX = ceil(frameDimension[0] + text_offset[0] * 2) / dimensions[0]
            else:
                scaleX = 1
            if frameDimension[2] > dimensions[2]:
                scaleY = ceil(frameDimension[2] + text_offset[1] * 2) / dimensions[2]
            else:
                scaleY = 1
            if scaleX > 1 or scaleY > 1:
                origTextScale = self['text_scale']
                origScale = self.getScale()
                self['text_scale'] = (origTextScale[0] / scaleX, origTextScale[1] / scaleY)
                self.setScale(Vec3(origScale[0] * scaleX, origScale[1], origScale[2] * scaleY))
        if name and holder:
            handler = getattr(holder, name + 'ClickHandler', None)
            if handler:
                self['command'] = handler
            handler = getattr(holder, name + 'PressHandler', None)
            if handler:
                self.bind(DGG.B1PRESS, handler)
            handler = getattr(holder, name + 'ReleaseHandler', None)
            if handler:
                self.bind(DGG.B1RELEASE, handler)
        self.placeTooltipAtPivot = False
        if 'frameSize' not in kwds:
            if not self['geom'] or ignoreGeomSize:
                dimension = self.getFrameDimension()
            else:
                dimension = self.getDimensions()
            self['frameSize'] = (0, dimension[0], dimension[2], 0)
        if text_fgMO or self.wantsTooltip():
            self.bind(DGG.WITHIN, self.within)
            self.bind(DGG.WITHOUT, self.without)
            if self.wantsTooltip():
                self.prepareTooltip()
        return

    def destroy(self):
        self._destroy(DirectButton)
        return

    def getDimensions(self):
        if self.isHidden():
            return Vec3(0, 0, 0)
        else:
            return GuiElement.getDimensions(self)
        return

    def showTooltip(self):
        if self.placeTooltipAtPivot:
            if self.tooltip and self.shouldTooltipBeShown():
                self.tooltip.unstash()
        else:
            GuiElement.showTooltip(self)
        return

    def within(self, mouseWatcher):
        GuiElement.within(self, mouseWatcher)
        if self.text_fgMO:
            self['text_fg'] = self.text_fgMO
        return

    def without(self, mouseWatcher):
        GuiElement.without(self, mouseWatcher)
        if self.text_fgMO:
            self['text_fg'] = self.text_fgNoMO
        return


# return  # was bare module-level return

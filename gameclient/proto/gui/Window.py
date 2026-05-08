# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\Window.pyo
# Compiled at: 2009-12-01 03:22:47
from math import ceil
from panda3d.core import Vec3
from proto.gui.Spacer import Spacer
from proto.gui.HorizontalGroup import HorizontalGroup
from proto.gui.VerticalGroup import VerticalGroup
from proto.gui.Button import Button
from proto.gui.Frame import Frame
from proto.gui.OrderedGeom import OrderedGeom
from proto.gui.Graphics2D import textureFrame
from proto.gui.GuiElement import GuiElement
from proto.gui.utilities import extractParams, mergeDictionaries, addDefaultParam

class Window(GuiElement):

    def __init__(self, name=None, templateBorder=None, templateFill=None, seperateFill=False, border=(9, 9), closeButton=None, closeButtonHolder=None, closeButtonReserveSpace=True, decoration=None, decorationPos=(0, 0), scrollDownButton=None, scrollUpButton=None, scrollEndButton=None, contents=Spacer(Vec3(0, 0, 0)), intervals=[], **kwds):
        GuiElement.__init__(self, name)
        self.templateBorder = templateBorder
        self.templateFill = templateFill
        self.closeButton = None
        self.scrollDownButton = None
        self.scrollUpButton = None
        self.scrollEndButton = None
        self.decoration = None
        self.seperateFill = seperateFill
        self.decorationPos = decorationPos
        self.setIntervals(intervals)
        self.closeButton = self.__createButton(closeButton, 'closeButton', closeButtonHolder)
        self.scrollDownButton = self.__createButton(scrollDownButton, 'scrollDownButton')
        self.scrollUpButton = self.__createButton(scrollUpButton, 'scrollUpButton')
        self.scrollEndButton = self.__createButton(scrollEndButton, 'scrollEndButton')
        contents = [
         contents]
        if self.closeButton and closeButtonReserveSpace:
            contents.insert(0, self.closeButton)
        hg = HorizontalGroup(0, 1)
        if self.scrollDownButton:
            hg.addElement(self.scrollDownButton)
        if self.scrollUpButton:
            hg.addElement(self.scrollUpButton)
        if self.scrollEndButton:
            hg.addElement(self.scrollEndButton)
        if len(hg.elements) > 0:
            contents.append(hg)
        minimalDimensions = kwds.pop('minimalDimensions', None)
        self.windowRoot = VerticalGroup(border[1], 0, [item for item in contents], minimalDimensions=minimalDimensions)
        self.dimensions = self.windowRoot.getDimensions()
        if seperateFill == False:
            relief = kwds.pop('relief', None)
            self.frame = Frame(templateBorder=self.templateBorder, templateFill=self.templateFill, frameSize=(
             0, self.dimensions[0], self.dimensions[2], 0), relief=relief, **kwds)
            self.fill = self.frame
        else:
            frame_kwds = extractParams(kwds, 'frame_')
            fill_kwds = extractParams(kwds, 'fill_')
            frame_kwds = mergeDictionaries(frame_kwds, kwds)
            self.frame = Frame(templateBorder=self.templateBorder, templateFill=None, frameSize=(
             0, self.dimensions[0], self.dimensions[2], 0), relief=None, **frame_kwds)
            fill_kwds = mergeDictionaries(fill_kwds, kwds)
            fill_kwds['templateBorder'] = fill_kwds.get('templateBorder', None)
            self.fill = Frame(templateFill=self.templateFill, frameSize=(
             0, self.dimensions[0], self.dimensions[2], 0), relief=None, **fill_kwds)
            self.fill.reparentTo(self.frame)
        if len(hg.elements) > 0:
            self.windowRoot.setElementAlignments([VerticalGroup.ALeft] * (len(self.windowRoot.elements) - 1) + [VerticalGroup.ARight])
        self.windowRoot.reparentTo(self.frame)
        if self.closeButton:
            if closeButtonReserveSpace == False:
                self.closeButton.reparentTo(self.frame)
            self.closeButton.setPos(Vec3(self.dimensions[0] - self.closeButton.getDimensions()[0] - border[0], 0, border[1]))
        if decoration is not None:
            self.decoration = textureFrame(decoration, pos=self.decorationPos, parent=self.frame)
        return

    def destroy(self):
        for interval in self.intervals:
            interval.finish()

        self.intervals = []
        if self.windowRoot is not None:
            self.windowRoot.destroy()
            self.windowRoot = None
        if self.fill is not self.frame and self.fill is not None:
            self.fill.destroy()
            self.fill = None
        if self.frame is not None:
            self.frame.destroy()
            self.frame = None
        self.decoration = None
        self.closeButton = None
        self.scrollDownButton = None
        self.scrollUpButton = None
        self.scrollEndButton = None
        return

    def hide(self):
        self.frame.hide()
        return

    def show(self):
        self.frame.show()
        return

    def stash(self):
        self.frame.stash()
        return

    def unstash(self):
        self.frame.unstash()
        return

    def enable(self):
        self.windowRoot.enable()
        return

    def disable(self):
        self.windowRoot.disable()
        return

    def isEnabled(self):
        return self.windowRoot.isEnabled()

    def update(self):
        self.windowRoot.update()
        return

    def getElements(self):
        return self.windowRoot.getElements()

    def getDimensions(self):
        return self.frame.getDimensions()

    def setPos(self, pos):
        self.frame.setPos(Vec3(ceil(pos[0]), ceil(pos[1]), ceil(pos[2])))
        return

    def setBin(self, binName, binarg):
        self.frame.setBin(binName, binarg)
        return

    def setIntervals(self, intervals):
        self.intervals = list(intervals)
        return

    def reparentTo(self, parent, order=0):
        self.frame.reparentTo(parent, order)
        return

    def __createButton(self, buttonInput, name, holder=None):
        if holder is None:
            holder = self
        geom = None
        button = None
        if type(buttonInput) == str:
            geom = OrderedGeom(buttonInput, {'Pressed': 1, 'MO': 2, 'Disabled': 3}).geom
        elif type(buttonInput) == tuple:
            geom = buttonInput
        if geom:
            button = Button(geom=geom, relief=None, name=name, holder=holder, pressEffect=0)
        return button


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\ScrolledFrame.pyo
# Compiled at: 2009-12-01 03:22:47
from panda3d.core import Vec3, Vec2
from direct.gui.DirectGui import DirectScrolledFrame
from direct.interval.IntervalGlobal import Func
import direct.gui.DirectGuiGlobals as DGG
from proto.gui.GuiElement import GuiElement

class ScrolledFrame(DirectScrolledFrame, GuiElement):

    def __init__(self, size=None, contents=None, **kwds):
        kwds['manageScrollBars'] = 0
        kwds['autoHideScrollBars'] = 0
        kwds['scrollBarWidth'] = 0
        kwds['verticalScroll_relief'] = None
        kwds['horizontalScroll_relief'] = None
        kwds['verticalScroll_incButton_relief'] = None
        kwds['verticalScroll_decButton_relief'] = None
        kwds['verticalScroll_thumb_relief'] = None
        kwds['horizontalScroll_incButton_relief'] = None
        kwds['horizontalScroll_decButton_relief'] = None
        kwds['horizontalScroll_thumb_relief'] = None
        if size is not None:
            kwds['frameSize'] = (
             0, size[0], 0, size[1])
        if contents is not None:
            contentDims = contents.getDimensions()
            kwds['canvasSize'] = self.__calcCanvasSize(contentDims, kwds['frameSize'])
        DirectScrolledFrame.__init__(self, **kwds)
        self.initialiseoptions(ScrolledFrame)
        GuiElement.__init__(self)
        if contents is not None:
            contents.reparentTo(self.canvas)
            rangeVector = contents.getDimensions() - self.getDimensions()
            self.__updateRanges(rangeVector)
        self.bind(DGG.B1PRESS, self.__pressCallback)
        self.bind(DGG.B1RELEASE, self.__releaseCallback)
        self.mouseDragInterval = Func(self.__updateMouseDrag)
        self.oldMousePos = None
        self.enableHorizontalDragging = False
        self.enableVerticalDragging = False
        self.hasChangedCallback = None
        return

    def destroy(self):
        self._destroy(DirectScrolledFrame)
        interval = self.mouseDragInterval
        self.hasChangedCallback = None
        self.mouseDragInterval = None
        if interval is not None:
            interval.finish()
        return

    def enableDragging(self, horizontal, vertical):
        self.enableHorizontalDragging = horizontal
        self.enableVerticalDragging = vertical
        return

    def setHasChangedCallback(self, hasChangedCallback):
        self.hasChangedCallback = hasChangedCallback
        return

    def __getMousePos(self):
        if base.mouseWatcherNode and base.mouseWatcherNode.hasMouse():
            mouseX = base.mouseWatcherNode.getMouseX()
            mouseY = base.mouseWatcherNode.getMouseY()
            mousePos = self.getRelativePoint(render2d, Vec3(mouseX, 0, mouseY))
            return Vec2(mousePos[0], mousePos[2])
        return

    def __pressCallback(self, mouseparams):
        if self.mouseDragInterval:
            self.oldMousePos = self.__getMousePos()
            self.mouseDragInterval.loop()
        return

    def __releaseCallback(self, mouseparams):
        if self.mouseDragInterval:
            self.mouseDragInterval.finish()
        return

    def __updateMouseDrag(self):
        if self.mouseDragInterval:
            hasChanged = False
            newMousePos = self.__getMousePos()
            if newMousePos:
                delta = newMousePos - self.oldMousePos
                if self.enableHorizontalDragging and self.horizontalScroll['range'] > 0:
                    newVal = self.horizontalScroll['value'] - delta[0]
                    if newVal < 0:
                        newVal = 0
                    elif newVal > self.horizontalScroll['range']:
                        newVal = self.horizontalScroll['range']
                    hasChanged = hasChanged or self.horizontalScroll['value'] != newVal
                    self.horizontalScroll['value'] = newVal
                if self.enableVerticalDragging and self.verticalScroll['range'] > 0:
                    newVal = self.verticalScroll['value'] - delta[1]
                    if newVal < 0:
                        newVal = 0
                    elif newVal > self.verticalScroll['range']:
                        newVal = self.verticalScroll['range']
                    hasChanged = hasChanged or self.verticalScroll['value'] != newVal
                    self.verticalScroll['value'] = newVal
                self.oldMousePos = newMousePos
                if hasChanged and self.hasChangedCallback:
                    self.hasChangedCallback()
        return

    def __updateRanges(self, rangeVector):
        if rangeVector[0] > 0:
            self.horizontalScroll['range'] = (
             0, rangeVector[0])
            self.horizontalScroll['value'] = 0
        if rangeVector[2] > 0:
            self.verticalScroll['range'] = (
             rangeVector[2], 0)
            self.verticalScroll['value'] = 0
        return

    def __calcCanvasSize(self, canvasDimensions, frameSize):
        canvasSize = (
         0, canvasDimensions[0], 0, canvasDimensions[2])
        return tuple([cs for (cs, fs) in zip(list(canvasSize), list(frameSize))])

    def updateCanvasSize(self, canvasDimensions):
        frameSize = self['frameSize']
        self['canvasSize'] = self.__calcCanvasSize(canvasDimensions, frameSize)
        rangeVector = canvasDimensions - self.getDimensions()
        self.__updateRanges(rangeVector)
        return

    def getDimensions(self):
        return Vec3(self.getWidth(), 0, self.getHeight())


# return  # was bare module-level return

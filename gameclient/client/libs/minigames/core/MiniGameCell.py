# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\MiniGameCell.pyo
# Compiled at: 2009-12-01 03:22:38
import logging, random
from direct.gui.DirectGui import *
import direct.gui.DirectGuiGlobals as DGG
from panda3d.core import Vec3, Vec4, MouseButton, TextNode, PlaneNode, Plane, ClipPlaneAttrib, NodePath
from proto.gui.OrderedGeom import OrderedGeom
from direct.interval.IntervalGlobal import *

class MiniGameCell(DirectFrame):

    @staticmethod
    def prepareAnimState(geom, parent, loop=False, withRandomStart=False):
        squNodePath = geom.copyTo(parent)
        squNode = squNodePath.node()
        startFrame = 0
        if withRandomStart:
            startFrame = random.random() * squNode.getNumFrames()
            squNode.pose(startFrame)
        duration = squNode.getNumFrames() / squNode.getFrameRate()
        if loop:
            squNode.loop(not withRandomStart)
        else:
            squNode.play()
        squNodePath.showThrough()
        return (squNodePath, duration)

    def __init__(self, geom, stoneType, cellIndex, position, parentNode, clickCallback=None, releaseCallback=None, rightClickCallback=None, withinCallback=None, withoutCallback=None, **kwds):
        numStates = 1
        if geom:
            numStates = len(geom)
        suppressMouse = kwds.pop('suppressMouse', 0)
        state = kwds.pop('state', DGG.NORMAL)
        DirectFrame.__init__(self, pos=position, relief=None, parent=parentNode, geom=geom, numStates=numStates, suppressMouse=suppressMouse, state=state, **kwds)
        self.initialiseoptions(MiniGameCell)
        self.position = position
        self.cellIndex = cellIndex
        self.stoneType = stoneType
        self.geom = geom
        if clickCallback:
            self.bind(DGG.B1PRESS, clickCallback, [self])
        if releaseCallback:
            self.bind(DGG.B1RELEASE, releaseCallback, [self])
        if rightClickCallback:
            self.bind(DGG.B3PRESS, rightClickCallback, [self])
        if withinCallback:
            self.bind(DGG.WITHIN, withinCallback, [self])
        if withoutCallback:
            self.bind(DGG.WITHOUT, withoutCallback, [self])
        return

    def unbindHandlers(self):
        self.unbind(DGG.B1PRESS)
        self.unbind(DGG.B3PRESS)
        self.unbind(DGG.WITHIN)
        self.unbind(DGG.WITHOUT)
        return

    def destroy(self):
        DirectFrame.destroy(self)
        self.geom = None
        return

    def select(self, geom):
        nodepath = geom.instanceTo(self)
        nodepath.setBin('gui-popup', 1)
        return

    def setScale(self, value):
        if hasattr(self, 'guiItem'):
            DirectFrame.setScale(self, value)
        return

    def setColorScaleOff(self):
        if hasattr(self, 'guiItem'):
            DirectFrame.setColorScaleOff(self)
        return

    def unselect(self):
        if hasattr(self, 'guiItem'):
            for i in range(self.getNumChildren()):
                self.getChild(0).removeNode()

        return

    def __isStateValid(self, state):
        return self.geom and len(self.geom) > state

    def setCellState(self, state):
        if self.__isStateValid(state):
            self.guiItem.setState(state)
            return self.geom[state]
        return

    def switchToAnimState(self, state, loop=False, hide=True, withRandomStart=False):
        if self.__isStateValid(state):
            (squNodePath, duration) = MiniGameCell.prepareAnimState(self.geom[state], self, loop, withRandomStart)
            if hide:
                self.hide()
            self.reparentTo(self.getParent(), 10)
            return (squNodePath, duration)
        else:
            return (None, 0)
        return

    def getCellState(self):
        ret = None
        if self.geom:
            ret = self.guiItem.getState()
        return ret

    def highlight(self, on):
        if on:
            self.setCellState(1)
        else:
            self.setCellState(0)
        return

    def isHighlighted(self):
        return self.guiItem.getState() == 1

    def changeType(self, newType, newGeom):
        self.stoneType = newType
        self.geom = newGeom
        self['geom'] = newGeom
        return

    def disableButton(self):
        self['state'] = DGG.DISABLED
        return

    def enableButton(self):
        self['state'] = DGG.NORMAL
        return

    def shrink(self, duration):
        return LerpScaleInterval(self, duration, 0)

    def crumble(self, duration):
        self.disableButton()
        if len(self.geom) > 2:
            self.guiItem.setState(2)
            crumbleGeom = self.geom[2].node()
            crumbleCount = crumbleGeom.getNumChildren()
            frameDuration = float(duration) / (crumbleCount + 1)
            crumbleDuration = frameDuration * float(crumbleCount)
            frameRate = float(crumbleCount) / crumbleDuration
            crumbleGeom.setFrameRate(frameRate)
            crumbleGeom.play()
            return Sequence(Wait(crumbleDuration), self.shrink(frameDuration), Func(self.destroy))
        else:
            return Func(self.destroy)
        return

    def isSpecialCell(self):
        return False


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gameobjects\GameObjectTooltipDisplay.pyo
# Compiled at: 2009-12-01 03:22:34
import logging
from panda3d.core import Vec3
from direct.interval.IntervalGlobal import Sequence, Func
from proto.framework.Singleton import Singleton
from proto.framework.Service import Service, handle
from proto.framework.Runnable import Runnable
from proto.framework.Configurable import Configurable
from proto.gui.Frame import Frame
from client.libs.gui.gamegui.TooltipFactory import TooltipFactory
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName
import client.libs.globalObjects as globalObjects

class GameObjectTooltipDisplay(Runnable, Service, Singleton, Configurable):

    def __init__(self, tooltipFactory, configPath):
        Singleton.__init__(self)
        Service.__init__(self, 'GameObjectToolbarDisplay')
        self.ttFactory = tooltipFactory
        self.currentObject = None
        Service.activate(self)
        self.loadFadeOutIntervalData({})
        self.offsetToMouse = Vec3(0, 0, 0)
        self.__fadeOut = None
        self.__tooltip = None
        Configurable.__init__(self, configPath)
        self.initialize()
        Runnable.__init__(self)
        Runnable.deactivate(self)
        return

    def destroy(self):
        self.__destroyTooltip()
        Runnable.deactivate(self)
        Service.destroy(self)
        return

    def __destroyTooltip(self):
        self.__destroyFadeout()
        if self.__tooltip:
            self.__tooltip.destroy()
            self.__tooltip = None
        return

    def __destroyFadeout(self):
        if self.__fadeOut:
            fadeout = self.__fadeOut
            self.__fadeOut = None
            fadeout.finish()
        return

    def deactivate(self):
        Runnable.deactivate(self)
        Service.deactivate(self)
        return

    def activate(self):
        Runnable.activate(self)
        Service.activate(self)
        return

    @handle('pickerMouseEnter')
    def mouseEnter(self, object, hitPosition):
        if hasattr(object, 'getTooltipText'):
            self.currentObject = object
            self.updateTooltip()
        return

    @handle('pickerMouseLeave')
    def mouseLeave(self, object, hitPosition):
        if self.currentObject is not None and self.currentObject.tooltipAtMousePos:
            self.__destroyTooltip()
        self.currentObject = None
        self.fadeoutTooltip()
        if Runnable.isActivated(self):
            Runnable.deactivate(self)
        return

    def fadeoutTooltip(self):
        if self.__tooltip is not None and not self.isFadingOut():
            self.__fadeOut = Sequence(self.fadeOutInterval.interval(self.__tooltip), Func(self.__destroyTooltip))
            self.__fadeOut.start()
        return

    @handle('startLoading')
    def handleStartLoading(self):
        self.__destroyTooltip()
        return

    @handle('pickerTooltipUpdate')
    def updateTooltip(self):
        self.__destroyTooltip()
        if self.currentObject is not None:
            if not self.currentObject.isEmpty():
                self.__tooltip = self.ttFactory.createTooltip(self.currentObject)
                self.__tooltip.reparentTo(globalObjects.getTopLeft4by3())
                if self.currentObject.tooltipAtMousePos:
                    tooltipPos = TooltipFactory.Moving
                    position = self.__getMousePos()
                    Runnable.isActivated(self) or Runnable.activate(self)
                else:
                    tooltipPos = TooltipFactory.Pivot
                    position = Vec3(0, 0, 0)
                    if Runnable.isActivated(self):
                        Runnable.deactivate(self)
            self.__tooltip.setPos(self.ttFactory.calcTooltipPosition(None, self.__tooltip, tooltipPos, position))
        return

    def isFadingOut(self):
        return self.__fadeOut and self.__fadeOut.isPlaying()

    def tick(self, dt):
        if self.currentObject is not None and self.currentObject.tooltipAtMousePos:
            if self.__tooltip is not None:
                mousePos = self.__getMousePos()
                self.__tooltip.setPos(self.ttFactory.calcTooltipPosition(None, self.__tooltip, TooltipFactory.Moving, mousePos))
        else:
            Runnable.deactivate(self)
        return

    def __getMousePos(self):
        mousePos = Vec3(0, 0, 0)
        if base.mouseWatcherNode and base.mouseWatcherNode.hasMouse():
            mouseX = base.mouseWatcherNode.getMouseX()
            mouseY = base.mouseWatcherNode.getMouseY()
            mousePos = globalObjects.getTopLeft4by3().getRelativePoint(render2d, Vec3(mouseX, 0, mouseY))
        return mousePos + self.offsetToMouse

    def loadFadeOutIntervalData(self, data):
        self.fadeOutInterval = SimpleInterval(buildIntervalName(self, 'fadeOut'), data)
        return

    def setOffsetToMouse(self, data):
        self.offsetToMouse = data
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\ScaleDown.pyo
# Compiled at: 2009-12-01 03:22:30
from direct.interval.LerpInterval import LerpPosInterval
from direct.interval.MetaInterval import Sequence
from direct.interval.FunctionInterval import Func
import direct.gui.DirectGuiGlobals as DGG
from panda3d.core import Vec3, PlaneNode, Plane
from proto.gui.Frame import Frame

class ScaleDown(Frame):

    def __init__(self, **kwds):
        if 'suppressMouse' not in kwds:
            kwds['suppressMouse'] = 0
        if 'state' not in kwds:
            kwds['state'] = DGG.DISABLED
        Frame.__init__(self, **kwds)
        self.initialiseoptions(ScaleDown)
        self.__height = self.getDimensions().getZ()
        self.__clipPlane = self.attachNewNode(PlaneNode('CooldownClipPlane'))
        self.__clipPlane.node().setPlane(Plane(0, 0, 1, 1))
        self.__clipPlane.node().setClipEffect(PlaneNode.CEVisible)
        self.__interval = None
        self.__clipPlane.stash()
        return

    def __destroyInterval(self):
        if self.__interval:
            self.__interval.finish()
            self.__interval = None
        return

    def destroy(self):
        self.__destroyInterval()
        Frame.destroy(self)
        return

    def __updatePlanePos(self, size):
        self.__clipPlane.setPos(0, 0, self.__height * (1.0 - size))
        return

    def updateSize(self, size):
        if size >= 1.0 or size <= 0.0:
            self.__clipPlane.stash()
            self.setClipPlaneOff()
            if size <= 0.0:
                self.stash()
        else:
            self.unstash()
            self.__clipPlane.unstash()
            self.setClipPlane(self.__clipPlane)
        self.__updatePlanePos(size)
        return

    def startCooldown(self, currentCooldown, totalCooldown):
        if currentCooldown > 0:
            self.__destroyInterval()
            size = currentCooldown * 1.0 / totalCooldown
            self.__updatePlanePos(size)
            self.setClipPlane(self.__clipPlane)
            self.unstash()
            self.__clipPlane.unstash()
            self.__interval = Sequence(LerpPosInterval(self.__clipPlane, currentCooldown, Vec3(0, 0, self.__height)), Func(self.updateSize, 0.0))
            self.__interval.start()
        else:
            self.updateSize(0)
        return

    def stopCooldown(self):
        self.__destroyInterval()
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\Camera.pyo
# Compiled at: 2009-12-01 03:22:48
import logging
from proto.framework.Configurable import Configurable
from proto.framework.Runnable import Runnable
from proto.engine.CameraManager import CameraManager

class Camera(Configurable, Runnable):

    def __init__(self, configPath):
        self.name = ''
        self.__id = None
        self.__fov = 40
        self.__near = 1.0
        self.__far = 1000.0
        Configurable.__init__(self, configPath)
        Runnable.__init__(self, priority=10)
        CameraManager.getSingleton()._register(self)
        return

    def destroy(self):
        camMan = CameraManager.getSingleton()
        if self in camMan.getCameras():
            camMan._unregister(self)
        return

    def __del__(self):
        camMan = CameraManager.getSingleton()
        if self in camMan.getCameras():
            camMan._unregister(self)
        return

    destroy = __del__

    def activate(self):
        activated = False
        if not self.isActivated():
            activated = Runnable.activate(self)
            CameraManager.getSingleton()._activateCamera(self)
            self.setFov(self.__fov)
            self.setNear(self.__near)
            self.setFar(self.__far)
        return activated

    def deactivate(self):
        if self.isActivated():
            CameraManager.getSingleton()._deactivateCamera(self)
        return Runnable.deactivate(self)

    def reload(self):
        self.load()
        self.initialize()
        return

    def getName(self):
        return self.name

    def setName(self, name):
        self.name = name
        return

    def getId(self):
        return self.__id

    def setFov(self, fov):
        self.__fov = fov
        if base.camLens and self.isActivated():
            base.camLens.setFov(fov)
        return

    def getFov(self):
        return self.__fov

    def setNear(self, near):
        self.__near = near
        if base.camLens and self.isActivated():
            base.camLens.setNear(near)
        return

    def getNear(self):
        return self.__near

    def setFar(self, far):
        self.__far = far
        if base.camLens and self.isActivated():
            base.camLens.setFar(far)
        return

    def getFar(self):
        return self.__far

    def getPos(self):
        if camera:
            return camera.getPos()
        return


# return  # was bare module-level return

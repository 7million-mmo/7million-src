# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\CameraManager.pyo
# Compiled at: 2009-12-01 03:22:48
from proto.framework.Singleton import Singleton
from proto.framework.Service import Service, Command
import logging

class CameraManager(Singleton, Service):

    def __init__(self):
        Singleton.__init__(self)
        Service.__init__(self)
        self.cameras = []
        self.lastCameraIndex = 0
        self.activeCamera = None
        self.lastActiveCamera = None
        self.cullingVisualizationModel = None
        self.frustumVisualizationModel = None
        self.cullingVisualization = False
        self.addCommand(Command('reload cameras', self.reload))
        self.addCommand(Command('toggle active camera', self.toggleActiveCamera))
        self.addCommand(Command('toggle culling camera', self.toggleCullingCamera))
        self.activate()
        return

    def _register(self, camera):
        if camera not in self.cameras:
            self.cameras.append(camera)
            camera._Camera__id = self.lastCameraIndex
            self.addCommand(Command('activate camera <%d>' % camera.getId(), camera.activate))
            self.lastCameraIndex += 1
        else:
            logging.warning('CameraManager.register: tried to re-register camera <%s>', camera.getName())
        return

    def _unregister(self, camera):
        if camera in self.cameras:
            self.removeCommand('activate camera <%d>' % camera.getId())
            if self.activeCamera == camera:
                camera.deactivate()
            self.cameras.remove(camera)
        else:
            logging.warning('CameraManager.unregister: tried to unregister unknown camera <%s>', camera.getName())
        return

    def _activateCamera(self, camera):
        if camera in self.cameras:
            if self.activeCamera:
                self.activeCamera.deactivate()
            base.disableMouse()
            self.activeCamera = camera
            self.lastActiveCamera = None
            return True
        else:
            logging.warning('CameraManager._activateCamera: tried to activate unknown camera <%s>', camera.getName())
        return False

    def _deactivateCamera(self, camera):
        if camera in self.cameras:
            if self.activeCamera == camera:
                self.activeCamera = None
                self.lastActiveCamera = None
                base.enableMouse()
            else:
                logging.warning('CameraManager._deactivateCamera: tried to deactivate not currently active camera <%s>', camera.getName())
        else:
            logging.warning('CameraManager._deactivateCamera: tried to deactivate unknown camera <%s>', camera.getName())
        return False

    def getActiveCamera(self):
        return self.activeCamera

    def getCameras(self):
        return self.cameras

    def reload(self):
        for camera in self.cameras:
            camera.reload()

        return

    def toggleActiveCamera(self):
        if self.lastActiveCamera:
            self.lastActiveCamera.activate()
        elif self.activeCamera:
            lastActiveCamera = self.activeCamera
            lastActiveCamera.deactivate()
            self.lastActiveCamera = lastActiveCamera
        return

    def toggleCullingCamera(self):
        base.oobeCull()
        return


# return  # was bare module-level return

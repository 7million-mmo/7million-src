# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\cameras\FixedCamera.pyo
# Compiled at: 2009-12-01 03:22:48
from proto.engine.Camera import Camera
from proto.controllers.FixedController import FixedController

class FixedCamera(Camera):

    def __init__(self, configPath, target):
        Camera.__init__(self, configPath)
        self.controller = FixedController(configPath)
        self.setTarget(target)
        self.initialize()
        return

    def destroy(self):
        if self.controller is not None:
            self.controller.destroy()
            self.controller = None
        Camera.destroy(self)
        return

    def setTarget(self, target):
        self.target = target
        self.controller.foreachCall('setTarget', target)
        return

    def tick(self, dt):
        np = self.controller.update(camera, dt)
        camera.setQuat(np.getQuat())
        camera.setFluidPos(np.getPos())
        return


# return  # was bare module-level return

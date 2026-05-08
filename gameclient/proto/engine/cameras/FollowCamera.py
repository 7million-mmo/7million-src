# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\cameras\FollowCamera.pyo
# Compiled at: 2009-12-01 03:22:48
import logging
from proto.framework.ControllerChainMixIn import ControllerChainMixIn
from proto.engine.Camera import Camera
from proto.controllers.FollowController import FollowController
from proto.controllers.MouseRotationController import MouseRotationController
from proto.controllers.CameraCollisionController import CameraCollisionController

class FollowCamera(Camera, ControllerChainMixIn):

    def __init__(self, configPath, target):
        Camera.__init__(self, configPath)
        self.mouseRotationHandling = True
        self.updateTargetLookAt = False
        self.controller = self.setupControllerChain(self.pop('controller'), configPath)
        self.mouseController = self.findController(self.controller, MouseRotationController)
        self.setTarget(target)
        self.initialize()
        return

    def setMouseRotationHandling(self, mouseRotationHandling):
        self.mouseRotationHandling = mouseRotationHandling
        return

    def getMouseRotationHandling(self):
        return self.mouseRotationHandling

    def setUpdateTargetLookAt(self, updateTargetLookAt):
        self.updateTargetLookAt = updateTargetLookAt
        return

    def getUpdateTargetLookAt(self):
        return self.updateTargetLookAt

    def setTarget(self, target):
        self.target = target
        self.targetPos = target.getPos()
        self.targetHpr = target.getHpr()
        self.callControllerChain(self.controller, 'setTarget', target)
        return

    def setLookAtOffset(self, lookAtOffset):
        self.callControllerChain(self.controller, 'setLookAtOffset', lookAtOffset)
        return

    def activate(self):
        if Camera.activate(self):
            self.callControllerChain(self.controller, 'activate')
            return True
        return False

    def deactivate(self):
        if Camera.deactivate(self):
            self.callControllerChain(self.controller, 'deactivate')
            return True
        return False

    def tick(self, dt):
        if self.controller is not None:
            np = self.controller.update(self.target, dt)
            if self.mouseController:
                if self.mouseRotationHandling and not self.targetPos.almostEqual(self.target.getPos()) or not self.targetHpr.almostEqual(self.target.getHpr()):
                    self.mouseController.setMode(MouseRotationController.LERP_ROTATION)
                else:
                    self.mouseController.setMode(MouseRotationController.SAVE_ROTATION)
            lookAt = np.getQuat()
            position = np.getPos()
            if camera:
                camera.setQuat(lookAt)
                camera.setFluidPos(position)
            if self.updateTargetLookAt:
                if self.mouseController.dragging:
                    if not self.target.getQuat().almostEqual(lookAt):
                        self.mouseController._resetPosition()
                        self.target.setQuat(lookAt)
                else:
                    self.mouseController._resetAngle()
            self.targetPos = self.target.getPos()
            self.targetHpr = self.target.getHpr()
        return


# return  # was bare module-level return

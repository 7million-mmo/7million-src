# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\DetectMovementController.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from panda3d.core import Vec3
from proto.framework.controller import Controller
from client.libs.ContainerMessageHandler import ContainerMessageHandler

class DetectMovementController(Controller):

    def __init__(self, configPath, nextController=None, section=None):
        Controller.__init__(self, configPath, nextController, section or 'DetectMovement')
        self.lastPos = Vec3(0, 0, 0)
        return

    def updateNode(self, nodePath, dt):
        if not nodePath.getPos().almostEqual(self.lastPos):
            ContainerMessageHandler.closeLootContainer()
        self.lastPos = nodePath.getPos()
        return nodePath


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\controllers\FixedController.pyo
# Compiled at: 2009-12-01 03:22:48
from panda3d.core import Vec3, Point3
from proto.framework.controller import Controller

class FixedController(Controller):

    def __init__(self, configPath, nextController=None, section=None):
        self.position = Vec3(0, 0, 50)
        self.lookAtOffset = Vec3(0, 0, 0)
        self.followMode = False
        self.target = None
        Controller.__init__(self, configPath, nextController, section or 'Fixed')
        return

    def setPosition(self, position):
        self.position = position
        return

    def getPosition(self):
        return self.position

    def setLookAtOffset(self, lookAtOffset):
        self.lookAtOffset = lookAtOffset
        return

    def getLookAtOffset(self):
        return self.lookAtOffset

    def setFollowMode(self, follow):
        self.followMode = follow
        return

    def getFollowMode(self):
        return self.followMode

    def setTarget(self, target):
        self.target = target
        return

    def getTarget(self):
        return self.target

    def update(self, nodePath, dt):
        nodePath.setPos(self.position)
        if self.target and self.followMode:
            if hasattr(self.target, '__getitem__'):
                lookAt = Point3(self.target[0], self.target[1], self.target[2])
            else:
                lookAt = Point3(self.target.getX(), self.target.getY(), self.target.getZ())
        else:
            lookAt = Point3(0, 0, 0)
        nodePath.lookAt(lookAt + self.lookAtOffset, Vec3(0, 0, 1))
        return nodePath


# return  # was bare module-level return

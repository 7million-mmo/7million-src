# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\controllers\FollowController.pyo
# Compiled at: 2009-12-01 03:22:48
from panda3d.core import Point3, Vec3, Quat
from proto.framework.Service import Service, State
from proto.framework.controller import Controller

class FollowController(Service, Controller):

    def __init__(self, configPath, nextController=None, section=None):
        self.fixedDirection = None
        self.positionOffset = Vec3(0, 25, 7)
        self.lookAtOffset = Vec3(0, 2.5, 5)
        self.lookAtOffsetZoom0 = None
        self.zoom = 0.0
        self.zoomFactor = 1.2
        self.zoomMinimum = 0.0
        self.zoomMaximum = 0.0
        Service.__init__(self)
        Controller.__init__(self, configPath, nextController, section or 'Follow')
        self.addCommand(State('zoom in', False))
        self.addCommand(State('zoom out', False))
        return

    def setFixedDirection(self, direction):
        self.fixedDirection = direction
        return

    def getFixedDirection(self):
        return self.fixedDirection

    def setPositionOffset(self, positionOffset):
        self.positionOffset = positionOffset
        return

    def getPositionOffset(self):
        return self.positionOffset

    def setLookAtOffset(self, lookAtOffset):
        self.lookAtOffset = lookAtOffset
        return

    def getLookAtOffset(self):
        return self.lookAtOffset

    def setLookAtOffsetZoom0(self, lookAtOffset):
        self.lookAtOffsetZoom0 = lookAtOffset
        return

    def getLookAtOffsetZoom0(self):
        return self.lookAtOffsetZoom0

    def setZoom(self, zoom):
        self.zoom = zoom
        return

    def getZoom(self):
        return self.zoom

    def setZoomFactor(self, zoomFactor):
        self.zoomFactor = zoomFactor
        return

    def getZoomFactor(self):
        return self.zoomFactor

    def setZoomMinimum(self, zoomMinimum):
        self.zoomMinimum = zoomMinimum
        return

    def getZoomMinimum(self):
        return self.zoomMinimum

    def setZoomMaximum(self, zoomMaximum):
        self.zoomMaximum = zoomMaximum
        return

    def getZoomMaximum(self):
        return self.zoomMaximum

    def deactivate(self):
        self['zoom in'] = False
        self['zoom out'] = False
        Service.deactivate(self)
        return

    def updateNode(self, nodePath, dt):
        if self.fixedDirection:
            direction = Quat()
            direction.setHpr(self.fixedDirection)
        else:
            direction = nodePath.getQuat()
        position = nodePath.getPos()
        if self['zoom in']:
            self.zoom = max(self.zoomMinimum, self.zoom - dt * self.zoomFactor)
            self['zoom in'] = False
        elif self['zoom out']:
            self.zoom = min(self.zoomMaximum, self.zoom + dt * self.zoomFactor)
            self['zoom out'] = False
        pos = position + direction.xform(self.positionOffset)
        if self.zoom < 0 and self.lookAtOffsetZoom0 is not None:
            t = -self.zoom
            a = self.lookAtOffset * (1 - t)
            b = self.lookAtOffsetZoom0 * t
            lookAtOffset = a + b
        else:
            lookAtOffset = self.lookAtOffset
        lookAt = Point3(position + direction.xform(lookAtOffset))
        d = lookAt - pos
        pos -= d * self.zoom
        nodePath.setPos(pos)
        if not lookAtOffset.almostEqual(Vec3(0, 0, 0)):
            nodePath.lookAt(lookAt, Vec3(0, 0, 1))
        return nodePath


# return  # was bare module-level return

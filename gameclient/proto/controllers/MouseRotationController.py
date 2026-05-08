# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\controllers\MouseRotationController.pyo
# Compiled at: 2009-12-01 03:22:48
from panda3d.core import LRotationf, Vec2, Vec3
from panda3d.core import WindowProperties
from proto.framework.controller import Controller
from proto.framework.Service import Service, Command
from proto.gui.utilities import isCursorOverGui

class MouseRotationController(Controller, Service):
    RESET_ROTATION = 0
    LERP_ROTATION = 1
    SAVE_ROTATION = 2

    def __init__(self, configPath, nextController=None, section=None, absoluteRotation=True, mode=LERP_ROTATION):
        self.mode = mode
        self.absoluteRotation = absoluteRotation
        self.lerpModeSpeed = 720
        self.lockHeading = False
        self.lockPitch = False
        self.invertHorizontal = 1
        self.invertVertical = 1
        self.pitchMax = -89.9
        self.pitchMin = 69.9
        Service.__init__(self)
        Controller.__init__(self, configPath, nextController, section or 'MouseRotation')
        self.dragging = False
        self.mousePosition = None
        self.startPosition = None
        self.baseRotation = None
        self.angle = Vec2(0, 0)
        self.startAngle = Vec2(0, 0)
        self.addCommand(Command('start rotation', self._mousePressed))
        self.addCommand(Command('end rotation', self._mousePressedDone))
        return

    def setMode(self, mode):
        self.mode = mode
        return

    def getMode(self):
        return self.mode

    def setAbsoluteRotation(self, absoluteRotation):
        self.absoluteRotation = absoluteRotation
        return

    def getAbsoluteRotation(self):
        return self.absoluteRotation

    def setLerpModeSpeed(self, lerpModeSpeed):
        self.lerpModeSpeed = lerpModeSpeed
        return

    def getLerpModeSpeed(self):
        return self.lerpModeSpeed

    def getLockHeading(self):
        return self.lockHeading

    def setLockHeading(self, lockHeading):
        self.lockHeading = lockHeading
        return

    def getLockPitch(self):
        return self.lockPitch

    def setLockPitch(self, lockPitch):
        self.lockPitch = lockPitch
        return

    def setInvert(self, invert):
        self.setInvertHorizontal(invert)
        self.setInvertVertical(invert)
        return

    def getInvertHorizontal(self):
        return self.invertHorizontal == -1

    def setInvertHorizontal(self, invert):
        if invert:
            self.invertHorizontal = -1
        else:
            self.invertHorizontal = 1
        return

    def getInvertVertical(self):
        return self.invertVertical == -1

    def setInvertVertical(self, invert):
        if invert:
            self.invertVertical = -1
        else:
            self.invertVertical = 1
        return

    def setPitchMin(self, pitchMin):
        self.pitchMin = pitchMin
        return

    def getPitchMin(self):
        return self.pitchMin

    def setPitchMax(self, pitchMax):
        self.pitchMax = pitchMax
        return

    def getPitchMax(self):
        return self.pitchMax

    def deactivate(self):
        if Service.deactivate(self):
            self._mousePressedDone()
            return True
        return False

    def updateNode(self, nodePath, dt):
        if self.baseRotation is None:
            self.baseRotation = nodePath.getQuat()
        angleX, angleY = self.angle.getX(), self.angle.getY()
        if self.dragging:
            if base.mouseWatcherNode.hasMouse():
                tmp = Vec2(base.mouseWatcherNode.getMouseX(), base.mouseWatcherNode.getMouseY())
                if not tmp.almostEqual(self.startPosition):
                    self._showMouse(False)
                if tmp.getX() > 1.0:
                    base.win.movePointer(0, 0, int(base.win.getPointer(0).getY()))
                elif tmp.getX() < -1.0:
                    base.win.movePointer(0, base.win.getXSize() - 1, int(base.win.getPointer(0).getY()))
                if not self.lockHeading:
                    angleX = 180 * (tmp.getX() - self.startPosition.getX())
                    angleX = -angleX + self.startAngle.getX()
                angleY = self.lockPitch or 90 * (tmp.getY() - self.startPosition.getY())
                angleY = -angleY + self.startAngle.getY()
                angleY = max(self.pitchMax, min(self.pitchMin, angleY))
        elif self.mode == MouseRotationController.LERP_ROTATION:
            if angleX != 0 and not self.lockHeading and angleX < 0:
                angleX = min(0, angleX + self.lerpModeSpeed * dt)
            else:
                angleX = max(0, angleX - self.lerpModeSpeed * dt)
        self.angle.set(angleX, angleY)
        rotationX = LRotationf(self.invertHorizontal * self.angle.getX(), 0, 0)
        rotationY = LRotationf(0, 0, 0)
        if self.dragging and self.absoluteRotation:
            rotationY.setFromAxisAngle(self.invertVertical * self.angle.getY(), Vec3(self.baseRotation.xform(Vec3(1, 0, 0))))
            direction = self.baseRotation * rotationY * rotationX
        else:
            rotationY.setFromAxisAngle(self.invertVertical * self.angle.getY(), Vec3(nodePath.getQuat().xform(Vec3(1, 0, 0))))
            direction = nodePath.getQuat() * rotationY * rotationX
        nodePath.setQuat(direction)
        return nodePath

    def _showMouse(self, show):
        props = WindowProperties()
        props.setCursorHidden(show == False)
        base.win.requestProperties(props)
        return

    def _mousePressed(self):
        if not self.dragging and not isCursorOverGui():
            self.dragging = True
            self.mousePosition = base.win.getPointer(0)
            if base.mouseWatcherNode.hasMouse():
                self.startPosition = Vec2(base.mouseWatcherNode.getMouseX(), base.mouseWatcherNode.getMouseY())
            if self.mode == MouseRotationController.SAVE_ROTATION or self.mode == MouseRotationController.LERP_ROTATION:
                self.startAngle = Vec2(self.angle)
            else:
                self.startAngle.fill(0)
            self.baseRotation = None
        return

    def _mousePressedDone(self):
        if self.dragging:
            self.dragging = False
            if self.mode == MouseRotationController.RESET_ROTATION:
                self.angle.fill(0)
            self.baseRotation = None
            base.win.movePointer(0, int(self.mousePosition.getX()), int(self.mousePosition.getY()))
            self._showMouse(True)
        return

    def _resetPosition(self):
        if self.mousePosition:
            base.win.movePointer(0, int(self.mousePosition.getX()), int(self.mousePosition.getY()))
            self.mousePosition = base.win.getPointer(0)
        if base.mouseWatcherNode.hasMouse():
            self.startPosition = Vec2(base.mouseWatcherNode.getMouseX(), base.mouseWatcherNode.getMouseY())
        self.startAngle = Vec2(self.angle)
        self.baseRotation = None
        return

    def _resetAngle(self):
        self.angle.fill(0)
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\controllers\AvatarController.pyo
# Compiled at: 2009-12-01 03:22:48
from proto.controllers.AnimationController import AnimationController
from proto.controllers.MovementController import MovementController

class AvatarController(MovementController, AnimationController):

    def __init__(self, configPath, nextController=None, section=None):
        MovementController.__init__(self, configPath, nextController, section)
        AnimationController.__init__(self, configPath, nextController, section)
        return

    def destroy(self):
        self.deactivate()
        MovementController.destroy(self)
        AnimationController.destroy(self)
        return

    def updateNode(self, nodePath, dt):
        if self.getCommandsBeingCalled():
            runForward = self.getState('run forward')
            runBackward = self.getState('run backward')
            walkForward = self.getState('walk forward')
            walkBackward = self.getState('walk backward')
            strafeLeft = self.getState('strafe left')
            strafeRight = self.getState('strafe right')
            turnLeft = self.getState('turn left')
            turnRight = self.getState('turn right')
            running = self.running
            self.doMovementLogic(nodePath, runForward, runBackward, strafeLeft, strafeRight, turnLeft, turnRight, running)
            self.doAnimationLogic(runForward, runBackward, walkForward, walkBackward, turnLeft, turnRight, running)
            self.resetCommandsBeingCalled()
        self.updateMove(nodePath, dt)
        self.updateAnimation(dt)
        return nodePath

    def deactivate(self):
        MovementController.deactivate(self)
        AnimationController.deactivate(self)
        return

    def activate(self):
        MovementController.activate(self)
        AnimationController.activate(self)
        return


# return  # was bare module-level return

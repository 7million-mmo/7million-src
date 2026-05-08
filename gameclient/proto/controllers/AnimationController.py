# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\controllers\AnimationController.pyo
# Compiled at: 2009-12-01 03:22:48
from proto.framework.controller import Controller

class AnimationController(Controller):

    def __init__(self, configPath, nextController=None, section=None):
        self.gameObject = None
        self.currentAnimation = None
        self.idleAnimation = 'idle'
        self.runForwardAnimation = 'run'
        self.runBackAnimation = 'runback'
        self.walkForwardAnimation = 'walk'
        self.walkBackAnimation = 'walkback'
        self.turnAnimation = 'turn'
        self.playingEmote = None
        Controller.__init__(self, configPath, nextController, section or 'Animation')
        return

    def destroy(self):
        self.deactivate()
        self.gameObject = None
        Controller.destroy(self)
        return

    def deactivate(self):
        self.currentAnimation = None
        self.playingEmote = None
        return

    def activate(self):
        self.__playAnimation(self.idleAnimation)
        return

    def setup(self, gameObject):
        self.gameObject = gameObject
        return

    def setIdleAnimation(self, animation):
        self.idleAnimation = animation
        return

    def getIdleAnimation(self):
        return self.idleAnimation

    def setRunForwardAnimation(self, animation):
        self.runForwardAnimation = animation
        return

    def getRunForwardAnimation(self):
        return self.runForwardAnimation

    def setRunBackAnimation(self, animation):
        self.runBackAnimation = animation
        return

    def getRunBackAnimation(self):
        return self.runBackAnimation

    def setWalkForwardAnimation(self, animation):
        self.walkForwardAnimation = animation
        return

    def getWalkForwardAnimation(self):
        return self.walkForwardAnimation

    def setWalkBackAnimation(self, animation):
        self.walkBackAnimation = animation
        return

    def getWalkBackAnimation(self):
        return self.walkBackAnimation

    def setTurnAnimation(self, animation):
        self.turnAnimation = animation
        return

    def getTurnAnimation(self):
        return self.turnAnimation

    def __playAnimation(self, animation, force=False):
        if self.gameObject:
            if force or self.currentAnimation != animation:
                self.currentAnimation = animation
                self.gameObject.loop(animation)
        return

    def startAnimation(self):
        if self.currentAnimation:
            self.__playAnimation(self.currentAnimation, True)
        return

    def playRunForward(self):
        self.__playAnimation(self.getRunForwardAnimation())
        return

    def playRunBackward(self):
        self.__playAnimation(self.getRunBackAnimation())
        return

    def playWalkForward(self):
        self.__playAnimation(self.getWalkForwardAnimation())
        return

    def playWalkBackward(self):
        self.__playAnimation(self.getWalkBackAnimation())
        return

    def playTurn(self):
        self.__playAnimation(self.getTurnAnimation())
        return

    def playIdle(self, force=False):
        self.__playAnimation(self.getIdleAnimation(), force)
        return

    def playEmote(self, anim):
        if self.currentAnimation == 'idle' or self.currentAnimation == 'stealthidle':
            self.gameObject.play(anim)
            self.playingEmote = self.gameObject.getDuration(anim)
        return

    def updateNode(self, nodePath, dt):
        runForward = self.gameObject.getState('run forward')
        runBackward = self.gameObject.getState('run backward')
        walkForward = self.gameObject.getState('walk forward')
        walkBackward = self.gameObject.getState('walk backward')
        turnLeft = self.gameObject.getState('turn left')
        turnRight = self.gameObject.getState('turn right')
        running = self.gameObject.getRunning()
        self.doAnimationLogic(runForward, runBackward, walkForward, walkBackward, turnLeft, turnRight, running)
        self.updateAnimation(dt)
        return nodePath

    def doAnimationLogic(self, runForward, runBackward, walkForward, walkBackward, turnLeft, turnRight, running):
        if runForward and runBackward:
            runForward = False
            runBackward = False
        if walkForward and walkBackward:
            walkForward = False
            walkBackward = False
        if turnLeft and turnRight:
            turnLeft = False
            turnRight = False
        turning = False
        idle = False
        if turnLeft or turnRight:
            turning = True
        if not turning and not (runForward or runBackward) and not (walkForward or walkBackward):
            idle = True
        if runForward or runBackward or walkForward or walkBackward:
            turning = False
            idle = False
        if running and (runForward or runBackward):
            if runForward:
                self.playRunForward()
                self.playingEmote = None
            elif runBackward:
                self.playRunBackward()
                self.playingEmote = None
        elif walkForward or walkBackward:
            if walkForward:
                self.playWalkForward()
                self.playingEmote = None
            elif walkBackward:
                self.playWalkBackward()
                self.playingEmote = None
        elif turning:
            self.playTurn()
            self.playingEmote = None
        elif self.playingEmote is None:
            self.playIdle()
        return

    def updateAnimation(self, dt):
        if self.playingEmote is not None:
            if self.playingEmote - dt <= 0.0:
                self.playIdle(True)
                self.playingEmote = None
            else:
                self.playingEmote -= dt
        return


# return  # was bare module-level return

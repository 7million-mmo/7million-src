# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\game\Avatar.pyo
# Compiled at: 2009-12-01 03:22:48
import logging
from direct.task import Task
from direct.interval.IntervalGlobal import Sequence, Func, Wait
from proto.framework.Configurable import Configurable
from proto.framework.Service import Service, Command
from proto.framework.Runnable import Runnable
from proto.framework.ControllerChainMixIn import ControllerChainMixIn
from proto.controllers.AvatarController import AvatarController
from proto.framework.utilities import forEachCallMethodByName
from proto.engine.AnimatedModel import AnimatedModel

class Avatar(AnimatedModel, Configurable, Runnable, ControllerChainMixIn):

    def __init__(self, configPath):
        Configurable.__init__(self, configPath)
        name = self.pop('name')
        self.__setupModelPathAndController()
        AnimatedModel.__init__(self, self.modelPath, haveAnimInNode=False)
        if name:
            self.setName(name)
        Runnable.__init__(self, priority=5)
        return

    def destroy(self):
        if self.controller:
            self.controller.destroy()
        self.controller = None
        self.deactivate()
        AnimatedModel.destroy(self)
        return

    def makeCopyTo(self, destination, copyControllerChain=True, callback=None, extraArgs=[], taskChainName=None):
        AnimatedModel.makeCopyTo(self, destination, callback=callback, extraArgs=extraArgs, taskChainName=taskChainName)
        destination.setName(self.getName())
        destination.modelPath = self.modelPath
        if copyControllerChain:
            destination.__setupModelPathAndController()
        return

    def configureController(self, configPath=None):
        if configPath is None:
            configPath = self.path
        configuration = Configurable(configPath)
        controller = self.setupControllerChain(configuration.pop('controller'), configPath)
        if isinstance(controller, AvatarController) or controller is None:
            self.controller = controller
        else:
            logging.error('Avatar.configureController: controller not inherited by AvatarController (%s)', controller.__class__.__name__)
            self.controller = None
        return

    def __setupModelPathAndController(self):
        self.modelPath = self.pop('model')
        self.configureController()
        self.pop('controller')
        self.initialize()
        return

    def getController(self):
        return self.controller

    def activate(self):
        if not self.isActivated():
            if self.controller:
                self.controller.foreachCall('activate')
        return Runnable.activate(self)

    def deactivate(self):
        if self.isActivated():
            if self.controller:
                self.controller.foreachCall('deactivate')
            self.stop()
        return Runnable.deactivate(self)

    def reload(self):
        Configurable.reload(self)
        self.__setupModelPathAndController()
        AnimatedModel.reload(self, True)
        return

    def reloadModel(self, modelPath):
        self.modelPath = modelPath
        AnimatedModel.__init__(self, self.modelPath)
        return

    def getState(self, name):
        if self.controller:
            return self.controller.getState(name)
        return False

    def getRunning(self):
        if self.controller:
            return self.controller.getRunning()
        return False

    def setRunning(self, running):
        if self.controller:
            self.controller.setRunning(running)
        return

    def updateController(self, nodePath, dt):
        if self.controller and nodePath:
            np = self.controller.update(nodePath, dt)
            nodePath.setQuat(np.getQuat())
            nodePath.setFluidPos(np.getPos())
        return

    def tick(self, dt):
        if self.controller:
            self.updateController(self, dt)
        return

    def playEmote(self, anim):
        if self.controller:
            self.controller.playEmote(anim)
        return


# return  # was bare module-level return

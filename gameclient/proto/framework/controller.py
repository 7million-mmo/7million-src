# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\controller.pyo
# Compiled at: 2009-12-01 03:22:54
from panda3d.core import NodePath
from proto.framework.Configurable import Configurable
from proto.framework.utilities import forEachCallMethodByName

class Controller(Configurable):

    def __init__(self, configPath, nextController=None, section=None):
        Configurable.__init__(self, configPath, section or self.__class__.__name__)
        self.nextController = nextController
        self.moved = False
        self.turned = False
        self.updateNodePath = NodePath('')
        self.initialize()
        return

    def destroy(self):
        self.nextController = None
        self.updateNodePath.removeNode()
        self.updateNodepath = None
        return

    def setNextController(self, nextController):
        self.nextController = nextController
        return

    def getNextController(self):
        return self.nextController

    def hasMoved(self):
        return self.moved

    def hasTurned(self):
        return self.turned

    def hasChanged(self):
        return self.moved or self.turned

    def walkControllerChain(self, ignoreSelf=False):
        if ignoreSelf:
            controller = self.getNextController()
        else:
            controller = self
        while controller:
            yield controller
            controller = controller.getNextController()

        return

    def foreachGet(self, attr):
        values = []
        for controller in self.walkControllerChain():
            values.append(getattr(controller, attr, None))

        return values

    def foreachCall(self, method, *args, **kw):
        return forEachCallMethodByName(self.walkControllerChain(False), method, *args, **kw)

    def _foreachCallOthers(self, method, *args, **kw):
        return forEachCallMethodByName(self.walkControllerChain(True), method, *args, **kw)

    def updateNode(self, nodePath, dt):
        return nodePath

    def forwardNode(self, nodePath, dt):
        return self.nextController.update(nodePath, dt)

    def update(self, nodePath, dt):
        prevDirection = nodePath.getQuat()
        prevPosition = nodePath.getPos()
        newNodePath = self.updateNodePath
        newNodePath.setMat(nodePath.getMat())
        newNodePath = self.updateNode(newNodePath, dt)
        if self.nextController:
            newNodePath = self.forwardNode(newNodePath, dt)
        direction = newNodePath.getQuat()
        position = newNodePath.getPos()
        self.moved = not position.almostEqual(prevPosition)
        self.turned = not direction.almostEqual(prevDirection)
        return newNodePath


# return  # was bare module-level return

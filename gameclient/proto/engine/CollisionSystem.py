# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\CollisionSystem.pyo
# Compiled at: 2009-12-01 03:22:48
import logging
from panda3d.core import CollisionTraverser, CollisionHandlerFluidPusher, CollisionHandlerQueue
from panda3d.core import CollisionNode, BitMask32, NodePath
from proto.framework.Singleton import Singleton
from proto.framework.Runnable import Runnable

class CollisionSystem(Singleton, Runnable):

    def __init__(self):
        Singleton.__init__(self)
        Runnable.__init__(self, priority=25)
        self.traversers = {}
        self.collisionHandlers = {}
        self.collisionObjects = {}
        self.addTraverser('default')
        self.addHandler('queue', CollisionHandlerQueue())
        self.addHandler('pusher', CollisionHandlerFluidPusher())
        self.__debugging = False
        return

    def destroy(self):
        self.traversers = {}
        self.collisionHandlers = {}
        self.collisionObjects = {}
        Runnable.deactivate(self)
        return

    def showCollisionObject(self, name):
        if name in self.collisionObjects:
            nodePath = self.collisionObjects[name]
            nodePath.show()
        return

    def hideCollisionObject(self, name):
        if name in self.collisionObjects:
            nodePath = self.collisionObjects[name]
            nodePath.hide()
        return

    def showAllCollisionObjects(self):
        for name in self.collisionObjects:
            nodePath = self.collisionObjects[name]
            nodePath.show()

        return

    def hideAllCollisionObjects(self):
        for name in self.collisionObjects:
            nodePath = self.collisionObjects[name]
            nodePath.hide()

        return

    def addTraverser(self, name, priority=0, traverserClass=CollisionTraverser):
        if name not in self.traversers:
            traverser = traverserClass()
            self.traversers[name] = (priority, traverser)
            traverser.setRespectPrevTransform(True)
        else:
            logging.warning("CollisionSystem.addTraverser: traverser '%s' does already exist", name)
        return

    def hasTraverser(self, name):
        return name in self.traversers

    def getTraverser(self, name):
        return self.traversers.get(name, [None, None])

    def removeTraverser(self, name):
        if name != 'default':
            del self.traversers[name]
        else:
            logging.warning('CollisionSystem.removeTraverser: cannot delete default traverser')
        return

    def showCollisions(self):
        self.__debugging = True
        for (priority, traverser) in list(self.traversers.values()):
            if hasattr(traverser, 'showCollisions'):
                traverser.showCollisions(render)

        return

    def hideCollisions(self):
        self.__debugging = False
        for (priority, traverser) in list(self.traversers.values()):
            if hasattr(traverser, 'hideCollisions'):
                traverser.hideCollisions()

        return

    def toggleCollisions(self):
        if self.__debugging:
            self.hideCollisions()
        else:
            self.showCollisions()
        return

    def addHandler(self, name, handler):
        if name not in self.collisionHandlers:
            self.collisionHandlers[name] = handler
            return handler
        else:
            logging.warning("CollisionSystem.addCollisionHandler: collision handler '%s' does already exist", name)
            return
        return

    def removeHandler(self, name):
        if name in self.collisionHandlers:
            del self.collisionHandlers[name]
        else:
            logging.warning("CollisionSystem.removeCollisionHandler: collision handler '%s' does not exist", name)
        return

    def getHandler(self, name):
        return self.collisionHandlers.get(name, None)

    def addCollisionObject(self, name, parent, obj):
        if name not in self.collisionObjects:
            if type(obj) == type([]):
                objs = obj
            else:
                objs = [
                 obj]
            collisionNode = CollisionNode(name)
            for oneObj in objs:
                collisionNode.addSolid(oneObj)

            collisionNode.setIntoCollideMask(BitMask32.allOff())
            if parent:
                collisionPath = parent.attachNewNode(collisionNode)
            else:
                collisionPath = NodePath(collisionNode)
            self.collisionObjects[name] = collisionPath
            return collisionPath
        else:
            logging.warning("CollisionSystem.addCollisionObject: collision object '%s' does already exist", name)
            return self.collisionObjects[name]
        return

    def getCollisionObject(self, name):
        nodePath = self.collisionObjects.get(name, None)
        return nodePath

    def enableCollisionObject(self, objectName, handlerName, traverserName='default'):
        if objectName not in self.collisionObjects:
            logging.warning("CollisionSystem.enableCollisionObject: collision object '%s' does not exist", objectName)
            return
        if handlerName not in self.collisionHandlers:
            logging.warning("CollisionSystem.enableCollisionObject: collision handler '%s' does not exist", handlerName)
            return
        if traverserName not in self.traversers:
            logging.warning("CollisionSystem.enableCollisionObject: taverser '%s' does not exist", traverserName)
            return
        nodePath = self.collisionObjects[objectName]
        handler = self.collisionHandlers[handlerName]
        (priorty, traverser) = self.traversers[traverserName]
        traverser.addCollider(nodePath, handler)
        if isinstance(handler, CollisionHandlerFluidPusher) and base.drive:
            handler.addCollider(nodePath, nodePath.getParent(), base.drive.node())
        return

    def removeCollisionObject(self, objectName, handlerName, traverserName='default'):
        if objectName not in self.collisionObjects:
            logging.warning("CollisionSystem.removeCollisionObject: collision object '%s' does not exist", objectName)
            return
        if handlerName not in self.collisionHandlers:
            logging.warning("CollisionSystem.removeCollisionObject: collision handler '%s' does not exist", handlerName)
            return
        if traverserName not in self.traversers:
            logging.warning("CollisionSystem.removeCollisionObject: taverser '%s' does not exist", traverserName)
            return
        nodePath = self.collisionObjects[objectName]
        handler = self.collisionHandlers[handlerName]
        (priorty, traverser) = self.traversers[traverserName]
        traverser.removeCollider(nodePath)
        if isinstance(handler, CollisionHandlerFluidPusher):
            handler.removeCollider(nodePath)
        del self.collisionObjects[objectName]
        return

    def tick(self, dt):
        traversers = list(self.traversers.values())
        traversers.sort()
        for (priority, traverser) in traversers:
            traverser.traverse(render)

        return


# return  # was bare module-level return

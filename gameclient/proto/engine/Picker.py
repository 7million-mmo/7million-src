# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\Picker.pyo
# Compiled at: 2009-12-01 03:22:48
import logging, types, operator, weakref, traceback
from panda3d.core import WindowProperties
from panda3d.core import Vec3
from panda3d.core import CollisionRay, CollisionHandlerQueue, BitMask32
from proto.engine.CollisionSystem import CollisionSystem
from proto.engine.config import COLLISION_PICK
from functools import reduce

class PickerObjectCache:

    def __init__(self, alwaysPickGeometry):
        self.__objects = {}
        self.__alwaysPickGeometry = alwaysPickGeometry
        return

    def setPickable(self, objs, bits, flag):
        for obj in objs:
            idx = str(id(obj))
            (ref, wref, collideMask) = self.__objects.get(idx, (None, False, 0))
            # Drop stale weak-ref cache entries.
            if wref and ref() is None:
                logging.error('The PickerObjectCache holds an invalid weak ref. This means a referenced object was destroyed without telling the Picker')
                del self.__objects[idx]

            if flag:
                if idx in self.__objects:
                    # Already pickable; nothing to do.
                    continue
                try:
                    ref = weakref.ref(obj)
                    wref = True
                except TypeError:
                    ref = obj
                    wref = False
                    logging.warning('PickerObjectCache.setPickable: no weak reference for %s', str(ref))
                if self.__alwaysPickGeometry:
                    colNodes = None
                else:
                    colNodes = obj.findAllMatches('**/+CollisionNode')
                if colNodes is None or colNodes.isEmpty() or colNodes.getNumPaths() < 1:
                    collideMask = obj.getCollideMask()
                    obj.setCollideMask(collideMask | bits)
                    obj.setTag('pickable', idx)
                    self.__objects[idx] = (ref, wref, [collideMask])
                else:
                    collideMasks = []
                    for i in range(colNodes.getNumPaths()):
                        colNode = colNodes.getPath(i)
                        collideMask = colNode.node().getIntoCollideMask()
                        collideMasks.append(collideMask)
                        colNode.setCollideMask(collideMask | bits, bits)

                    obj.setTag('pickable', idx)
                    self.__objects[idx] = (ref, wref, collideMasks)
            else:
                if idx not in self.__objects:
                    continue
                (ref, wref, collideMasks) = self.__objects[idx]
                if not self.__alwaysPickGeometry:
                    colNodes = obj.findAllMatches('**/+CollisionNode')
                else:
                    colNodes = None
                if colNodes is None or colNodes.isEmpty() or colNodes.getNumPaths() != len(collideMasks):
                    if not collideMasks[0].isZero():
                        obj.setCollideMask((collideMasks[0] | bits) ^ bits)
                else:
                    for i in range(colNodes.getNumPaths()):
                        colNode = colNodes.getPath(i)
                        colNode.setCollideMask((collideMasks[i] | bits) ^ bits, bits)

                obj.clearTag('pickable')
                del self.__objects[idx]

        return

    def getObject(self, idx):
        (ref, wref, collideMasks) = self.__objects.get(idx, (None, False, 0))
        if wref:
            return ref()
        else:
            return ref
        return

    def clear(self):
        for (ref, wref, collideMasks) in list(self.__objects.values()):
            if wref:
                obj = ref()
            else:
                obj = ref
            if obj:
                if not obj.isEmpty():
                    colNodes = obj.findAllMatches('**/+CollisionNode')
                    if colNodes is None or colNodes.isEmpty() or colNodes.getNumPaths() != len(collideMasks):
                        collideMasks[0].isZero() or obj.setCollideMask(collideMasks[0])
                else:
                    for i in range(colNodes.getNumPaths()):
                        colNode = colNodes.getPath(i)
                        collideMask = colNode.setCollideMask(collideMasks[i])

                obj.clearTag('pickable')

        self.__objects = {}
        return


class Picker:

    def __init__(self, name, bits=COLLISION_PICK, alwaysPickGeometry=False):
        self.target = None
        self.name = name
        self.hitPosition = Vec3(0, 0, 0)
        self.cache = PickerObjectCache(alwaysPickGeometry)
        if isinstance(bits, int):
            self.bits = BitMask32.bit(bits)
        else:
            self.bits = reduce(operator.__or__, list(map(BitMask32.bit, bits)))
        self.__setupPickupCollision()
        return

    def setPickable(self, objs, flag):
        if isinstance(objs, tuple) or isinstance(objs, list) or isinstance(objs, types.GeneratorType):
            self.cache.setPickable(objs, self.bits, flag)
        else:
            self.cache.setPickable([objs], self.bits, flag)
        return

    def destroy(self):
        self.clear()
        self.target = None
        collisionSystem = CollisionSystem.getSingleton()
        collisionSystem.removeCollisionObject(self.name + 'Ray', self.name + 'Queue')
        collisionSystem.removeHandler(self.name + 'Queue')
        return

    def clear(self):
        self.cache.clear()
        return

    def getTarget(self):
        return self.target

    def getHitPosition(self):
        return self.hitPosition

    def __setupPickupCollision(self):
        collisionSystem = CollisionSystem.getSingleton()
        self.ray = CollisionRay()
        co = collisionSystem.addCollisionObject(self.name + 'Ray', camera, self.ray)
        co.node().setFromCollideMask(self.bits)
        collisionSystem.addHandler(self.name + 'Queue', CollisionHandlerQueue())
        collisionSystem.enableCollisionObject(self.name + 'Ray', self.name + 'Queue')
        return

    def __getObjectHit(self, position):
        target = None
        if base.camNode:
            self.ray.setFromLens(base.camNode, position.getX(), position.getY())
        collisionHandler = CollisionSystem.getSingleton().getHandler(self.name + 'Queue')
        if collisionHandler is not None and collisionHandler.getNumEntries() > 0:
            collisionHandler.sortEntries()
            entry = collisionHandler.getEntry(0)
            root = entry.getIntoNodePath()
            parent = root.getParent()
            target = root
            while not parent.isEmpty() and parent != render:
                idx = parent.getTag('pickable')
                if idx:
                    target = self.cache.getObject(idx)
                    break
                else:
                    parent = parent.getParent()

            if target and target.getTag('pickable'):
                self.hitPosition = entry.getSurfacePoint(target)
            else:
                target = None
                self.hitPosition.fill(0)
        return target

    def update(self, visibleMouse=True):
        if self.isMouseCursorActive(visibleMouse):
            self.target = self.__getObjectHit(base.mouseWatcherNode.getMouse())
        else:
            self.target = None
        return self.target

    def isMouseCursorActive(self, visibleMouse=True):
        cursorHidden = True
        if base.win:
            props = base.win.getProperties()
            cursorHidden = props.getCursorHidden() or not base.mouseWatcherNode.hasMouse()
        return visibleMouse and not cursorHidden


# return  # was bare module-level return

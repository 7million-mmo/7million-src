# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\Layer.pyo
# Compiled at: 2009-12-01 03:22:48
import logging, copy
from proto.framework.utilities import foreach
from proto.engine.Entity import Entity

class Layer:

    def __init__(self, id, world):
        self.__id = id
        self.__world = world
        self.__entities = []
        self.__hidden = False
        return

    def addEntity(self, entity):
        if entity not in self.__entities:
            self.__entities.append(entity)
            if self.__hidden:
                entity.hide()
        return

    def _removeEntity(self, entity):
        self.__entities.remove(entity)
        return

    def removeEntity(self, entity):
        if entity in self.__entities:
            entity.removeNode()
        else:
            logging.warning('Layer.removeEntity: trying to remove an entity from layer #%i which is not part of this layer', id(self))
        return

    def hasEntity(self, entity):
        return entity in self.__entities

    def clear(self):
        while self.__entities:
            self.__entities[-1].destroy()

        self.__world = None
        self.__entities = []
        return

    def getId(self):
        return self.__id

    def getWorld(self):
        return self.__world

    def getEntity(self, name):
        entities = []
        for entity in self.__entities:
            if entity.getName() == name:
                entities.append(entity)

        if len(entities) == 1:
            return entities[0]
        return entities

    def getEntities(self, filter=None):
        if filter is None:
            return copy.copy(self.__entities)
        else:
            # `filter` here is also used as a side-effect callable
            # (e.g. lambda e: e.hide()).  Apply it and keep entities
            # for which it returned a truthy value (or all when it
            # returns None, matching the side-effect-only use cases).
            result = []
            for entity in self.__entities:
                ret = filter(entity)
                if ret is None or ret:
                    result.append(entity)
            return result

    def isHidden(self):
        return self.__hidden

    def show(self):
        if self.__hidden:
            self.__hidden = False
            self.getEntities((lambda entity: entity.show()))
        return

    def hide(self):
        if not self.__hidden:
            self.__hidden = True
            self.getEntities((lambda entity: entity.hide()))
        return

    def __str__(self):
        return 'Layer <%s> %s' % (self.__id, str(self.__hidden))


# return  # was bare module-level return

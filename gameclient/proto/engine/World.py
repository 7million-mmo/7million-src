# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\World.pyo
# Compiled at: 2009-12-01 03:22:48
import logging
from panda3d.core import NodePath, Point3
from proto.framework.ProgressCounter import ProgressCounter
from proto.framework.fileUtilities import getFileSize
from proto.framework.pcast import cast
from proto.engine.Layer import Layer
from proto.engine.Entity import Entity, EntityProxy

class World(NodePath):

    def __init__(self):
        NodePath.__init__(self, '')
        self.layers = {}
        return

    def getEntity(self, name, layerId=None):
        if layerId in self.layers:
            return self.layers[layerId].getEntitiy(name)
        else:
            entities = []
            for layer in self.getLayers():
                entity = layer.getEntity(name)
                if type(entity) == type([]):
                    entities += entity
                else:
                    entities.append(entity)

            if len(entities) == 1:
                return entities[0]
            return entities
        return

    def hasEntity(self, entity):
        for layer in self.getLayers():
            if layer.hasEntity(entity):
                return True

        return False

    def getEntities(self, layerId, filter=None):
        if layerId in self.layers:
            return self.layers[layerId].getEntities(filter)
        return []

    def getAllEntities(self, filter=None):
        return [entity for layer in self.getLayers() for entity in layer.getEntities(filter)]

    def getAllLayerIds(self):
        return self.layers.keys()

    def getLayers(self):
        return self.layers.values()

    def getLayer(self, layerId, createIfNeeded=False):
        if layerId not in self.layers:
            if createIfNeeded:
                self.layers[layerId] = Layer(layerId, self)
                return self.layers[layerId]
            else:
                return
        else:
            return self.layers[layerId]
        return

    def clear(self):
        for layer in self.getLayers():
            layer.clear()

        self.layers = {}
        return

    def save(self, fh, progressController=ProgressCounter()):
        entities = self.getAllEntities()
        progressController.start(len(self.layers) + len(entities), 0)
        for (layerId, layer) in self.layers.items():
            if layer.getEntities():
                print(layer, file=fh)
            progressController.increase(1)

        for entity in entities:
            print(entity, file=fh)
            progressController.increase(1)

        progressController.finish()
        return

    def _createLayer(self, layerId, hidden, lineNr):
        layer = self.getLayer(layerId, createIfNeeded=True)
        if layer:
            if hidden:
                layer.hide()
        else:
            logging.error("World.load: could not create layer '%s' at line #%d", layerId, lineNr)
        return

    def _createEntity(self, entityProxy, lineNr):
        return entityProxy.instantiate(self, lineNr)

    def load(self, fh, progressController=ProgressCounter()):
        self.query(fh, self._createLayer, self._createEntity, progressController)
        return

    def query(self, fh, forEachLayer=None, forEachEntity=None, progressController=ProgressCounter()):
        progressController.start(getFileSize(fh), 0)
        lineNr = 0
        for raw in fh:
            lineNr += 1
            # WorldManager._processWorld opens the file in binary mode so
            # progressController.setCurrent(fh.tell()) works on Panda VFS
            # streams. Decode here and strip the trailing newline
            # (\r\n on win-authored level files).
            if isinstance(raw, bytes):
                line = raw.decode('latin-1').rstrip('\r\n')
            else:
                line = raw.rstrip('\r\n')
            elements = line.split(' ')
            clsName = elements[0]
            if clsName == 'Layer':
                layerId = elements[1].strip(' <>')
                hidden = elements[2]
                if forEachLayer:
                    forEachLayer(layerId, cast(hidden), lineNr)
            else:
                entityProxy = EntityProxy.fromString(line)
                if entityProxy:
                    if forEachEntity:
                        forEachEntity(entityProxy, lineNr)
                else:
                    logging.error('World.query: could not parse entity at line #%d', lineNr)
            progressController.setCurrent(fh.tell())

        progressController.finish()
        return

    def isHidden(self, layerId):
        layer = self.getLayer(layerId)
        if layer:
            return layer.isHidden()
        return False

    def show(self, layerId=None):
        if layerId is None:
            for layer in self.getLayers():
                layer.show()

        else:
            layer = self.getLayer(layerId)
            if layer:
                layer.show()
        return

    def hide(self, layerId=None):
        if layerId is None:
            for layer in self.getLayers():
                layer.hide()

        else:
            layer = self.getLayer(layerId)
            if layer:
                layer.hide()
        return


# return  # was bare module-level return

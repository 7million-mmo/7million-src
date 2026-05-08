# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\Entity.pyo
# Compiled at: 2009-12-01 03:22:48
import logging
from panda3d.core import NodePath, Point3
from proto.framework.ClassRegistry import ClassRegistryMixIn
from proto.framework.Configurable import Configurable
from proto.framework.fileUtilities import fixPath
from proto.framework.pcast import seralize, cast

class EntityProxy(ClassRegistryMixIn):

    @staticmethod
    def fromString(s, lineNr=0):
        entityProxy = EntityProxy('', '', '', '', '', '', Point3(0, 0, 0), 0, {})
        if entityProxy.deseralize(s):
            return entityProxy
        return

    def __init__(self, layerId, clsName, configPath, name, modelClsName, modelConfigPath, pos, heading, data):
        self.layerId = layerId
        self.clsName = clsName
        self.configPath = configPath
        self.name = name
        self.modelClsName = modelClsName
        self.modelConfigPath = modelConfigPath
        self.pos = pos
        self.heading = heading
        if type(data) not in [dict]:
            data = {}
            logging.error("EntityProxy: dictionary expected - data of entity '%s' is broken" % name)
        self.data = data
        return

    def seralize(self):
        return "%s <%s> '%s' '%s' %s '%s' %f %f %f %f %s" % (
         self.clsName,
         self.layerId,
         self.name,
         fixPath(self.configPath),
         self.modelClsName,
         fixPath(self.modelConfigPath),
         self.pos.getX(),
         self.pos.getY(),
         self.pos.getZ(),
         self.heading,
         seralize(self.data) or {})

    def deseralize(self, s):
        elements = s.split(' ')
        if len(elements) < 10:
            return False
        self.clsName = elements[0]
        self.layerId = elements[1].strip(' <>')
        self.name = elements[2].strip(" '")
        self.configPath = elements[3].strip(" '")
        self.modelClsName = elements[4].strip(' ')
        self.modelConfigPath = elements[5].strip(" '")
        self.pos = Point3(float(elements[6]), float(elements[7]), float(elements[8]))
        self.heading = float(elements[9])
        self.data = cast((' ').join(elements[10:]))
        return True

    def instantiate(self, parent, lineNr=0):
        entity = NodePath('')
        cls = self._getClass(self.clsName)
        if self.modelClsName != 'None':
            modelCls = self._getClass(self.modelClsName)
        else:
            modelCls = None
        if not cls:
            logging.error("EntityCreator.instantiate: unknown entity class '%s' at line #%d", self.clsName, lineNr)
        elif not modelCls and self.modelClsName != 'None':
            logging.error("EntityCreator.instantiate: unknown entity model class '%s' at line #%d", self.modelClsName, lineNr)
        else:
            entity = cls(self.configPath)
            entity.setName(self.name)
            entity.reparentTo(parent, layerId=self.layerId)
            entity.setPos(self.pos)
            entity.setH(self.heading)
            entity.setConfiguration(self.data)
            if modelCls:
                entity.setModel(modelCls(self.modelConfigPath))
        return entity


class Entity(NodePath, Configurable):

    def __init__(self, configPath):
        self.__layer = None
        self.__model = None
        self.__userData = {}
        NodePath.__init__(self, '')
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def setName(self, name):
        if ' ' in name:
            logging.warning('Entity.setName: spaces removed from entity name')
            name = name.replace(' ', '')
        NodePath.setName(self, name)
        return

    def destroy(self):
        self.clearModel()
        self.removeNode()
        return

    def getLayer(self):
        return self.__layer

    def getWorld(self):
        return self.__layer.getWorld()

    def reparentTo(self, root, sort=0, layerId=''):
        self.detachNode()
        if layerId is not None and hasattr(root, 'getLayer'):
            self.__layer = root.getLayer(layerId, createIfNeeded=True)
        if self.__layer:
            self.__layer.addEntity(self)
        NodePath.reparentTo(self, root, sort)
        return

    def clearModel(self):
        if self.__model is not None:
            self.__model.destroy()
            self.__model = None
        return

    def getModel(self):
        return self.__model

    def setModel(self, modelTemplate):
        self.clearModel()
        if hasattr(modelTemplate, 'copyTo'):
            self.__model = modelTemplate.copyTo(self)
        return

    def attachModel(self, model):
        self.clearModel()
        self.__model = model
        model.reparentTo(self)
        return

    def copyModelTo(self, root):
        return self.__model.copyTo(root)

    def copyTo(self, parent):
        copy = self.__class__(self.path)
        copy.reparentTo(parent, layerId=self.__layer)
        copy.setPos(self.getPos())
        copy.setH(self.getH())
        if self.getModel() and not copy.getModel():
            copy.setModel(self.getModel())
        if self.getName() and not copy.getName():
            copy.setName(self.getName())
        return copy

    def __removeFromLayer(self):
        if self.__layer:
            self.__layer._removeEntity(self)
            self.__layer = None
        return

    def removeNode(self):
        self.__removeFromLayer()
        NodePath.removeNode(self)
        return

    def detachNode(self):
        self.__removeFromLayer()
        NodePath.detachNode(self)
        return

    def setUserData(self, userData):
        if isinstance(userData, dict):
            self.__userData = userData
        else:
            logging.error('Entity.setUserData: setting user data failed (user data must be a dictionary)')
        return

    def getUserData(self):
        return self.__userData

    def updateUserData(self, data):
        self.__userData.update(data)
        return

    def setConfiguration(self, data):
        if data:
            self.configuration = data
            Configurable.initialize(self)
        return

    def seralizeConfiguration(self):
        if self.__userData:
            return {'userData': (self.__userData)}
        else:
            return {}
        return

    def __str__(self):
        layerId = ''
        if self.__layer:
            layerId = self.__layer.getId()
        path = ''
        if self.path:
            path = self.path
        modelClsName = 'None'
        modelConfigPath = ''
        if self.__model:
            modelClsName = self.__model.__class__.__name__
            modelConfigPath = self.__model.path
        return EntityProxy(layerId, self.__class__.__name__, path, self.getName(), modelClsName, modelConfigPath, self.getPos(), self.getH(), self.seralizeConfiguration()).seralize()


# return  # was bare module-level return

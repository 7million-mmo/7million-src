# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gameobjects\Portal.pyo
# Compiled at: 2009-12-01 03:22:34
import sys, logging
from direct.showbase.DirectObject import DirectObject
from panda3d.core import Vec3
from client.libs.PortalSystem import PortalSystem
from client.libs.network.ProtocolDatatypes import ObjectID
from client.libs.gameobjects.GameObject import GameObject

class Portal(GameObject, DirectObject):
    SPAWN_DISTANCE = 4

    def __init__(self, configPath):
        self.__template = ''
        self.__destinationPortal = None
        self.__spawnPos = Vec3(0, 0, 0)
        self.__spawnH = 0
        self.__event = None
        self.collisionMesh = None
        GameObject.__init__(self, configPath)
        DirectObject.__init__(self)
        return

    def destroy(self):
        self.ignoreAll()
        GameObject.destroy(self)
        return

    def _setEvent(self, event):
        if self.__event:
            self.ignore(self.__event)
        self.__event = event
        logging.debug("Portal._setEvent: '%s' accepts '%s'  id:%d " % (self.getName(), event, id(self)))
        self.accept(event, self.handleEnter)
        return

    def setModel(self, model):
        GameObject.setModel(self, model)
        self.afterModelLoaded()
        return

    def setName(self, name):
        if self.collisionMesh and not self.collisionMesh.isEmpty():
            self.collisionMesh.setName(name)
        GameObject.setName(self, name)
        self._setEvent('%s-%s' % (PortalSystem.portalPattern, self.getName()))
        return

    def handleEnter(self, collisionEntry):
        logging.debug('Portal entered: dest id = %s', self.getObjectID())
        ps = PortalSystem.getSingleton()
        if ps:
            ps.requestPortalActivation(self)
        else:
            logging.warning('Portal.handleEnter: PortalSystem not instantiated.')
        return

    def getDestinationPortal(self):
        return self.__destinationPortal

    def setDestinationPortal(self, portalId):
        self.__destinationPortal = portalId
        return

    def getSpawnPos(self):
        return self.__spawnPos

    def setSpawnPos(self, pos):
        self.__spawnPos = pos
        return

    def getSpawnH(self):
        return self.__spawnH

    def setSpawnH(self, heading):
        self.__spawnH = heading
        return

    def seralizeConfiguration(self):
        data = GameObject.seralizeConfiguration(self)
        data['destinationPortal'] = self.getDestinationPortal()
        data['spawnPos'] = self.getSpawnPos()
        data['spawnH'] = self.getSpawnH()
        return data

    def afterModelLoaded(self):
        self.collisionMesh = self.find('**/collision')
        if self.collisionMesh is not None and not self.collisionMesh.isEmpty():
            self.collisionMesh.setName(self.getName())
        self._setEvent('%s-%s' % (PortalSystem.portalPattern, self.getName()))
        return

    def getTooltipText(self):
        return '%s' % self.getDescription()


# return  # was bare module-level return

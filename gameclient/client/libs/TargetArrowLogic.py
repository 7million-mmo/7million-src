# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\TargetArrowLogic.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from panda3d.core import NodePath, TransparencyAttrib, Point3, Vec3, Vec2, BillboardEffect
from proto.framework.Configurable import Configurable
from proto.engine.StaticModel import StaticModel
from client.libs.network.Protocol import currentTargetCoordinatesMsg, noTargetCoordinatesMsg
from client.libs.network.Handler import Handler

class TargetArrowLogic(Configurable):

    def __init__(self, configPath, messageDispatcher, parent):
        self.__geom = None
        self.__height = 0.002
        Configurable.__init__(self, configPath)
        self.initialize()
        target = NodePath('TargetArrowLogicTarget')
        target.reparentTo(render)
        target.setPos(0, 0, 0)
        self.__target = target
        if self.__geom:
            self.__geom.hide()
            self.__geom.reparentTo(parent)
            self.__geom.setZ(self.__height)
            self.__geom.setTransparency(TransparencyAttrib.MAlpha)
            self.__geom.setDepthWrite(False)
            self.__geom.setLightOff()
            self.__geom.setEffect(BillboardEffect.make(Vec3(0, 0, 1), False, False, 0, self.__target, Point3(0, 0, 0)))
        messageDispatcher.registerHandler(currentTargetCoordinatesMsg, Handler(self.setTargetCoordinates))
        messageDispatcher.registerHandler(noTargetCoordinatesMsg, Handler(self.removeTargetCoordinates))
        return

    def destroy(self):
        if self.__geom is not None:
            self.__geom.removeNode()
            self.__geom = None
        if self.__target is not None:
            self.__target.removeNode()
            self.__target = None
        return

    def setTargetCoordinates(self, coordinates):
        self.__target.setPos(coordinates[0], coordinates[1], self.__height)
        self.__geom.show()
        return

    def getTargetCoordinates(self):
        pos = self.__target.getPos()
        return Vec2(pos[0], pos[1])

    def removeTargetCoordinates(self):
        self.__geom.hide()
        return

    def setGeom(self, configPath):
        self.__geom = StaticModel(configPath)
        return

    def getGeom(self):
        return self.__geom

    def setHeight(self, value):
        self.__height = value
        return

    def getHeight(self):
        return self.__height


# return  # was bare module-level return

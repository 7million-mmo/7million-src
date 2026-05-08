# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\Light.pyo
# Compiled at: 2009-12-01 03:22:48
from panda3d.core import NodePath
from panda3d.core import AmbientLight, DirectionalLight, PointLight, Spotlight, PerspectiveLens
from proto.framework.Configurable import Configurable
from proto.framework.utilities import delegate
Lights = {'point': PointLight, 
   'ambient': AmbientLight, 
   'directional': DirectionalLight, 
   'spot': Spotlight}

class Light(Configurable, NodePath):

    @staticmethod
    def insert(light, parent):
        light.reparentTo(parent)
        parent.setLight(light)
        return

    @staticmethod
    def remove(light):
        if not light.getParent().isEmpty():
            light.getParent().clearLight(light)
        light.removeNode()
        return

    def __init__(self, configPath, section='Configuration'):
        NodePath.__init__(self, '')
        Configurable.__init__(self, configPath, section)
        self.type = self.pop('type')
        self.light = Lights[self.type](self.type + 'Light')
        if self.type == 'spot':
            self.light.setLens(PerspectiveLens())
            self.assign(NodePath(self.light.upcastToLensNode()))
        else:
            self.assign(NodePath(self.light.upcastToPandaNode()))
        self.initialize()
        return

    def getType(self):
        return self.type

    def getLight(self):
        return self.light

    def setPos(self, *pos):
        NodePath.setPos(self, *pos)
        self.setPoint(*pos)
        return

    def setColor(self, *color):
        self.light.setColor(*color)
        return

    def getColor(self):
        return self.light.getColor()

    def setPriority(self, priority):
        self.light.setPriority(color)
        return

    def getPriority(self):
        return self.light.getPriority()

    def setPoint(self, *pt):
        self.light.setPoint(*pt)
        return

    def getPoint(self):
        return self.light.getPoint()

    def setDirection(self, dir):
        self.light.setDirection(dir)
        return

    def getDirection(self):
        return self.light.getDirection()

    def setSpecularColor(self, *color):
        self.light.setSpecularColor(*color)
        return

    def getSpecularColor(self):
        return self.light.getSpecularColor()

    def setAttenuation(self, *attenuation):
        self.light.setAttenuation(*attenuation)
        return

    def getAttenuation(self):
        return self.light.getAttenuation()

    def setExponent(self, exp):
        self.light.setExponent(exp)
        return

    def getExponent(self):
        return self.light.getExponent()


# return  # was bare module-level return

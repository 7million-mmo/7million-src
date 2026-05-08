# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gameobjects\LightPoint.pyo
# Compiled at: 2009-12-01 03:22:34
from panda3d.core import Vec3, Vec4
from proto.engine.Entity import Entity
from proto.engine.StaticModel import StaticModel
from proto.engine.PointLightMixin import PointLightMixin

class LightPoint(Entity, PointLightMixin):
    DECAY_RATE_NO = 0
    DECAY_RATE_LINEAR = 1
    DECAY_RATE_QUADRATIC = 2

    def __init__(self, configPath):
        self.__intensity = 1.0
        self.__decayRate = LightPoint.DECAY_RATE_QUADRATIC
        self.__color = Vec4(1, 1, 1, 1)
        self.__attenuation = Vec3(0.0, 0.0, 1.0)
        Entity.__init__(self, configPath)
        self.updateAttenuation()
        return

    def getIntensity(self):
        return self.__intensity

    def setIntensity(self, intensity):
        if intensity > 0:
            self.__intensity = intensity
            self.updateAttenuation()
        return

    def getDecayRate(self):
        return self.__decayRate

    def setDecayRate(self, decayRate):
        self.__decayRate = decayRate
        self.updateAttenuation()
        return

    def getLightColor(self):
        return self.__color

    getColor = getLightColor

    def setLightColor(self, *color):
        self.__color = Vec4(*color)
        if self.getModel():
            self.getModel().setColor(*color)
        return

    def getPoint(self):
        return self.getPos()

    def getAttenuation(self):
        return self.__attenuation

    def updateAttenuation(self):
        if self.__decayRate == LightPoint.DECAY_RATE_NO:
            self.__attenuation = Vec3(1.0 / self.__intensity, 0, 0)
        elif self.__decayRate == LightPoint.DECAY_RATE_LINEAR:
            self.__attenuation = Vec3(0, 1.0 / self.__intensity, 0)
        elif self.__decayRate == LightPoint.DECAY_RATE_QUADRATIC:
            self.__attenuation = Vec3(0, 0, 1.0 / self.__intensity)
        return

    def setModel(self, modelTemplate):
        return

    def seralizeConfiguration(self):
        data = Entity.seralizeConfiguration(self)
        data['lightColor'] = self.getLightColor()
        data['intensity'] = self.getIntensity()
        data['decayRate'] = self.getDecayRate()
        self.updateAttenuation()
        return data


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\LightSet.pyo
# Compiled at: 2009-12-01 03:22:48
from panda3d.core import Vec3, Vec4, TransformState
from panda3d.core import DirectionalLight as PandaDirectionalLight
from panda3d.core import AmbientLight as PandaAmbientLight
from proto.engine.Entity import Entity
from proto.engine.DirectionalLightMixin import DirectionalLightMixin
from proto.engine.AmbientLightMixin import AmbientLightMixin

class LightSet(Entity):

    class DirectionalLight(PandaDirectionalLight, DirectionalLightMixin):

        def __init__(self, name):
            PandaDirectionalLight.__init__(self, name)
            self.setColor(Vec4(0, 0, 0, 1))
            return

    class AmbientLight(PandaAmbientLight, AmbientLightMixin):

        def __init__(self, name):
            PandaAmbientLight.__init__(self, name)
            self.setColor(Vec4(0, 0, 0, 1))
            return

    def __init__(self, configPath):
        self.__ambient = LightSet.AmbientLight('ambient')
        # Decompiler dropped the constructor call; original was a list of
        # DirectionalLight instances, one per channel.
        self.__directionalLights = [LightSet.DirectionalLight('directional%d' % (i + 1)) for i in range(3)]
        self.__lightNPs = []
        Entity.__init__(self, configPath)
        return

    def destroy(self):
        self.deactivate()
        Entity.destroy(self)
        return

    def getRelevantLights(self):
        return [light for light in [self.__ambient] + self.__directionalLights if not (light.getColor()[0] == 0 and light.getColor()[1] == 0 and light.getColor()[2] == 0)]

    def activate(self, root=None):
        self.deactivate()
        for light in self.getRelevantLights():
            self.setTransform(TransformState.makePosHprScale(Vec3(0, 0, 0), Vec3(0, 90, 0), Vec3(1, 1, 1)))
            lightNP = self.attachNewNode(light)
            if root:
                root.setLight(lightNP)
            else:
                render.setLight(lightNP)
            self.__lightNPs.append(lightNP)

        return

    def deactivate(self, root=None):
        for light in self.__lightNPs:
            if light:
                light.removeNode()

        if root:
            root.clearLight()
        else:
            render.clearLight()
        self.__lightNPs = []
        return

    def seralizeConfiguration(self):
        data = Entity.seralizeConfiguration(self)
        data['ambientColor'] = Vec4(self.__ambient.getColor())
        for i in range(3):
            data['directionalColor%d' % (i + 1)] = Vec4(self.__directionalLights[i].getColor())
            data['directionalHpr%d' % (i + 1)] = self.__directionalLights[i].getDirection()

        return data

    def setAmbientColor(self, value):
        self.__ambient.setColor(value)
        return

    def getAmbientColor(self):
        return self.__ambient.getColor()

    def setDirectionalHpr1(self, value):
        self.__directionalLights[0].setDirection(value)
        return

    def getDirectionalHpr1(self):
        return self.__directionalLights[0].getDirection()

    def setDirectionalHpr2(self, value):
        self.__directionalLights[1].setDirection(value)
        return

    def getDirectionalHpr2(self):
        return self.__directionalLights[1].getDirection()

    def setDirectionalHpr3(self, value):
        self.__directionalLights[2].setDirection(value)
        return

    def getDirectionalHpr3(self):
        return self.__directionalLights[2].getDirection()

    def setDirectionalColor1(self, value):
        self.__directionalLights[0].setColor(value)
        return

    def getDirectionalColor1(self):
        return self.__directionalLights[0].getColor()

    def setDirectionalColor2(self, value):
        self.__directionalLights[1].setColor(value)
        return

    def getDirectionalColor2(self):
        return self.__directionalLights[1].getColor()

    def setDirectionalColor3(self, value):
        self.__directionalLights[2].setColor(value)
        return

    def getDirectionalColor3(self):
        return self.__directionalLights[2].getColor()


# return  # was bare module-level return

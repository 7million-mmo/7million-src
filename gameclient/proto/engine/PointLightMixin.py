# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\PointLightMixin.pyo
# Compiled at: 2009-12-01 03:22:48
from math import sqrt
from panda3d.core import Vec3, Vec4
from panda3d.core import PointLight as PandaPointLight
from panda3d.core import BoundingSphere

class PointLightMixin:

    def calcBoundingSphere(self):
        point = self.getPoint()
        radius = self.calcRelevantRadius()
        if radius > 0:
            return BoundingSphere(center=point, radius=radius)
        return

    def calcRelevantRadius(self):
        maxAtt = 32.0
        attenuationVec = self.getAttenuation()
        if attenuationVec[2] != 0:
            sqr = attenuationVec[1] * attenuationVec[1] - 4 * (attenuationVec[2] * (attenuationVec[0] - maxAtt))
            if sqr < 0:
                return 0
            sqrtVal = sqrt(sqr)
            r1 = (-attenuationVec[1] + sqrtVal) / (2 * attenuationVec[2])
            r2 = (-attenuationVec[1] - sqrtVal) / (2 * attenuationVec[2])
            if r1 > r2:
                return r1
            else:
                return r2
        elif attenuationVec[1] != 0:
            return (maxAtt - attenuationVec[0]) / attenuationVec[1]
        else:
            return 0
        return

    def calcLightIntensity(self, point):
        pointToLightVec = self.getPoint() - point
        distanceVec = Vec3(1, pointToLightVec.length(), pointToLightVec.lengthSquared())
        intensity = self.getAttenuation().dot(distanceVec)
        if intensity > 0:
            intensity = 1.0 / intensity
        else:
            intensity = 0
        return intensity

    def calcLightColor(self, point, normal):
        pointToLightVec = self.getPoint() - point
        pointToLightVec.normalize()
        intensity = pointToLightVec.dot(normal)
        if intensity <= 0:
            intensity = 0
        else:
            intensity *= self.calcLightIntensity(point)
        return self.getColor() * intensity


# return  # was bare module-level return

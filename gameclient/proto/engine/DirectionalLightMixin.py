# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\DirectionalLightMixin.pyo
# Compiled at: 2009-12-01 03:22:48
from panda3d.core import Vec3

class DirectionalLightMixin:

    def calcLightColor(self, point, normal):
        direction = self.getDirection()
        intensity = -Vec3(direction[0], -direction[2], direction[1]).dot(normal)
        if intensity <= 0:
            intensity = 0
        return self.getColor() * intensity


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gameobjects\ParticleMixin.pyo
# Compiled at: 2009-12-01 03:22:34
import logging
from panda3d.core import LODNode, Point3
from proto.framework.ClassRegistry import ClassRegistry
from proto.engine.utilities import extendBoundsRelative, extendBoundsAbsolute, getObjectSpaceBoundsFromGeom, resizeParticleSystem, getObjectSpaceBoundsFromCollision

class ParticleMixin:

    def __init__(self):
        self.__particleEffectProtected = None
        self.__particleEffectUnprotected = None
        self.__particles = None
        self.__lod = None
        self.__particleVolumeNodeName = None
        self.__particleVoulmeExtendX = 0.0
        self.__particleVoulmeExtendY = 0.0
        self.__particleVoulmeExtendZ = 0.0
        self.__particleLODDistance = 60
        self.__currentParticleEffect = None
        return

    def destroy(self):
        self.__showParticles(None)
        return

    def getBoundsForParticles(self):
        return extendBoundsAbsolute(getObjectSpaceBoundsFromCollision(self), self.__particleVoulmeExtendX, self.__particleVoulmeExtendY, self.__particleVoulmeExtendZ)

    def updateParticles(self, checkQuestRelevance=False):
        if checkQuestRelevance:
            relevant = self.getQuestRelevance() > 0
        else:
            relevant = True
        if relevant and self.isActive():
            if self.isProtected():
                self.__showParticles(self.__particleEffectProtected)
            else:
                self.__showParticles(self.__particleEffectUnprotected)
        else:
            self.__showParticles(None)
        return

    def __showParticles(self, effectName):
        if effectName != self.__currentParticleEffect:
            self.__currentParticleEffect = effectName
            if self.__particles is not None:
                self.__particles.cleanup()
                self.__particles = None
            if self.__lod is not None:
                self.__lod.removeNode()
                self.__lod = None
            if effectName:
                cr = ClassRegistry.getSingleton()
                if cr:
                    cls = cr.getClass(effectName)
                    if cls:
                        self.__particles = cls()
                        bounds = self.getBoundsForParticles()
                        center = (bounds[0] + bounds[1]) / 2
                        resizeParticleSystem(self.__particles, bounds, fractional=1.0 / 10.0, scale=3.0, offset=0.75)
                        lodNode = LODNode('particleLOD')
                        self.__lod = self.attachNewNode(lodNode)
                        lodNode.addSwitch(self.__particleLODDistance, 0)
                        lodNode.setCenter(Point3(center))
                        self.__particles.reparentTo(self.__lod)
                        self.__particles.setDepthWrite(False)
                        self.__particles.start()
                    else:
                        logging.error('Unknown particle class %s - cannot display particle system', effectName)
                else:
                    logging.error('Class registry not instantiated yet - cannot display particle system %s', effectName)
        return

    def setParticleVolumeNodeName(self, name):
        self.__particleVolumeNodeName = name
        return

    def setParticleVoulmeExtendX(self, extendX):
        self.__particleVoulmeExtendX = extendX
        return

    def setParticleVoulmeExtendY(self, extendY):
        self.__particleVoulmeExtendY = extendY
        return

    def setParticleVoulmeExtendZ(self, extendZ):
        self.__particleVoulmeExtendZ = extendZ
        return

    def setParticleEffectProtected(self, effect):
        self.__particleEffectProtected = effect
        return

    def setParticleEffectUnprotected(self, effect):
        self.__particleEffectUnprotected = effect
        return

    def setParticleLODDistance(self, distance):
        self.__particleLODDistance = distance
        return


# return  # was bare module-level return

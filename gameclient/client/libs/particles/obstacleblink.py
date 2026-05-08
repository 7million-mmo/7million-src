# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\particles\obstacleblink.pyo
# Compiled at: 2009-12-01 03:22:34
from direct.particles.ParticleEffect import ParticleEffect
from panda3d.core import *
from direct.interval.MetaInterval import Sequence
from direct.interval.FunctionInterval import Func
from direct.particles.ParticleEffect import ParticleEffect
import direct.particles.Particles as Particles, direct.particles.ForceGroup as ForceGroup

class obstacleblink(ParticleEffect):

    def __init__(self):
        ParticleEffect.__init__(self)
        self.reset()
        self.setPos(0.0, 0.0, 0.0)
        self.setHpr(0.0, 0.0, 0.0)
        self.setScale(1.0, 1.0, 1.0)
        p0 = Particles.Particles('particles-1')
        p0.setFactory('PointParticleFactory')
        p0.setRenderer('SpriteParticleRenderer')
        p0.setEmitter('BoxEmitter')
        p0.setPoolSize(1)
        p0.setBirthRate(0.5)
        p0.setLitterSize(1)
        p0.setLitterSpread(1)
        p0.setSystemLifespan(1.0)
        p0.setLocalVelocityFlag(1)
        p0.setSystemGrowsOlderFlag(0)
        p0.factory.setLifespanBase(1.0)
        p0.factory.setLifespanSpread(0.1)
        p0.factory.setMassBase(1.0)
        p0.factory.setMassSpread(0.0)
        p0.factory.setTerminalVelocityBase(1.0)
        p0.factory.setTerminalVelocitySpread(0.0)
        p0.renderer.setAlphaMode(BaseParticleRenderer.PRALPHAINOUT)
        p0.renderer.setUserAlpha(1.0)
        p0.renderer.setAnimateFramesEnable(True)
        p0.renderer.setAnimateFramesRate(10.0)
        p0.renderer.addTextureFromFile('data/particles/obstacleblink1_bright.png')
        p0.renderer.addTextureFromFile('data/particles/obstacleblink2_bright.png')
        p0.renderer.addTextureFromFile('data/particles/obstacleblink3_bright.png')
        p0.renderer.setColor(Vec4(1.0, 1.0, 1.0, 1.0))
        p0.renderer.setXScaleFlag(1)
        p0.renderer.setYScaleFlag(1)
        p0.renderer.setAnimAngleFlag(0)
        p0.renderer.setInitialXScale(0.1)
        p0.renderer.setFinalXScale(0.5)
        p0.renderer.setInitialYScale(0.1)
        p0.renderer.setFinalYScale(0.5)
        p0.renderer.setNonanimatedTheta(0.0)
        p0.renderer.setAlphaBlendMethod(BaseParticleRenderer.PPBLENDLINEAR)
        p0.renderer.setAlphaDisable(0)
        p0.renderer.setColorBlendMode(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha, ColorBlendAttrib.OOneMinusIncomingAlpha)
        p0.emitter.setEmissionType(BaseParticleEmitter.ETRADIATE)
        p0.emitter.setAmplitude(0.0)
        p0.emitter.setAmplitudeSpread(0.0)
        p0.emitter.setOffsetForce(Vec3(0.0, 0.0, 0.0))
        p0.emitter.setExplicitLaunchVector(Vec3(0.0, 0.0, 1.0))
        p0.emitter.setRadiateOrigin(Point3(0.0, 0.0, 0.0))
        p0.emitter.setMinBound(Point3(-0.5, -0.5, -0.5))
        p0.emitter.setMaxBound(Point3(0.5, 0.5, 0.5))
        self.addParticles(p0)
        return


# return  # was bare module-level return

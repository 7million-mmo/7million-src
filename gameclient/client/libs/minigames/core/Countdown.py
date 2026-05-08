# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\Countdown.pyo
# Compiled at: 2009-12-01 03:22:38
import os, logging
from direct.interval.IntervalGlobal import *
from proto.engine.SoundSource import SoundSource
from proto.framework.Configurable import Configurable
from proto.engine.TextureModel import TextureModel

class Countdown(Configurable, SoundSource):

    def __init__(self, configPath, textElement=None):
        self.frames = []
        self.frequency = 1.0
        self.useTextElement = False
        self.textElement = textElement
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def setFrequency(self, frequency):
        self.frequency = frequency
        return

    def setUseTextElement(self, data):
        self.useTextElement = data
        return

    def setTextElement(self, textElement):
        self.textElement = textElement
        return

    def loadFramesData(self, data):
        keys = list(data.keys())
        keys.sort()
        for k in keys:
            (model, sound) = data[k]
            if model is None:
                self.frames.append((None, sound))
            else:
                self.frames.append((TextureModel(model), sound))

        return

    def countCallback(self, counter, sound):
        if self.useTextElement and self.textElement:
            self.textElement['text'] = str(len(self.frames) - counter - 1)
        self.playSound(sound)
        return

    def createInterval(self, callback, *parameters):
        interval = Sequence()
        for (i, (model, sound)) in enumerate(self.frames):
            interval.append(Func(self.countCallback, i, sound))
            if model:
                interval.append(Sequence(Func((lambda model=model: model.reparentTo(aspect2d))), LerpScaleInterval(model, duration=self.frequency, scale=1.4, startScale=1.0, blendType='easeInOut'), Func((lambda model=model: model.detachNode()))))
            else:
                interval.append(Wait(self.frequency))

        interval.append(Func(callback, *parameters))
        return interval


# return  # was bare module-level return

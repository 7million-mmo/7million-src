# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\RankUpEffect.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from panda3d.core import NodePath
from direct.interval.MetaInterval import Sequence
from direct.interval.FunctionInterval import Func, Wait
from proto.framework.Configurable import Configurable
from proto.engine.StaticModel import StaticModel
from proto.engine.SoundSource import SoundSource
from client.libs.minigames.core.SimpleInterval import buildIntervalName, finishAllPendingIntervals

class RankUpEffect(Configurable, SoundSource):

    def __init__(self, configPath):
        self.__model = None
        self.__effects = {}
        self.__sequenceNode = None
        self.__duration = 0.0
        self.__effectPlaying = False
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def __destroyModel(self):
        if self.__model:
            self.__model.removeNode()
            self.__model = None
        return

    def destroy(self):
        self.__effects = {}
        finishAllPendingIntervals(self)
        self.__destroyModel()
        return

    def showEffect(self, effect, character, surpressIfEffectPlaying=False):
        if not (surpressIfEffectPlaying and self.__effectPlaying):
            if self.__sequenceNode:
                if effect in self.__effects:
                    instanceHolder = NodePath('instanceHolder')
                    instanceHolder.reparentTo(character)
                    instanceHolder.setTexture(self.__effects[effect], 1)
                    instanceHolder.setColorOff()
                    self.__sequenceNode.copyTo(instanceHolder)
                    sn = instanceHolder.getChild(0).node()
                    sn.pose(0)
                    self.__effectPlaying = True
                    interval = Sequence(Func(sn.play), Func(self.playSound, effect), Wait(self.__duration), Func(self.finishEffect, instanceHolder), name=buildIntervalName(self, 'interval'))
                    interval.start()
                    return True
                else:
                    logging.warning("Could not show effect '%s' on character '%r' - effect unknown", effect, character)
            else:
                logging.warning("Could not show effect '%s' on character '%r' - no sequence node found", effect, character)
        return False

    def finishEffect(self, instanceHolder):
        instanceHolder.removeNode()
        self.__effectPlaying = False
        return

    def setModel(self, configPath):
        self.__destroyModel()
        self.__model = StaticModel(configPath)
        if self.__model:
            sn = self.__model.find('**/+SequenceNode')
            if not sn.isEmpty():
                self.__sequenceNode = sn
                self.__sequenceNode.setDepthWrite(False, 10)
                self.__sequenceNode.setLightOff(10)
                node = sn.node()
                self.__duration = (node.getNumFrames() + 1) / node.getFrameRate()
            else:
                logging.warning('No Sequence Node found on the rank up model')
        else:
            logging.warning('Could not loade rank up model')
        return

    def getModel(self):
        return self.__model

    def loadEffectsData(self, data):
        self.__effects = {}
        for (key, value) in data.items():
            try:
                self.__effects[key] = loader.loadTexture(value)
            except IOError:
                pass

        return


# return  # was bare module-level return

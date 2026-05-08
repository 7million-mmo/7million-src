# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\AlarmLevelWidget.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from proto.gui.Frame import Frame
from proto.gui.Graphics2D import emptyFrame, textureFrame
from proto.gui.OrderedGeom import OrderedGeom
from proto.engine.SoundSource import SoundSource
from proto.framework.Configurable import Configurable
from proto.framework.pcast import cast
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName, finishAllPendingIntervals

class AlarmLevelWidgetBase(Frame, SoundSource):

    def __init__(self, name=None, **kwds):
        self.currentLevel = None
        self.levelAnimation = None
        if self.geom:
            Frame.__init__(self, name, geom=self.geom, numStates=len(self.geom), **kwds)
        else:
            Frame.__init__(self, name, geom=None, **kwds)
        self.initialiseoptions(AlarmLevelWidgetBase)
        if self.geom:
            self.maxLevel = len(self.geom) - 1
        if self.effectTexture:
            self.effectTexture = self.effectTexture.copyTo(self)
            self.effectTexture.hide()
        self.update(0, False)
        return

    def destroy(self):
        self.__finishIntervals()
        finishAllPendingIntervals(self)
        Frame.destroy(self)
        return

    def __finishIntervals(self):
        if self.levelAnimation:
            self.levelAnimation.finish()
            self.levelAnimation = None
        return

    def update(self, level, playAnimation=True):
        if self.maxLevel is not None:
            levelStep = float(self.maxLevel) / self.steps
            level = int(level / levelStep)
        level = min(max(level, 0), self.steps)
        if self.geom:
            self.guiItem.setState(level)
        if level > 0 and level > self.currentLevel and playAnimation:
            self.playSound(str(level))
        if self.currentLevel != level:
            if playAnimation:
                if level > self.currentLevel:
                    if self.levelUpAnimationIntervalMaker and self.effectTexture:
                        self.__finishIntervals()
                        self.effectTexture.show()
                        self.levelAnimation = self.levelUpAnimationIntervalMaker.interval(self.effectTexture)
                        self.levelAnimation.start()
                elif level < self.currentLevel:
                    if self.levelDownAnimationIntervalMaker and self.effectTexture:
                        self.__finishIntervals()
                        self.effectTexture.show()
                        self.levelAnimation = self.levelDownAnimationIntervalMaker.interval(self.effectTexture)
                        self.levelAnimation.start()
        self.currentLevel = level
        if self.geom:
            self['geom'] = self.geom
        return


class AlarmLevelWidgetClone(AlarmLevelWidgetBase):

    def __init__(self, alarmLevelWidget, name=None):
        self.frameKwds = alarmLevelWidget.frameKwds
        self.steps = alarmLevelWidget.steps
        self.maxLevel = alarmLevelWidget.maxLevel
        self.effectTexture = alarmLevelWidget.effectTexture
        self.levelUpAnimationIntervalMaker = alarmLevelWidget.levelUpAnimationIntervalMaker
        self.levelDownAnimationIntervalMaker = alarmLevelWidget.levelDownAnimationIntervalMaker
        self.geom = alarmLevelWidget.geom
        AlarmLevelWidgetBase.__init__(self, name, **self.frameKwds)
        self.initialiseoptions(AlarmLevelWidgetClone)
        return


class AlarmLevelWidget(AlarmLevelWidgetBase, Configurable):

    def __init__(self, name=None, configPath=None, **kwds):
        self.frameKwds = kwds
        self.steps = 5
        self.maxLevel = None
        self.effectTexture = None
        self.levelUpAnimationIntervalMaker = None
        self.levelDownAnimationIntervalMaker = None
        self.geom = None
        Configurable.__init__(self, configPath)
        textures = self.pop('baseTexture', None)
        numStates = None
        if textures:
            order = cast(self.pop('baseTextureOrder', None))
            self.geom = OrderedGeom(textures, suffixOrder=order).geom
        self.initialize()
        AlarmLevelWidgetBase.__init__(self, name, **self.frameKwds)
        self.initialiseoptions(AlarmLevelWidget)
        return

    def setSteps(self, steps):
        self.steps = steps
        return

    def setMaxLevel(self, maxLevel):
        self.maxLevel = maxLevel
        return

    def setEffectTexture(self, textureParams):
        self.effectTexture = textureFrame(textureParams[2], pos=(textureParams[0], textureParams[1]))
        self.effectTexture.detachNode()
        return

    def loadAlarmLevelUpAnimationIntervalData(self, data):
        self.levelUpAnimationIntervalMaker = SimpleInterval(buildIntervalName(self, 'levelUp'), data)
        return

    def loadAlarmLevelDownAnimationIntervalData(self, data):
        self.levelDownAnimationIntervalMaker = SimpleInterval(buildIntervalName(self, 'levelDown'), data)
        return


# return  # was bare module-level return

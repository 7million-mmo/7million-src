# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\StandardInfoDescriptionMixIn.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from panda3d.core import Vec2, TextPropertiesManager, TextProperties
from direct.interval.IntervalGlobal import Parallel, Sequence, Func
from proto.framework.TextCatalog import TextCatalog
from proto.gui.Graphics2D import emptyFrame, textureFrame
from client.libs.minigames.core.MiniGameDisplay import MiniGameDisplay
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName, finishAllPendingIntervals

class StandardInfoDescriptionMixIn:

    def __init__(self):
        self.__prepared = False
        self.__interval = None
        self.descriptionArrow = None
        self.descriptionArrowPos = Vec2(0, 0)
        self.descriptionArrowAnimation = None
        self.descriptionFadeOutAnimation = None
        self.descriptionTextId = 0
        return

    def destroy(self):
        finishAllPendingIntervals(self)
        return

    def __prepare(self):
        if self.descriptionArrow:
            self.descriptionArrow = textureFrame(self.descriptionArrow, pos=self.descriptionArrowPos, parent=self.frame)
        self.descriptionText = MiniGameDisplay(self.path, section='DescriptionText')
        self.descriptionText.reparentTo(self.frame, 1)
        self.__prepared = True
        return

    def __stash(self):
        if self.descriptionArrow:
            self.descriptionArrow.stash()
        self.descriptionText.stash()
        return

    def __unstash(self):
        if self.descriptionArrow:
            self.descriptionArrow.unstash()
        self.descriptionText.unstash()
        return

    def loadDescriptionArrowAnimationData(self, data):
        self.descriptionArrowAnimation = SimpleInterval(buildIntervalName(self, 'arrowAnimation'), data)
        return

    def loadDescriptionFadeOutAnimationData(self, data):
        self.descriptionFadeOutAnimation = SimpleInterval(buildIntervalName(self, 'fadeOut'), data)
        return

    def setDescriptionArrow(self, texture):
        self.descriptionArrow = texture
        return

    def setDescriptionArrowPos(self, pos):
        self.descriptionArrowPos = pos
        return

    def setDescriptionTextId(self, textId):
        self.descriptionTextId = textId
        return

    def __finishInterval(self):
        if self.__interval:
            self.__interval.finish()
            self.__interval = None
        return

    def describe(self, state, fade=False, callback=None, descriptionTextId=None, **args):
        if not self.__prepared:
            self.__prepare()
        self.__finishInterval()
        if not state:
            if fade and self.descriptionFadeOutAnimation:
                if callback:
                    callback = Sequence(Func(self.__stash), Func(callback))
                else:
                    callback = Sequence(Func(self.__stash))
                intervals = []
                intervals.append(self.descriptionFadeOutAnimation.interval(self.descriptionText.frame))
                if self.descriptionArrow:
                    intervals.append(self.descriptionFadeOutAnimation.interval(self.descriptionArrow))
                self.__interval = Sequence(Parallel(*intervals), callback, name=buildIntervalName(self, 'describe'))
                self.__interval.start()
            else:
                self.__stash()
                if callback:
                    callback()
        elif descriptionTextId is None:
            descriptionTextId = self.descriptionTextId
        if args:
            self.descriptionText.setText(TextCatalog.getClienttext(descriptionTextId, decodeStringEscape=True, **args))
        else:
            self.descriptionText.setText(TextCatalog.getClienttext(descriptionTextId, decodeStringEscape=True))
        self.__unstash()
        if self.descriptionArrowAnimation and self.descriptionArrow:
            self.__interval = self.descriptionArrowAnimation.interval(self.descriptionArrow)
            self.__interval.loop()
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\Score.pyo
# Compiled at: 2009-12-01 03:22:38
from panda3d.core import Vec3, Vec4
from client.libs.minigames.core.MiniGameDisplay import MiniGameDisplay
from client.libs.minigames.core.BlinkerMixin import BlinkerMixin

class Score(MiniGameDisplay, BlinkerMixin):

    def __init__(self, configPath):
        self.blinkColorOff = Vec4(0, 0, 0, 1)
        self.blinkColorOn = Vec4(1, 1, 0, 1)
        MiniGameDisplay.__init__(self, configPath)
        BlinkerMixin.__init__(self)
        self.update(0)
        return

    def reparentTo(self, parent, priority):
        if self.geom:
            self.geom.reparentTo(parent, priority)
            self.geom.setPos(self.frame.getPos())
        self.frame['geom'] = None
        BlinkerMixin.reparentTo(self, parent, priority)
        BlinkerMixin.setOverlayPos(self, self.frame.getPos())
        MiniGameDisplay.reparentTo(self, parent, priority)
        return

    def update(self, score):
        self.frame['text'] = '%06d' % score
        return

    def infoScreenBlinkCallback(self, blinkOn):
        if blinkOn:
            self.frame['text_fg'] = self.blinkColorOn
        else:
            self.frame['text_fg'] = self.blinkColorOff
        return

    def infoScreenBlinkStart(self):
        if self.blinkGeom:
            self.blinkGeom.reparentTo(self.frame)
        return

    def infoScreenBlinkReset(self):
        self.frame['text_fg'] = Vec4(1, 1, 1, 1)
        if self.blinkGeom:
            self.blinkGeom.detachNode()
        return

    def setBlinkColorOn(self, color):
        self.blinkColorOn = color
        return

    def setBlinkColorOff(self, color):
        self.blinkColorOff = color
        return

    def _onIntervalFinish(self):
        self.overlay.hide()
        BlinkerMixin._onIntervalFinish(self)
        return


# return  # was bare module-level return

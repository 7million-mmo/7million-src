# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\ProgressBar.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from direct.gui.DirectGui import *
from proto.gui.Graphics2D import *
from proto.gui.OrderedGeom import OrderedGeom

class ProgressBar:

    def __init__(self, textureModelConfigPath, pos, length, order={}, **kwds):
        self.state = 0
        self.length = length
        self.geoms = OrderedGeom(textureModelConfigPath, order).asTuple()
        self.frame = DirectFrame(relief=None, geom=self.geoms[0], pos=v2t3(pos), **kwds)
        self.scaleX = False
        self.scaleY = False
        if self.geoms[0]:
            bounds = self.geoms[0].getTightBounds()
            currentDimension = bounds[1] - bounds[0]
            if currentDimension.getX() == 1:
                self.scaleX = True
            if currentDimension.getZ() == 1:
                self.scaleY = True
        self.update(0.0)
        return

    def reparentTo(self, parent, priorty):
        self.frame.reparentTo(parent, priorty)
        return

    def setState(self, state):
        self.state = min(max(state, 0), len(self.geoms) - 1)
        if self.frame:
            self.frame['geom'] = self.geoms[self.state]
        return

    def getState(self):
        return self.state

    def update(self, progress):
        if progress < 0:
            logging.warning('Negative progress (%s) passed in - clamped to 0.0', progress)
            progress = 0.0
        if progress > 1:
            logging.warning('Too big progress (%s) passed in - clamped to 1.0', progress)
            progress = 1.0
        if self.scaleX:
            self.frame.setScale(float(self.length) * float(progress), 1, 1)
        if self.scaleY:
            self.frame.setScale(1, 1, float(self.length) * float(progress))
        return


# return  # was bare module-level return

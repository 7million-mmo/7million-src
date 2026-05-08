# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\VisualEffectPinUp.pyo
# Compiled at: 2009-12-01 03:22:36
from panda3d.core import NodePath
from direct.interval.FunctionInterval import Func
from direct.interval.FunctionInterval import Wait
from direct.interval.MetaInterval import Sequence
from proto.engine.TextureModel import TextureModel
from client.libs.minigames.effects.VisualEffectBase import VisualEffectBase
from client.libs.minigames.core.MiniGameCell import MiniGameCell

class VisualEffectPinUp(VisualEffectBase):

    def __init__(self, configPath):
        self.pinUpGeom = None
        self.animNodePath = None
        VisualEffectBase.__init__(self, configPath)
        return

    def apply(self, game, func, cell, withSound=True):
        duration = 0
        np = NodePath('PinUpEffect')
        if self.pinUpGeom:
            (self.animNodePath, duration) = MiniGameCell.prepareAnimState(self.pinUpGeom, np)
        np.reparentTo(cell)
        np.setBin('gui-popup', 0)
        if withSound:
            return Sequence(Func(self.playSound, 'apply'), Wait(duration), Func(self.finished, func, cell))
        else:
            return Sequence(Wait(duration), Func(self.finished, func, cell))
        return

    def finished(self, func, cell):
        if self.animNodePath:
            self.animNodePath.hide()
        if func:
            func()
        return

    def destroy(self):
        VisualEffectBase.destroy(self)
        if self.pinUpGeom:
            self.pinUpGeom.removeNode()
            self.pinUpGeom = None
        if self.animNodePath:
            self.animNodePath.removeNode()
            self.animNodePath = None
        return

    def setPinUpGeom(self, data):
        pinUpGeom = TextureModel(data)
        if pinUpGeom:
            sequenceNodes = pinUpGeom.findAllMatches('**/+SequenceNode')
            if sequenceNodes:
                self.pinUpGeom = sequenceNodes[0]
        return


# return  # was bare module-level return

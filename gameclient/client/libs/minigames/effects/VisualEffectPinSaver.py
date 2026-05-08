# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\VisualEffectPinSaver.pyo
# Compiled at: 2009-12-01 03:22:36
import random
from panda3d.core import NodePath, Vec3
from direct.interval.FunctionInterval import Func
from direct.interval.FunctionInterval import Wait
from direct.interval.MetaInterval import Sequence
from direct.interval.MetaInterval import Parallel
from direct.interval.LerpInterval import LerpPosInterval
from proto.engine.TextureModel import TextureModel
from client.libs.minigames.effects.VisualEffectBase import VisualEffectBase
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName
from client.libs.minigames.core.MiniGameCell import MiniGameCell

class VisualEffectPinSaver(VisualEffectBase):

    def __init__(self, configPath):
        self.timeOffset = 0
        self.dropDurationPerLine = 0
        self.pinFallHeight = 0
        self.pinFallDuration = 0
        self.pinSaverGeom = None
        self.animNodePath = None
        VisualEffectBase.__init__(self, configPath)
        return

    def setTimeOffset(self, timeOffset):
        self.timeOffset = timeOffset
        return

    def setDropDurationPerLine(self, dropDurationPerLine):
        self.dropDurationPerLine = dropDurationPerLine
        return

    def setPinFallHeight(self, height):
        self.pinFallHeight = height
        return

    def setPinFallDuration(self, duration):
        self.pinFallDuration = duration
        return

    def apply(self, game, func, cell, pincell, newCellList, withSound=True):
        idxList = sorted([index for (index, type) in newCellList], reverse=True)
        intervals = []
        duration = 0
        np = NodePath('PinUpEffect')
        if self.pinSaverGeom:
            (self.animNodePath, duration) = MiniGameCell.prepareAnimState(self.pinSaverGeom, np)
        np.reparentTo(cell)
        np.setBin('gui-popup', 0)
        if pincell is not None:
            for (i, cellIdx) in enumerate(idxList):
                cell = game.grid[cellIdx]
                if cell is not None:
                    endPos = cell.getPos()
                    (x, y) = game.grid.indexToXY(cellIdx)
                    startPos = endPos - Vec3(0, 0, game.grid.cellSizeY) * (y + 1)
                    cell.setPos(startPos)
                    intervals.append(Sequence(Wait(i * self.timeOffset), LerpPosInterval(cell, (y + 1) * self.dropDurationPerLine, endPos, blendType='easeIn')))

            pincell['geom'] = game.pinDisplay.cellFactory.cells[game.pinDisplay.pinSolvedStoneType]
            (x, y) = game.pinDisplay.pins.indexToXY(pincell.cellIndex)
            endpos = pincell.getPos() + Vec3(0, 0, (game.grid.height - y - 1) * game.grid.cellSizeY + self.pinFallHeight)
            intervals.append(LerpPosInterval(pincell, self.pinFallDuration, endpos, blendType='easeIn'))
            intervals.append(Wait(duration))
        if withSound:
            return Sequence(Func(self.playSound, 'apply'), Parallel(*intervals), Func(game.disableStoneClipping), Func(game.updatePinDisplay), Func(self.finished, func))
        else:
            return Sequence(Parallel(*intervals), Func(game.disableStoneClipping), Func(game.updatePinDisplay), Func(self.finished, func))
        return

    def finished(self, func):
        if self.animNodePath:
            self.animNodePath.hide()
        if func:
            func()
        return

    def setPinSaverGeom(self, data):
        pinSaverGeom = TextureModel(data)
        if pinSaverGeom:
            sequenceNodes = pinSaverGeom.findAllMatches('**/+SequenceNode')
            if sequenceNodes:
                self.pinSaverGeom = sequenceNodes[0]
                self.pinSaverGeom.setClipPlaneOff(10)
        return


# return  # was bare module-level return

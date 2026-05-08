# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\VisualEffectJoker.pyo
# Compiled at: 2009-12-01 03:22:36
from direct.interval.FunctionInterval import Func
from direct.interval.FunctionInterval import Wait
from direct.interval.MetaInterval import Sequence
from direct.interval.MetaInterval import Parallel
from direct.interval.LerpInterval import LerpPosInterval
from client.libs.network.ProtocolDatatypes import BYTE_MAX
from proto.engine.TextureModel import TextureModel
from client.libs.minigames.effects.VisualEffectBase import VisualEffectBase
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName

class VisualEffectJoker(VisualEffectBase):

    def __init__(self, configPath):
        self.moveTime = 0.0
        VisualEffectBase.__init__(self, configPath)
        return

    def apply(self, securityHackerGame, func, cellIndex, stoneType, cellIndexAux, withSound=True):
        fromPos = None
        if cellIndexAux != BYTE_MAX:
            wrongStone = securityHackerGame.grid[cellIndexAux]
            if wrongStone:
                fromPos = wrongStone.getPos()
                securityHackerGame.chooseBar.addStone(stoneType - 1)
                securityHackerGame.grid.removeCell(cellIndexAux, destroy=True)
                securityHackerGame.addEmptyCell(cellIndexAux)
        securityHackerGame.addStone(stoneType, cellIndex, sendMsg=False)
        newStone = securityHackerGame.grid[cellIndex]
        returnInterval = Func(func)
        if newStone:
            toPos = newStone.getPos()
            if fromPos is None:
                fromPos = securityHackerGame.chooseBar.getCellPosition(stoneType - 1)
                fromPos = newStone.getParent().getRelativePoint(securityHackerGame.chooseBar.gridFrame, fromPos)
            newStone.setPos(fromPos)
            returnInterval = Sequence(LerpPosInterval(newStone, self.moveTime, toPos, blendType='easeIn'), Func(func))
        return returnInterval

    def setMoveTime(self, data):
        self.moveTime = data
        return


# return  # was bare module-level return

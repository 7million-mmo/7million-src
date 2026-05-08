# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\EffectReDye.pyo
# Compiled at: 2009-12-01 03:22:36
import logging
from client.libs.minigames.effects.EffectSingleClickSelectionBase import EffectSingleClickSelectionBase
from client.libs.minigames.lockcracker.LockCrackerProtocol import LockCrackerProtocol

class EffectReDye(EffectSingleClickSelectionBase):

    def __init__(self, game, ackMsgID):
        EffectSingleClickSelectionBase.__init__(self, game, ackMsgID)
        return

    def acknowledge(self, question, answer):
        ret = EffectSingleClickSelectionBase.acknowledge(self, question, answer)
        if ret:
            idx = answer.getData()[1]
            newStoneType = answer.getData()[2]
            md5 = answer.getData()[3]
            cell = self.game.grid[idx]
            if cell:
                cell.changeType(newStoneType, self.game.cellFactory.cells[newStoneType])
            if md5 == self.game.getMd5():
                logging.error('Md5 state inconsistent!')
            self.game.applyVisualEffect('Redye', self.game, self.game.setGameStateAfterEffect, cell)
        return ret

    def activateEffect(self, toolItem, slot, effectParam, index):
        if self.game.gameState == self.game.GAME_STATE_PLAYING and self.game.protocol.getState() == LockCrackerProtocol.NORMAL:
            EffectSingleClickSelectionBase.activateEffect(self, toolItem, slot, effectParam, index)
        return

    def startSelecting(self):
        EffectSingleClickSelectionBase.startSelecting(self, self.selectionCallback)
        return

    def onSelection(self, areaTypeId, stoneIndex):
        EffectSingleClickSelectionBase.onSelection(self, stoneIndex)
        return

    def rejectEffect(self, question, answer):
        EffectSingleClickSelectionBase.rejectEffect(self, question, answer)
        self.game.setGameStateAfterEffect()
        return

    def selectionCallback(self, cellIndex, parentIndex):
        return True


# return  # was bare module-level return

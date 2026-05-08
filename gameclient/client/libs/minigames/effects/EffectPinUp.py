# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\EffectPinUp.pyo
# Compiled at: 2009-12-01 03:22:36
import logging
from client.libs.minigames.effects.EffectSingleClickSelectionBase import EffectSingleClickSelectionBase
from client.libs.minigames.lockcracker.LockCrackerProtocol import LockCrackerProtocol

class EffectPinUp(EffectSingleClickSelectionBase):

    def __init__(self, game, ackMsgID):
        EffectSingleClickSelectionBase.__init__(self, game, ackMsgID)
        return

    def acknowledge(self, question, answer):
        ret = EffectSingleClickSelectionBase.acknowledge(self, question, answer)
        if ret and not self.game.hasBeenClosed:
            idx = answer.getData()[1]
            md5 = answer.getData()[2]
            self.game.boardPins.addNewCell(self.game.pinStoneType, idx - self.game.grid.width)
            oldPin = self.game.boardPins[idx]
            self.game.boardPins[idx] = None
            if oldPin:
                oldPin.destroy()
            if md5 == self.game.getMd5():
                logging.error('Md5 state inconsistent!')
            self.game.applyVisualEffect('PinUp', self.game, self.game.setGameStateAfterEffect, self.game.grid[idx])
        return ret

    def activateEffect(self, toolItem, slot, effectParam, index):
        if self.game.gameState == self.game.GAME_STATE_PLAYING and self.game.protocol.getState() == LockCrackerProtocol.NORMAL:
            EffectSingleClickSelectionBase.activateEffect(self, toolItem, slot, effectParam, index)
        return

    def startSelecting(self):
        EffectSingleClickSelectionBase.startSelecting(self, self.selectionCallback)
        return

    def onSelection(self, areaTypeId, stoneIndex):
        if self.isCellValidForPinUp(stoneIndex):
            EffectSingleClickSelectionBase.onSelection(self, stoneIndex)
            return True
        else:
            self.startSelecting()
            self.game.selectArea(0, stoneIndex)
            return False
        return

    def rejectEffect(self, question, answer):
        EffectSingleClickSelectionBase.rejectEffect(self, question, answer)
        self.game.setGameStateAfterEffect()
        return

    def selectionCallback(self, cellIndex, parentIndex):
        if self.isCellValidForPinUp(cellIndex):
            return True
        elif cellIndex == parentIndex:
            marker = self.game.effectMarker.get(self.effectName + '_negative')
            if marker is not None:
                self.game.grid[cellIndex].select(marker)
        return False

    def isCellValidForPinUp(self, cellIndex):
        return cellIndex >= self.game.grid.width and self.game.grid[cellIndex - self.game.grid.width] != None and self.game.boardPins[cellIndex] != None and self.game.boardPins[cellIndex].stoneType != self.game.pinPenaltyStoneType


# return  # was bare module-level return

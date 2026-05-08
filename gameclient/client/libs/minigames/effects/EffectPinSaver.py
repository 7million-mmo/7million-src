# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\EffectPinSaver.pyo
# Compiled at: 2009-12-01 03:22:36
import logging
from client.libs.minigames.effects.EffectSingleClickSelectionBase import EffectSingleClickSelectionBase
from client.libs.minigames.lockcracker.LockCrackerProtocol import LockCrackerProtocol

class EffectPinSaver(EffectSingleClickSelectionBase):

    def __init__(self, game, ackMsgID):
        EffectSingleClickSelectionBase.__init__(self, game, ackMsgID)
        return

    def acknowledge(self, question, answer):
        ret = EffectSingleClickSelectionBase.acknowledge(self, question, answer)
        if ret and not self.game.hasBeenClosed:
            pinRemoveIdx = answer.getData()[1]
            newCells = answer.getData()[2]
            md5 = answer.getData()[3]
            removedPin = self.game.boardPins.removeCell(pinRemoveIdx, destroy=False)
            self.game.boardPins[pinRemoveIdx] = None
            for (cellIdx, newStoneType) in newCells:
                self.game.grid.addNewCell(newStoneType, cellIdx, clickCallback=self.game.clickHandler, releaseCallback=self.game.releaseHandler, withinCallback=self.game.withinHandler, withoutCallback=self.game.withoutHandler)

            gameMd5 = self.game.getMd5()
            if md5 != gameMd5:
                logging.error('PinSaver: Md5 state inconsistent! Client: %s, Server %s', gameMd5, md5)
            self.game.applyVisualEffect('PinSaver', self.game, self.game.setGameStateAfterEffect, self.game.grid[pinRemoveIdx], removedPin, newCells)
        return ret

    def activateEffect(self, toolItem, slot, effectParam, index):
        if self.game.gameState == self.game.GAME_STATE_PLAYING and self.game.protocol.getState() == LockCrackerProtocol.NORMAL:
            EffectSingleClickSelectionBase.activateEffect(self, toolItem, slot, effectParam, index)
            self.game.enableStoneClipping()
        return

    def cancelEffect(self):
        self.game.disableStoneClipping()
        return EffectSingleClickSelectionBase.cancelEffect(self)

    def startSelecting(self):
        EffectSingleClickSelectionBase.startSelecting(self, self.selectionCallback)
        return

    def onSelection(self, areaTypeId, stoneIndex):
        if self.isCellValidForPinSaver(stoneIndex):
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
        if self.isCellValidForPinSaver(cellIndex):
            return True
        elif cellIndex == parentIndex:
            marker = self.game.effectMarker.get(self.effectName + '_negative')
            if marker is not None:
                self.game.grid[cellIndex].select(marker)
        return False

    def isCellValidForPinSaver(self, cellIndex):
        return self.game.boardPins[cellIndex] != None and self.game.boardPins[cellIndex].stoneType == self.game.pinStoneType


# return  # was bare module-level return

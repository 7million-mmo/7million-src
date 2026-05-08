# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\EffectSelectionBase.pyo
# Compiled at: 2009-12-01 03:22:36
import logging
from proto.framework.Service import Command
from client.libs.minigames.effects.EffectBase import EffectBase
from client.libs.network.Message import MessageOutWithAnswer
from client.libs.network.Protocol import useToolbagItemMsg
from client.libs.network.ProtocolDatatypes import Byte, Int

class EffectSelectionBase(EffectBase):

    def __init__(self, game, ackMsgID=None):
        EffectBase.__init__(self, game, ackMsgID)
        self.allowCanceling = False
        self.cellIndices = None
        return

    def activateEffect(self, toolItem, slot, effectParams, index):
        EffectBase.activateEffect(self, toolItem, slot, effectParams, index)
        self.slot.highlight(True)
        self.allowCanceling = True
        self.game.startSelecting(2, self.onSelection)
        return

    def onSelection(self, cellIndices):
        self.slot.highlight(False)
        self.cellIndices = cellIndices
        self.oldTypes = []
        for cell in self.game.grid:
            self.oldTypes.append(cell.stoneType)

        self.allowCanceling = False
        cellindex0 = Int(cellIndices[0])
        cellindex1 = Int(cellIndices[1])
        cellindices = (cellindex1 << 8) + cellindex0
        self.game.activateEffectCallback(self)
        MessageOutWithAnswer(self.game.answerDispatcher, useToolbagItemMsg, Byte(self.activationIndex), Int(cellindices))
        return

    def acknowledge(self, question, answer):
        if not EffectBase.acknowledge(self, question, answer):
            return False
        return True

    def rejectEffect(self, question, answer):
        if EffectBase.rejectEffect(self, question, answer):
            if not self.allowCanceling:
                self.game.rejectEffectCallback(self)
        return

    def cancelEffect(self):
        if EffectBase.cancelEffect(self):
            self.slot.highlight(False)
            self.game.stopMarking()
            self.game.stopSelecting()
            return True
        else:
            return False
        return

    def canBeCanceled(self):
        return self.allowCanceling


# return  # was bare module-level return

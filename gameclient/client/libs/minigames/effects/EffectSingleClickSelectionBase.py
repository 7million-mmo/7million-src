# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\EffectSingleClickSelectionBase.pyo
# Compiled at: 2009-12-01 03:22:36
from client.libs.network.Message import MessageOutWithAnswer
from client.libs.minigames.effects.EffectBase import EffectBase
from client.libs.network.Protocol import useToolbagItemMsg
from client.libs.network.ProtocolDatatypes import Byte, Int

class EffectSingleClickSelectionBase(EffectBase):

    def __init__(self, game, ackMsgID):
        EffectBase.__init__(self, game, ackMsgID)
        self.allowCanceling = False
        return

    def activateEffect(self, toolItem, slot, effectParam, index):
        EffectBase.activateEffect(self, toolItem, slot, effectParam, index)
        self.slot.highlight(True)
        self.allowCanceling = True
        self.startSelecting()
        return

    def startSelecting(self, selectionCallback=None, markingColorScaleCallback=None):
        self.game.startSelecting(self.onSelection, selectionCallback, self.effectName, markingColorScaleCallback=markingColorScaleCallback)
        return

    def onSelection(self, stoneIndex):
        self.slot.highlight(False)
        MessageOutWithAnswer(self.game.answerDispatcher, useToolbagItemMsg, Byte(self.activationIndex), Int(stoneIndex))
        return

    def acknowledge(self, question, answer):
        ret = EffectBase.acknowledge(self, question, answer)
        if not ret:
            self.game.finishRunningEffect()
        return ret

    def rejectEffect(self, question, answer):
        self.game.finishRunningEffect()
        return EffectBase.rejectEffect(self, question, answer)

    def cancelEffect(self):
        if EffectBase.cancelEffect(self):
            self.slot.highlight(False)
            self.game.stopSelecting()
            self.game.finishRunningEffect()
            return True
        else:
            return False
        return

    def canBeCanceled(self):
        return self.allowCanceling


# return  # was bare module-level return

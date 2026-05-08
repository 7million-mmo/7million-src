# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\EffectBase.pyo
# Compiled at: 2009-12-01 03:22:36
import logging
from client.libs.network.Protocol import useToolbagItemMsg

class EffectBase:

    def __init__(self, game, ackMsgID=None):
        self.game = game
        self.__resetParams()
        self.toolItem = None
        self.slot = None
        self.ackMsgID = ackMsgID
        return

    def destroy(self):
        self.game = None
        self.__resetParams()
        self.toolItem = None
        self.slot = None
        return

    def __resetParams(self):
        self.activationParam = None
        self.activationIndex = -1
        return

    def activateEffect(self, toolItem, slot, effectParams, activationIndex):
        self.effectParams = effectParams
        self.activationIndex = activationIndex
        self.toolItem = toolItem
        self.slot = slot
        return

    def acknowledge(self, question, answer):
        self.__resetParams()
        if question.getID() != useToolbagItemMsg:
            logging.error('acknowledge - got wrong answer - questionId != useToolbagItemMsg (%d, %d)', question.getID(), useToolbagItemMsg)
            return False
        if self.toolItem and self.slot is not None:
            self.toolItem.use(self.slot, self.effectParams.get('duration'))
        else:
            logging.error('acknowledge - toolItem or Slot is invalid (%s, %s)', self.toolItem, self.slot)
            return False
        if self.ackMsgID and answer.getID() != self.ackMsgID:
            logging.error('acknowledge - got wrong answer MessageId (%d, %d)', answer.getID(), self.ackMsgID)
            return False
        return True

    def rejectEffect(self, question, answer):
        self.__resetParams()
        return True

    def cancelEffect(self):
        if self.canBeCanceled:
            self.__resetParams()
            return True
        else:
            return False
        return

    def canBeCanceled(self):
        return False


# return  # was bare module-level return

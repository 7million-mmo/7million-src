# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\EffectJoker.pyo
# Compiled at: 2009-12-01 03:22:36
from client.libs.network.Message import MessageOutWithAnswer
from client.libs.minigames.effects.EffectSecurityHackerSelectionBase import EffectSecurityHackerSelectionBase
from client.libs.network.Protocol import useToolbagItemMsg
from client.libs.network.ProtocolDatatypes import Byte, Int

class EffectJoker(EffectSecurityHackerSelectionBase):

    def __init__(self, game, ackMsgID):
        EffectSecurityHackerSelectionBase.__init__(self, game, ackMsgID)
        return

    def acknowledge(self, question, answer):
        ret = EffectSecurityHackerSelectionBase.acknowledge(self, question, answer)
        if ret:
            self.game.applyVisualEffect('Joker', self.game, self.game.finishRunningEffect, answer.getData()[1], answer.getData()[2], answer.getData()[3])
        return ret


# return  # was bare module-level return

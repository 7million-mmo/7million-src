# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\EffectAlarmLevelManipulator.pyo
# Compiled at: 2009-12-01 03:22:36
from client.libs.network.Message import MessageOutWithAnswer
from client.libs.minigames.effects.EffectBase import EffectBase
from client.libs.network.Protocol import useToolbagItemMsg, miniGameAlarmLevelManipulatorEffectAckMsg
from client.libs.network.ProtocolDatatypes import Byte, Int

class EffectAlarmLevelManipulator(EffectBase):

    def __init__(self, game):
        EffectBase.__init__(self, game, miniGameAlarmLevelManipulatorEffectAckMsg)
        return

    def activateEffect(self, toolItem, slot, effectParams, index):
        EffectBase.activateEffect(self, toolItem, slot, effectParams, index)
        MessageOutWithAnswer(self.game.answerDispatcher, useToolbagItemMsg, Byte(index), Int(0))
        return

    def acknowledge(self, question, answer):
        ret = EffectBase.acknowledge(self, question, answer)
        if ret:
            self.game.applyVisualEffect('AlarmLevelManipulator', self.game, answer.getData()[1], self.slot)
        return ret


# return  # was bare module-level return

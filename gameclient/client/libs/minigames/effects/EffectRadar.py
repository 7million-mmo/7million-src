# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\EffectRadar.pyo
# Compiled at: 2009-12-01 03:22:36
from client.libs.network.Message import MessageOutWithAnswer
from client.libs.minigames.effects.EffectBase import EffectBase
from client.libs.network.Protocol import useToolbagItemMsg, securityHackerRadarStateMsg
from client.libs.network.ProtocolDatatypes import Byte, Int
from client.libs.network.Handler import Handler

class EffectRadar(EffectBase):

    def __init__(self, game, ackMsgID):
        self.radarState = None
        self.duration = None
        EffectBase.__init__(self, game, ackMsgID)
        self.game.messageDispatcher.registerHandler(securityHackerRadarStateMsg, Handler(self.radarStateMsgHandler))
        return

    def activateEffect(self, toolItem, slot, effectParam, index):
        self.radarState = None
        self.duration = effectParam.get('duration', None)
        EffectBase.activateEffect(self, toolItem, slot, effectParam, index)
        MessageOutWithAnswer(self.game.answerDispatcher, useToolbagItemMsg, Byte(index), Int(0))
        return

    def radarStateMsgHandler(self, state):
        self.radarState = state
        radarVisuals = self.game.getVisualEffect('Radar')
        if radarVisuals:
            radarVisuals.setVisualizeState(state)
        return

    def acknowledge(self, question, answer):
        ret = EffectBase.acknowledge(self, question, answer)
        if ret:
            self.radarState = None
            self.game.applyVisualEffect('Radar', self.game, None, self.duration)
        return ret


# return  # was bare module-level return

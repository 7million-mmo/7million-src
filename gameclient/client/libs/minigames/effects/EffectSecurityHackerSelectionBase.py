# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\EffectSecurityHackerSelectionBase.pyo
# Compiled at: 2009-12-01 03:22:36
from client.libs.minigames.effects.EffectSingleClickSelectionBase import EffectSingleClickSelectionBase

class EffectSecurityHackerSelectionBase(EffectSingleClickSelectionBase):

    def __init__(self, game, ackMsgID):
        EffectSingleClickSelectionBase.__init__(self, game, ackMsgID)
        self.selectInChooserBar = False
        return

    def startSelecting(self):
        self.game.startSelecting(self.onSelection, None, self.effectName, self.selectInChooserBar)
        return


# return  # was bare module-level return

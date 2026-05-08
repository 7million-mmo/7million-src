# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\VisualEffectScoreEnhancer.pyo
# Compiled at: 2009-12-01 03:22:36
from proto.framework.TextCatalog import TextCatalog
from client.libs.minigames.effects.VisualGenericEffect import VisualGenericEffect

class VisualEffectScoreEnhancer(VisualGenericEffect):

    def __init__(self, configPath):
        VisualGenericEffect.__init__(self, configPath)
        return

    def apply(self, miniGame, points, slot, withSound=True):
        miniGame.score.blinkNow('green')
        VisualGenericEffect.apply(self, miniGame, slot, withSound, points=points)
        return


# return  # was bare module-level return

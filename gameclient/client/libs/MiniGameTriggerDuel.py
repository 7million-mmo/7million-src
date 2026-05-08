# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\MiniGameTriggerDuel.pyo
# Compiled at: 2009-12-01 03:22:38


class MiniGameTriggerDuel:

    def __init__(self, minigameType):
        self.activeMinigameType = minigameType
        return

    def getMiniGameType(self):
        return self.activeMinigameType


# return  # was bare module-level return

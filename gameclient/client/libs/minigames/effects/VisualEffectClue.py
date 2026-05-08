# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\VisualEffectClue.pyo
# Compiled at: 2009-12-01 03:22:36
from direct.interval.FunctionInterval import Func
from direct.interval.FunctionInterval import Wait
from direct.interval.MetaInterval import Sequence
from direct.interval.MetaInterval import Parallel
from proto.engine.TextureModel import TextureModel
from client.libs.minigames.effects.VisualEffectBase import VisualEffectBase
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName

class VisualEffectClue(VisualEffectBase):

    def __init__(self, configPath):
        self.clueAnim = None
        self.clueTime = 0.0
        VisualEffectBase.__init__(self, configPath)
        return

    def apply(self, securityHackerGame, func, indexList, withSound=True):
        parallelList = []
        if self.clueAnim:
            for idx in indexList:
                np = self.clueAnim.instanceTo(securityHackerGame.grid[idx])
                parallelList.append(Sequence(Wait(self.clueTime), Func(np.removeNode)))

        p = Parallel(*parallelList)
        p.start()
        return Func(func)

    def setClueAnim(self, value):
        self.clueAnim = TextureModel(value)
        return

    def setClueTime(self, value):
        self.clueTime = value
        return


# return  # was bare module-level return

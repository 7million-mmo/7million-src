# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\VisualEffectRemoveFuse.pyo
# Compiled at: 2009-12-01 03:22:36
from direct.interval.FunctionInterval import Func
from direct.interval.FunctionInterval import Wait
from direct.interval.MetaInterval import Sequence
from direct.interval.MetaInterval import Parallel
from client.libs.minigames.effects.VisualEffectBase import VisualEffectBase

class VisualEffectRemoveFuse(VisualEffectBase):

    def __init__(self, configPath):
        VisualEffectBase.__init__(self, configPath)
        return

    def apply(self, func, cell, newCell, withSound=True):
        (np, duration) = cell.switchToAnimState(2, loop=False, hide=False)
        if np:
            np.reparentTo(newCell)
            intervals = []
            if withSound:
                intervals.append(Func(self.playSound, 'apply'))
            intervals.append(Wait(duration))
            intervals.append(Func(self.destroy))
            intervals.append(Func(np.removeNode))
            if func:
                intervals.append(Func(func))
            return Sequence(*intervals)
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\casts\TupleCast.pyo
# Compiled at: 2009-12-01 03:22:54
from proto.framework.Caster import Caster, registerCaster
from proto.framework.casts.SequenceCast import SequenceCast

class TupleCast(SequenceCast):

    def __init__(self):
        SequenceCast.__init__(self, tuple, '(', ')', ',')
        return


registerCaster('TupleCast', 'proto.framework.casts.TupleCast')
# return  # was bare module-level return

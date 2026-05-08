# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\casts\PandaPointCast.pyo
# Compiled at: 2009-12-01 03:22:54
from panda3d.core import Point2, Point3, Point4
from proto.framework.Caster import registerCaster
from proto.framework.casts.ScalarCast import ScalarCast

class PandaPointCast(ScalarCast):

    def __init__(self):
        ScalarCast.__init__(self, 'Point', (Point2, Point3, Point4))
        return


registerCaster('PandaPointCast', 'proto.framework.casts.PandaPointCast')
# return  # was bare module-level return

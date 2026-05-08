# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\CustomizableModel.pyo
# Compiled at: 2009-12-01 03:22:48
from proto.engine.Customizable import Customizable

def CustomizableModel(base, configPath):

    class CustomizableModel(base, Customizable):

        def __init__(self, configPath):
            self.base = base
            base.__init__(self, configPath)
            Customizable.__init__(self, configPath)
            return

        def copyTo(self, newParent):
            self.base.copyTo(self, newParent)
            return

    return CustomizableModel(configPath)


# return  # was bare module-level return

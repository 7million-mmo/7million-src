# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\Fog.pyo
# Compiled at: 2009-12-01 03:22:48
from panda3d.core import NodePath
from panda3d.core import Fog as _Fog
from proto.framework.Configurable import Configurable

class Fog(Configurable):

    @staticmethod
    def insert(fog, parent):
        parent.setFog(fog._fogNode)
        return

    @staticmethod
    def remove(fog):
        for i in range(fog._fogNode.getNumParents()):
            fog._fogNode.getParent(i).clearFog()

        return

    def __init__(self, configPath, section='Configuration'):
        Configurable.__init__(self, configPath, section)
        self._fogNode = _Fog(self.pop('name', 'Fog'))
        self.initialize()
        return

    def __getattr__(self, key):
        if '_fogNode' in self.__dict__:
            return getattr(self.__dict__['_fogNode'], key)
        return Configurable.__getattr__(self, key)


# return  # was bare module-level return

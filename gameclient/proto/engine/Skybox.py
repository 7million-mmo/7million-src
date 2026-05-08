# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\Skybox.pyo
# Compiled at: 2009-12-01 03:22:48
from proto.framework.Runnable import Runnable
from proto.engine.StaticModel import StaticModel
from proto.engine.utilities import isModelTransparent, getModelTextures

class Skybox(StaticModel, Runnable):

    def __init__(self, path):
        StaticModel.__init__(self, path)
        Runnable.__init__(self, 15)
        self.setBin('background', 0)
        self.setDepthTest(False)
        self.setLightOff()
        self.activate()
        return

    def activate(self):
        if Runnable.activate(self):
            if base.win:
                base.win.setClearColorActive(False)
        return

    def deactivate(self):
        if Runnable.deactivate(self):
            if base.win:
                base.win.setClearColorActive(True)
        return

    def tick(self, dt):
        self.setPos(camera.getPos(self.getParent()))
        return


# return  # was bare module-level return

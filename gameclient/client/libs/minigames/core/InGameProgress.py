# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\InGameProgress.pyo
# Compiled at: 2009-12-01 03:22:38
from panda3d.core import Vec3
from proto.framework.pcast import cast
from proto.engine.TextureModel import TextureModel
from proto.gui.OrderedGeom import OrderedGeom
from proto.gui.Graphics2D import *
from client.libs.minigames.core.MiniGameDisplay import MiniGameDisplay

class InGameProgress(MiniGameDisplay):

    def __init__(self, configPath):
        self.progressBackground = None
        self.__progressFrameGeom = None
        self.progressFrame = None
        self.progressFrameGeom = None
        self.__progressFrameGeom = None
        self.progressFrameGeomOrder = None
        self.progressFramePos = None
        MiniGameDisplay.__init__(self, configPath, frameType=MiniGameDisplay.CONTAINER_FRAME)
        self.update(0)
        return

    def destroy(self):
        self.progressBackground = None
        if self.progressFrame:
            self.progressFrame.destroy()
            self.progressFrame = None
        MiniGameDisplay.destroy(self)
        return

    def initialize(self):
        MiniGameDisplay.initialize(self)
        if self.progressFrameGeom:
            self.__progressFrameGeom = OrderedGeom(self.progressFrameGeom, self.progressFrameGeomOrder)
            if self.__progressFrameGeom and self.__progressFrameGeom.geom:
                self.progressFrame = DirectFrame(pos=self.progressFramePos, relief=None, geom=self.__progressFrameGeom.geom, numStates=len(self.__progressFrameGeom.geom), suppressMouse=0, state=DGG.NORMAL)
        if self.frame:
            if self.progressBackground:
                self.progressBackground.reparentTo(self.frame)
            if self.progressFrame:
                self.progressFrame.reparentTo(self.frame)
        return

    def __setProgressFrameState(self, state):
        if self.__progressFrameGeom:
            if self.__progressFrameGeom.geom and self.progressFrame and len(self.__progressFrameGeom.geom) > state:
                self.progressFrame.guiItem.setState(state)
        return

    def update(self, floatVal):
        if self.__progressFrameGeom and self.__progressFrameGeom.geom:
            state = int(len(self.__progressFrameGeom.geom) * floatVal)
            self.__setProgressFrameState(state)
        return

    def setProgressBackground(self, data):
        if data:
            self.progressBackground = TextureModel(data)
        return

    def setProgressFrameGeom(self, data):
        self.progressFrameGeom = data
        return

    def setProgressFrameGeomOrder(self, data):
        if data:
            data = cast(data)
            self.progressFrameGeomOrder = data
        return

    def setProgressFramePos(self, data):
        if data:
            self.progressFramePos = data
        return


# return  # was bare module-level return

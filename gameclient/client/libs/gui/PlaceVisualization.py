# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\PlaceVisualization.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from proto.framework.Configurable import Configurable
from proto.engine.TextureModel import TextureModel
from client.libs.minigames.core.SimpleInterval import SimpleInterval
from client.libs.SingleIntervalMixin import SingleIntervalMixin
import client.libs.globalObjects as globalObjects

class PlaceVisualization(Configurable, SingleIntervalMixin):

    def __init__(self, configPath):
        SingleIntervalMixin.__init__(self)
        self.__placeIntervalMaker = None
        self.__icon = None
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def showPlacement(self, icon=None):
        self.finishInterval()
        if not icon:
            icon = self.__icon
        if self.__placeIntervalMaker and icon:
            icon.reparentTo(globalObjects.getBottomRight())
            self.setInterval(self.__placeIntervalMaker.interval(icon), startInterval=True)
        return

    def setIcon(self, configPath):
        self.__icon = TextureModel(configPath)
        return

    def loadPlaceIntervalData(self, data):
        self.__placeIntervalMaker = SimpleInterval(None, data)
        return


# return  # was bare module-level return

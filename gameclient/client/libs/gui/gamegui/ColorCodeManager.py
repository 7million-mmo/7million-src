# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\ColorCodeManager.pyo
# Compiled at: 2009-12-01 03:22:30
from panda3d.core import Vec4
from proto.framework.Configurable import Configurable
from proto.framework.Singleton import Singleton

class ColorCodeManager(Configurable, Singleton):

    @staticmethod
    def getColor(colorCode):
        ccm = ColorCodeManager.getSingleton()
        color = Vec4(1, 1, 1, 1)
        if ccm:
            color = ccm.colorCodes.get(colorCode, ccm.defaultColor)
        return color

    def __init__(self, configPath):
        Singleton.__init__(self)
        self.setDefaultColor(Vec4(1, 1, 1, 1))
        self.loadColorCodesData({})
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def setDefaultColor(self, color):
        self.defaultColor = color
        return

    def loadColorCodesData(self, data):
        self.colorCodes = data
        return


# return  # was bare module-level return

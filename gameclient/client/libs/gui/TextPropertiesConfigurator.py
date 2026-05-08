# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\TextPropertiesConfigurator.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from panda3d.core import Vec4, TextPropertiesManager, TextProperties, TextGraphic
from proto.engine.TextureModel import TextureModel
from proto.framework.Configurable import Configurable

class TextPropertiesConfigurator(Configurable):

    def __init__(self, configPath):
        self.tpMgr = TextPropertiesManager.getGlobalPtr()
        Configurable.__init__(self, configPath)
        return

    def loadFontColorsData(self, data):
        for (key, value) in list(data.items()):
            tp = TextProperties()
            tp.setTextColor(value)
            self.tpMgr.setProperties(key, tp)

        return

    def loadFontScaleData(self, data):
        for (key, value) in list(data.items()):
            tp = TextProperties()
            tp.setGlyphScale(value)
            self.tpMgr.setProperties(key, tp)

        return

    def loadTextIconsData(self, data):
        for (key, value) in list(data.items()):
            icon = None
            frame = None
            if type(value) == type(tuple()) and len(value) == 2:
                icon = TextureModel(value[0])
                frame = value[1]
            else:
                icon = TextureModel(value)
            if icon:
                if frame:
                    tg = TextGraphic()
                    tg.setModel(icon)
                    if isinstance(frame, str):
                        from proto.framework.cast import cast as _cast
                        frame = _cast(frame)
                    tg.setFrame(frame)
                else:
                    tg = icon
                self.tpMgr.setGraphic(key, tg)

        return


# return  # was bare module-level return

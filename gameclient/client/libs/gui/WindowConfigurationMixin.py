# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\WindowConfigurationMixin.pyo
# Compiled at: 2009-12-01 03:22:30
from panda3d.core import Vec4
from proto.gui.FrameTemplate import FrameTemplate

class WindowConfigurationMixin:

    def __init__(self):
        self.templateBorder = None
        self.templateFill = None
        self.closeButton = None
        self.scrollDownButton = None
        self.scrollUpButton = None
        self.decoration = None
        self.decorationPos = (0, 0)
        self.verticalSpacing = 0
        self.horizontalSpacing = 0
        self.verticalBorder = 0
        self.horizontalBorder = 0
        self.windowBorder = (9, 9)
        self.colorFill = Vec4(1, 1, 1, 1)
        return

    def destroy(self):
        if self.templateBorder is not None:
            self.templateBorder.destroy()
            self.templateBorder = None
        if self.templateFill is not None:
            self.templateFill.destroy()
            self.templateFill = None
        self.closeButton = None
        self.scrollDownButton = None
        self.scrollUpButton = None
        self.decoration = None
        return

    def setTemplateBorder(self, configPath):
        self.templateBorder = FrameTemplate(configPath)
        return

    def setTemplateFill(self, configPath):
        self.templateFill = FrameTemplate(configPath)
        return

    def setCloseButton(self, configPath):
        self.closeButton = configPath
        return

    def setDecoration(self, configPath):
        self.decoration = configPath
        return

    def setDecorationPos(self, data):
        self.decorationPos = data
        return

    def setWindowBorder(self, data):
        self.windowBorder = data
        return

    def setHorizontalSpacing(self, data):
        self.horizontalSpacing = data
        return

    def setVerticalSpacing(self, data):
        self.verticalSpacing = data
        return

    def setHorizontalBorder(self, data):
        self.horizontalBorder = data
        return

    def setVerticalBorder(self, data):
        self.verticalBorder = data
        return

    def setScrollDownButton(self, configPath):
        self.scrollDownButton = configPath
        return

    def setScrollUpButton(self, configPath):
        self.scrollUpButton = configPath
        return

    def setColorFill(self, *color):
        if len(color) == 1:
            color = color[0]
        self.colorFill = color
        return

    def setSeperateFill(self, fill):
        self.seperateFill = fill
        return


# return  # was bare module-level return

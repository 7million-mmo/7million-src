# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\StartScreen.pyo
# Compiled at: 2009-12-01 03:22:27
import logging
from proto.framework.Configurable import Configurable
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.MsgBoxMixin import MsgBoxMixin
from client.libs.utilities import getCorrectedPath

class StartScreen(Configurable, GuiBuilder, MsgBoxMixin):

    def __init__(self, configPath):
        GuiBuilder.__init__(self)
        self.setWindowLayout(None)
        Configurable.__init__(self, configPath)
        self.initialize()
        self.buildGuiElements(self.windowLayout)
        MsgBoxMixin.__init__(self)
        return

    def destroy(self):
        MsgBoxMixin.destroy(self)
        GuiBuilder.destroy(self)
        return

    def hide(self):
        for element in self.getRootElements():
            element.stash()

        return

    def show(self):
        for element in self.getRootElements():
            element.unstash()

        return

    def setWindowLayout(self, configPath):
        self.windowLayout = getCorrectedPath(self, configPath)
        return


# return  # was bare module-level return

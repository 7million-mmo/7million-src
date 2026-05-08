# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\CreditsMenu.pyo
# Compiled at: 2009-12-01 03:22:27
from proto.framework.TextCatalog import TextCatalog
from client.libs.gui.dialogs.OptionsMenu import OptionsMenu
from client.libs.gui.MsgBoxMixin import MsgBoxMixin
from client.libs.TutorialManager import TutorialManager
from client.libs.network.Message import MessageOut
from client.libs.network.ProtocolDatatypes import Boolean
from client.libs.network.Protocol import tellIfClientAutoTracksQuestsMsg

class CreditsMenu(OptionsMenu, MsgBoxMixin):

    def __init__(self, closeCallback):
        OptionsMenu.__init__(self, None, closeCallback)
        self.scrollWindow = self.getElementByName('scrollWindow')
        if self.scrollWindow is not None:
            if self.scrollWindow.scrollDownButton is not None:
                self.scrollWindow.scrollDownButton.hide()
            if self.scrollWindow.scrollUpButton is not None:
                self.scrollWindow.scrollUpButton.hide()
            if self.scrollWindow.scrollEndButton is not None:
                self.scrollWindow.scrollEndButton.hide()
            self.scrollWindow.scrollDownButtonPressHandler(None)
        return

    def scrollWindowScrolledHandler(self, value):
        if value >= self.scrollWindow.verticalRange[0]:
            self.doClose()
        return

    def destroy(self):
        self.scrollWindow = None
        OptionsMenu.destroy(self)
        return

    def getLayoutFileName(self):
        return 'data/config/dialogs/creditsMenu_Layout.ini'

    def getOptionValues(self):
        return []

    def getDefaultConstants(self):
        return []

    def okClickHandler(self):
        self.doClose()
        return


# return  # was bare module-level return

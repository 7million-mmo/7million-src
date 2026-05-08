# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\TwitterPinCodeDialog.pyo
# Compiled at: 2009-12-01 03:22:27
import logging, direct.gui.DirectGuiGlobals as DGG
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.gamegui.DialogFactory import DialogFactory

class TwitterPinCodeDialog(GuiBuilder):

    def __init__(self, okHandler, cancelHandler):
        self.okHandler = okHandler
        self.cancelHandler = cancelHandler
        GuiBuilder.__init__(self)
        self.buildGuiElements('data/config/dialogs/twitterPinCode_Layout.ini')
        self.okButton = self.getElementByName('ok')
        self.twitterPinCode = self.getElementByName('twitterPinCode')
        for element in self.getRootElements():
            element.setBin('gui-popup', 0)

        _shade()
        return

    def okClickHandler(self):
        pinCode = self.__pinCode()
        self.destroy()
        self.okHandler(pinCode)
        self.__clearHandlers()
        return

    def cancelClickHandler(self):
        self.destroy()
        self.cancelHandler()
        self.__clearHandlers()
        return

    def destroy(self):
        GuiBuilder.destroy(self)
        _unShade()
        return

    def __clearHandlers(self):
        self.okHandler = None
        self.cancelHandler = None
        return

    def twitterPinCodeTextChangedHandler(self, text):
        self.twitterPinCode.set(text)
        if self.__pinCode():
            self.okButton['state'] = DGG.NORMAL
        else:
            self.okButton['state'] = DGG.DISABLED
        return

    def __pinCode(self):
        return self.twitterPinCode.get()


def _shade():
    df = DialogFactory.getSingleton()
    if df:
        df.shadeWindow()
    return


def _unShade():
    df = DialogFactory.getSingleton()
    if df:
        df.unShadeWindow()
    return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\CharacterDeleteDialog.pyo
# Compiled at: 2009-12-01 03:22:27
import logging, direct.gui.DirectGuiGlobals as DGG
from proto.framework.IndentedFileParser import buildChildLists, parse
from proto.framework.TextCatalog import TextCatalog
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.gamegui.DialogFactory import DialogFactory

class CharacterDeleteDialog(GuiBuilder):

    def __init__(self, deleteHandler):
        GuiBuilder.__init__(self)
        self.buildGuiElements('data/config/dialogs/deleteCharacter_Layout.ini')
        self.okButton = self.getElementByName('ok')
        self.deleteInput = self.getElementByName('deleteInput')
        self.message = self.getElementByName('messageText')
        self.confirmString = TextCatalog.getClienttext('loginFlowDeleteConfirmationString')
        if isinstance(self.confirmString, bytes):
            self.confirmStringLower = self.confirmString.decode('utf8').lower()
        else:
            self.confirmStringLower = self.confirmString.lower()
        self.stash(unshadeWindow=False)
        self.deleteHandler = deleteHandler
        for element in self.getRootElements():
            element.setBin('gui-popup', 0)

        return

    def destroy(self):
        self.deleteHandler = None
        GuiBuilder.destroy(self)
        return

    def unstash(self, name):
        df = DialogFactory.getSingleton()
        if df:
            df.shadeWindow()
        roots = self.getRootElements()
        for element in roots:
            element.unstash()

        if roots:
            roots[0].setPos(-roots[0].getDimensions() / 2)
        if self.okButton is not None:
            self.okButton['state'] = DGG.DISABLED
        if self.deleteInput is not None:
            self.deleteInput.set('')
            self.deleteInput['focus'] = 1
        if self.message is not None:
            self.message['text'] = TextCatalog.getClienttext('loginFlowDeleteCharacter', name=name, confirm=self.confirmString, decodeStringEscape=True)
        return

    def stash(self, unshadeWindow=True):
        if unshadeWindow:
            df = DialogFactory.getSingleton()
            if df:
                df.unShadeWindow()
        GuiBuilder.stash(self)
        return

    def cancelClickHandler(self):
        self.stash()
        return

    def okClickHandler(self):
        self.stash()
        self.deleteHandler()
        return

    def deleteInputTextChangedHandler(self, text):
        if self.okButton is not None:
            if text.lower() == self.confirmStringLower:
                self.okButton['state'] = DGG.NORMAL
            else:
                self.okButton['state'] = DGG.DISABLED
        return


# return  # was bare module-level return

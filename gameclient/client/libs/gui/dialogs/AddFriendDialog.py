# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\AddFriendDialog.pyo
# Compiled at: 2009-12-01 03:22:27
import logging
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.gamegui.DialogFactory import DialogFactory

class AddFriendDialog(GuiBuilder):

    def __init__(self, addFriendHandler):
        GuiBuilder.__init__(self)
        self.buildGuiElements('data/config/dialogs/addFriend_Layout.ini')
        self.okButton = self.getElementByName('ok')
        self.friendNameInput = self.getElementByName('friendNameInput')
        self.message = self.getElementByName('messageText')
        self.stash(unshade=False)
        self.addFriendHandler = addFriendHandler
        for element in self.getRootElements():
            element.setBin('gui-popup', 0)

        return

    def destroy(self):
        self.addFriendHandler = None
        GuiBuilder.destroy(self)
        return

    def unstash(self):
        df = DialogFactory.getSingleton()
        if df:
            df.shadeWindow()
        roots = self.getRootElements()
        for element in roots:
            element.unstash()

        if roots:
            roots[0].setPos(-roots[0].getDimensions() / 2)
        if self.friendNameInput is not None:
            self.friendNameInput.set('')
            self.friendNameInput['focus'] = 1
        return

    def stash(self, unshade=True):
        if unshade:
            df = DialogFactory.getSingleton()
            if df:
                df.unShadeWindow()
        for element in self.getRootElements():
            element.stash()

        if self.friendNameInput is not None:
            self.friendNameInput['focus'] = 0
        return

    def cancelClickHandler(self):
        self.stash()
        return

    def okClickHandler(self):
        self.stash()
        name = ''
        if self.friendNameInput:
            name = self.friendNameInput.get()
        self.addFriendHandler(name)
        return


# return  # was bare module-level return

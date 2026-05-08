# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\CreateGangDialog.pyo
# Compiled at: 2009-12-01 03:22:27
import logging
from panda3d.core import Vec3, Vec4
from proto.framework.TextCatalog import TextCatalog
from client.libs.network.Handler import Handler
from client.libs.network.Message import MessageOut
from client.libs.network.Protocol import createGangMsg, rejectedMsg, acknowledgedMsg
from client.libs.network.ProtocolDatatypes import String
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.MsgBoxMixin import MsgBoxMixin

class CreateGangDialog(GuiBuilder, MsgBoxMixin):

    def __init__(self, answerDispatcher, closeCallback):
        self.closeCallback = closeCallback
        GuiBuilder.__init__(self)
        self.buildGuiElements('data/config/dialogs/createGangDialog_Layout.ini')
        MsgBoxMixin.__init__(self)
        answerDispatcher.registerAnswerHandler(createGangMsg, Handler(self.answerCreateGangHandler))
        return

    def destroy(self):
        GuiBuilder.destroy(self)
        return

    def answerCreateGangHandler(self, question, answer):
        self.enableElements(self.msgBoxDisabledElements)
        if answer.getID() == rejectedMsg:
            self.msgBox(TextCatalog.getScript(answer.getData()[1]))
        elif answer.getID() != acknowledgedMsg:
            logging.error('unknown message answer for createGangMsg! (got %d)', answer.getID())
        else:
            self.doClose(True)
        return

    def doClose(self, created):
        self.destroy()
        if self.closeCallback:
            self.closeCallback(created)
        return

    def getGangName(self):
        return self.getElementByName('gangName').get()

    def __checkGangName(self, gangName):
        if gangName:
            return True
        return False

    def sendCreateGangMsg(self, gangName):
        self.msgBoxDisabledElements = self.disableElements()
        MessageOut(createGangMsg, String(gangName))
        return

    def closeMsgBox(self, buttonId):
        MsgBoxMixin.closeMsgBox(self, buttonId)
        self.getElementByName('gangName').enterText('')
        self.getElementByName('gangName')['focus'] = 1
        return

    def closeButtonClickHandler(self):
        self.cancelClickHandler()
        return

    def cancelClickHandler(self):
        self.doClose(False)
        return

    def okClickHandler(self):
        gangName = self.getGangName()
        if self.__checkGangName(gangName):
            self.sendCreateGangMsg(gangName)
        else:
            self.msgBox(TextCatalog.getClienttext('gangNameEmptyError'))
        return


# return  # was bare module-level return

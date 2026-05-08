# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\TradeDialog.pyo
# Compiled at: 2009-12-01 03:22:27
import logging
from panda3d.core import Vec3, Vec4
from proto.framework.IndentedFileParser import parse, buildChildLists, ParserNode
from proto.framework.Configurable import Configurable
from proto.engine.SoundSource import SoundSource
from client.libs.network.Message import MessageOut
from client.libs.network.ProtocolDatatypes import Int, Byte
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.MsgBoxMixin import MsgBoxMixin
from client.libs.gui.dialogs.AgreementDialog import AgreementDialog
from client.libs.gui.dialogs.RepositionsDressingRoomMixin import RepositionsDressingRoomMixin
import direct.gui.DirectGuiGlobals as DGG

class TradeDialog(AgreementDialog, SoundSource, RepositionsDressingRoomMixin):

    def __init__(self, ownPlayer, otherPlayer, messageDispatcher, answerDispatcher, cancelCallback=None):
        AgreementDialog.__init__(self, ownPlayer, otherPlayer, cancelCallback)
        Configurable.__init__(self, 'data/config/dialogs/tradeDialog.ini')
        self.initialize()
        self.buildGuiElements('data/config/dialogs/tradeDialog_Layout.ini', self.getConstants())
        self.initDialogEntries()
        MsgBoxMixin.__init__(self)
        self.dockDressingRoom()
        return

    def destroy(self):
        self.removeAllSounds()
        AgreementDialog.destroy(self)
        self.undockDressingRoom()
        return

    def bothReadyStateHandler(self):
        AgreementDialog.bothReadyStateHandler(self)
        self.playSound('startTrade')
        return


# return  # was bare module-level return

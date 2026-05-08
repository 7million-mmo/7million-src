# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\QueryUserMessageHandler.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.TextCatalog import TextCatalog
from client.libs.network.Protocol import queryUserMsg, answerQueryMsg, systemChatToString, closeQueryUserDialogMsg
from client.libs.PlayerCharacterRegistry import getPlayer
from client.libs.network.Message import MessageOut
from client.libs.network.Handler import Handler
from client.libs.gui.dialogs.QueryUserDialog import QueryUserDialog

class QueryUserMessageHandler:

    def __init__(self, dialogManager, messageDispatcher):
        self.dialogManager = dialogManager
        self.dialog = None
        self.msgboxDialog = None
        self.messageDispatcher = None
        if messageDispatcher:
            self.messageDispatcher = messageDispatcher
            messageDispatcher.registerHandler(queryUserMsg, Handler(self.openQueryDialog))
            messageDispatcher.registerHandler(closeQueryUserDialogMsg, Handler(self.closeDialog))
        return

    def destroy(self):
        self.__setDialog(None)
        self.__setMsgboxDialog(None)
        return

    def __setDialog(self, dlg):
        if self.dialog:
            self.dialog.destroy()
        self.dialog = dlg
        return

    def closeDialog(self):
        self.__setDialog(None)
        return

    def __setMsgboxDialog(self, dlg):
        if self.msgboxDialog:
            self.msgboxDialog.destroy()
        self.msgboxDialog = dlg
        return

    def closeMsgboxDialog(self):
        self.__setMsgboxDialog(None)
        return

    def isOpenDialogRequestAllowedForObject(self, objectID):
        return self.dialog is None

    def isOpenServerMsgboxDialogRequestAllowedForObject(self, objectID):
        return self.msgboxDialog is None

    def __isMsgbox(self, source, style, titleID):
        return style == 1

    def openQueryDialog(self, source, style, titleID, textID, answerList, nameOfSource):
        allowOpen = True
        if self.dialogManager:
            allowOpen = self.dialogManager.isOpenDialogAllowedForObject(source, None, isServerMsgboxDialog=True)
        if allowOpen:
            sourceName = None
            if source < 0:
                systemChatName = systemChatToString.get(source, None)
                if systemChatName:
                    sourceName = TextCatalog.getClienttext('queryUserDialog%s' % systemChatName)
            else:
                player = getPlayer(source)
                if player:
                    sourceName = player.getName()
                elif nameOfSource and len(nameOfSource.value):
                    sourceName = nameOfSource.utf8Str.title()
                else:
                    logging.error('Cannot start user query, because player is unknown')
            if sourceName is not None:
                isMsgbox = self.__isMsgbox(source, style, titleID)
                if isMsgbox:
                    self.closeMsgboxDialog()
                    self.__setMsgboxDialog(QueryUserDialog('data/config/dialogs/queryUserDialog.ini', style, sourceName, titleID, textID, answerList, self.closeQueryMsgboxDialog))
                else:
                    self.closeDialog()
                    self.__setDialog(QueryUserDialog('data/config/dialogs/queryUserDialog.ini', style, sourceName, titleID, textID, answerList, self.closeQueryDialog))
        elif len(answerList) > 0:
            (answerID,) = answerList[0]
            MessageOut(answerQueryMsg, answerID)
        return

    def closeQueryDialog(self, answer):
        if self.dialog:
            MessageOut(answerQueryMsg, answer)
        self.closeDialog()
        return

    def closeQueryMsgboxDialog(self, answer):
        if self.msgboxDialog:
            MessageOut(answerQueryMsg, answer)
        self.closeMsgboxDialog()
        return


# return  # was bare module-level return

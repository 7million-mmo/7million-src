# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\ContainerMessageHandler.pyo
# Compiled at: 2009-12-01 03:22:38
import logging, client.libs.globalObjects as globalObjects
from client.libs.network.Protocol import executeObjectActionMsg, rejectedMsg, AC_OpenLootContainer, closeLootWindowMsg, abortLootMsg
from client.libs.network.ProtocolDatatypes import Short
from client.libs.network.Handler import Handler
from client.libs.network.Message import MessageOut, MessageIn
from proto.framework.Singleton import Singleton

class ContainerMessageHandler(Singleton):

    @staticmethod
    def closeLootContainer():
        containerMessageHandler = ContainerMessageHandler.getSingleton()
        if containerMessageHandler:
            containerMessageHandler._closeLootContainer()
        return

    def __init__(self, messageDispatcher, answerDispatcher):
        messageDispatcher.registerHandler(abortLootMsg, Handler(self.abortLootMsgHandler))
        answerDispatcher.registerAnswerHandler(executeObjectActionMsg, Handler(self.executeObjectActionHandler))
        self.openedLootContainerID = None
        return

    def executeObjectActionHandler(self, question, answer):
        questionData = question.getData()
        if answer.getID() == rejectedMsg and len(questionData) > 1 and questionData[1] == Short(AC_OpenLootContainer):
            messenger.send('gamegui-abortLoot')
            self.openedLootContainerID = None
        return

    def _closeLootContainer(self):
        if self.openedLootContainerID:
            MessageOut(closeLootWindowMsg)
            messenger.send('gamegui-abortLoot')
            self.openedLootContainerID = None
        return

    def openLootContainer(self, objectID, containerid):
        if self.openedLootContainerID != containerid:
            self._closeLootContainer()
            messenger.send('gamegui-displayLootDelay')
            self.openedLootContainerID = containerid
            return True
        else:
            return False
        return

    def abortLootMsgHandler(self):
        messenger.send('gamegui-abortLoot')
        self.openedLootContainerID = None
        return


# return  # was bare module-level return

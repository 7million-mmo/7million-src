# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\AgreementMessageHandler.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.TextCatalog import TextCatalog
from client.libs.network.Protocol import startDuelMsg, cancelAgreementNotificationMsg, challengeMsg, rejectedMsg, acknowledgedMsg, initiateTradeMsg, startTradeMsg, closeTradeNotificationMsg, chooseCashRequestMsg, playerBusyMsg
from client.libs.network.Protocol import chooseMinigameRequestMsg, chooseMinigameNotificationMsg, acknowledgedMsg, rejectedMsg, playerBusyNotificationMsg
from client.libs.network.Protocol import offerReadyStateMsg, chooseCashNotificationMsg, cancelAgreementMsg
from client.libs.network.Protocol import BI_OwnDuelBag, BI_OtherDuelBag, BI_OwnTradeBag, BI_OtherTradeBag
from client.libs.network.Message import MessageOut, MessageIn
from client.libs.network.Handler import Handler
from client.libs.PlayerCharacterRegistry import getPlayer, getOwnPlayerID
from client.libs.gui.dialogs.DuelDialog import DuelDialog
from client.libs.gui.dialogs.TradeDialog import TradeDialog
from client.libs.gui.gamegui.GameGUI import GameGUI
from client.libs.TextOutputDispatcher import TextOutputDispatcher
from client.libs.MiniGames import MiniGames
import client.libs.globalObjects as globalObjects

class AgreementMessageHandler:

    def __init__(self, dialogManager, messageDispatcher, answerDispatcher):
        self.dialogManager = dialogManager
        self.dialog = None
        self.messageDispatcher = None
        self.__resetOpponentName()
        if messageDispatcher:
            self.messageDispatcher = messageDispatcher
            self.answerDispatcher = answerDispatcher
            answerDispatcher.registerAnswerHandler(challengeMsg, Handler(self.challengeAnswerHandler))
            messageDispatcher.registerHandler(startDuelMsg, Handler(self.openDuelDialog))
            messageDispatcher.registerHandler(cancelAgreementNotificationMsg, Handler(self.cancelAgreement))
            messageDispatcher.registerHandler(playerBusyNotificationMsg, Handler(self.playerBusy))
            messageDispatcher.registerHandler(chooseMinigameNotificationMsg, Handler(self.duelDialogChooseMinigameMsgHandler))
            answerDispatcher.registerAnswerHandler(chooseMinigameRequestMsg, Handler(self.duelDialogChooseMinigameRequestAnswerHandler))
            minigames = MiniGames.getSingleton()
            if minigames is not None:
                for msg in minigames.getMinigamesInfoMsgs():
                    messageDispatcher.registerHandler(msg, Handler(self.closeDialog), allowMultipleHandlers=True)

            answerDispatcher.registerAnswerHandler(initiateTradeMsg, Handler(self.initTradeAnswerHandler))
            messageDispatcher.registerHandler(startTradeMsg, Handler(self.openTradeDialog))
            messageDispatcher.registerHandler(closeTradeNotificationMsg, Handler(self.closeDialog))
            answerDispatcher.registerAnswerHandler(chooseCashRequestMsg, Handler(self.chooseCashAnswerHandler))
            messageDispatcher.registerHandler(chooseCashNotificationMsg, Handler(self.chooseCashMsgHandler))
            messageDispatcher.registerHandler(offerReadyStateMsg, Handler(self.offerReadyStateHandler))
        return

    def destroy(self):
        self.__setDialog(None)
        self.dialogManager = None
        return

    def isOpenDialogRequestAllowedForObject(self, objectID):
        return self.dialog is None

    def __resetOpponentName(self):
        self.opponentName = '<unknown>'
        return

    def __closeDialog(self):
        if self.dialog:
            self.dialog.destroy()
            self.dialog = None
        return

    def __setDialog(self, dlg):
        self.__closeDialog()
        self.dialog = dlg
        return

    def closeDialog(self, *args):
        self.__closeDialog()
        self.__resetOpponentName()
        return

    def cancelDialog(self):
        if self.dialog:
            self.dialog.cancelClickHandler()
        return

    def challengeAnswerHandler(self, question, answer):
        self.answerHandler(startDuelMsg, self.openDuelDialog, question, answer)
        return

    def initTradeAnswerHandler(self, question, answer):
        self.answerHandler(startTradeMsg, self.openTradeDialog, question, answer)
        return

    def answerHandler(self, allowedAnswer, successFallback, question, answer):
        if answer.getID() == rejectedMsg:
            TextOutputDispatcher.writeScript(answer.getData()[1])
        elif answer.getID() == allowedAnswer:
            successFallback(*answer.getData())
        else:
            logging.error('Got an unexpected answer %r for %r', question.getID(), answer.getID())
        return

    def openDuelDialog(self, referencedSerial, challenger, challengee):
        self.openDialog(DuelDialog, referencedSerial, challenger, challengee)
        return

    def openTradeDialog(self, referencedSerial, challenger, challengee):
        self.openDialog(TradeDialog, referencedSerial, challenger, challengee)
        return

    def openDialog(self, DialogClass, referencedSerial, initiator, target):
        allowOpen = True
        if self.dialogManager:
            allowOpen = self.dialogManager.isOpenDialogAllowedForObject(target, referencedSerial)
        if allowOpen:
            players = [
             getPlayer(initiator), getPlayer(target)]
            if None not in players:
                ownPlayerID = getOwnPlayerID()
                if ownPlayerID == initiator:
                    self.__setDialog(DialogClass(players[0], players[1], self.messageDispatcher, self.answerDispatcher, self.closeDialog))
                    self.opponentName = players[1].getName()
                elif ownPlayerID == target:
                    self.__setDialog(DialogClass(players[1], players[0], self.messageDispatcher, self.answerDispatcher, self.closeDialog))
                    self.opponentName = players[0].getName()
                else:
                    logging.error("Cannot start duel/trade, because own player isn't involved")
                itemFactory = globalObjects.itemFactory
                if itemFactory:
                    itemFactory.emptyBag(BI_OwnDuelBag)
                    itemFactory.emptyBag(BI_OtherDuelBag)
                    itemFactory.emptyBag(BI_OwnTradeBag)
                    itemFactory.emptyBag(BI_OtherTradeBag)
            else:
                logging.error('Cannot start duel/trade, because one of the players is unknown')
        else:
            logging.info('Cannot start duel/trade, because there is allready a dialog open')
            MessageOut(playerBusyMsg)
        return

    def cancelAgreement(self):
        if self.dialog:
            if isinstance(self.dialog, DuelDialog):
                TextOutputDispatcher.writeClienttext('duelDialogDecline', pc_name=self.opponentName)
            if isinstance(self.dialog, TradeDialog):
                TextOutputDispatcher.writeClienttext('tradeDialogDecline', pc_name=self.opponentName)
        self.closeDialog()
        gui = GameGUI.getSingleton()
        if gui:
            gui.deselectCurrentCharacter()
        return

    def playerBusy(self):
        if self.dialog:
            if isinstance(self.dialog, DuelDialog):
                TextOutputDispatcher.writeClienttext('duelDialogBusy', pc_name=self.opponentName)
            if isinstance(self.dialog, TradeDialog):
                TextOutputDispatcher.writeClienttext('tradeDialogBusy', pc_name=self.opponentName)
        self.closeDialog()
        gui = GameGUI.getSingleton()
        if gui:
            gui.deselectCurrentCharacter()
        return

    def chooseCashAnswerHandler(self, question, answer):
        if self.dialog:
            self.dialog.chooseCashAnswerHandler(question, answer)
        return

    def chooseCashMsgHandler(self, cash):
        if self.dialog:
            self.dialog.chooseCashMsgHandler(cash)
        return

    def offerReadyStateHandler(self, ownReady, otherReady):
        if self.dialog:
            self.dialog.offerReadyStateHandler(ownReady, otherReady)
        return

    def duelDialogChooseMinigameMsgHandler(self, chosenGameIdx):
        if self.dialog and self.dialog.__class__.__name__ == 'DuelDialog':
            self.dialog.chooseMinigameMsgHandler(chosenGameIdx)
        return

    def duelDialogChooseMinigameRequestAnswerHandler(self, question, answer):
        if self.dialog:
            if self.dialog.__class__.__name__ == 'DuelDialog' and question.isValid() and answer.isValid():
                if answer.getID() == rejectedMsg:
                    self.dialog.chooseMinigameRejectMsgHandler()
                elif answer.getID() == acknowledgedMsg:
                    self.dialog.chooseMinigameAckMsgHandler(question.getData()[0])
                else:
                    logging.error('got an answer with an unexpected id: %s', answer.getID())
            else:
                logging.error('question or answer was invalid. Question: %s, Answer: %s', question, answer)
        return


# return  # was bare module-level return

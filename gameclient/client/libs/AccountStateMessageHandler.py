# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\AccountStateMessageHandler.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.Singleton import Singleton
from proto.framework.Service import Service, handle
from client.libs.network.Protocol import accountStateMsg, getAccountStateMsg
from client.libs.network.NetworkConnection import NC_MASTERSERVER
from client.libs.network.Message import MessageOut
from client.libs.network.Handler import Handler
from client.libs.Money import Money

class AccountStateMessageHandler(Service, Singleton):

    def __init__(self, messageDispatcher):
        Singleton.__init__(self)
        Service.__init__(self, 'AccountStateMessageHandler')
        self.activate()
        self.coinBalance = None
        self.customerStatus = None
        self.gameStatus = None
        self.subscriptionStatus = None
        if messageDispatcher:
            messageDispatcher.registerHandler(accountStateMsg, Handler(self.updateAccountStateHandler))
        self.activate()
        return

    def destroy(self):
        self.deactivate()
        return

    def updateAccountStateHandler(self, coinBalance, customerStatus, gameStatus, subscriptionStatus):
        money = Money.getSingleton()
        if money and self.coinBalance is not None and self.coinBalance != money.getCoins():
            logging.error('Error, the current coin balance in the money class has been changed. %s %s', str(self.coinBalance), str(money.getCoins()))
        if self.coinBalance != coinBalance or self.customerStatus != customerStatus or self.gameStatus != gameStatus or self.subscriptionStatus != subscriptionStatus:
            self.coinBalance = coinBalance
            self.customerStatus = customerStatus
            self.gameStatus = gameStatus
            self.subscriptionStatus = subscriptionStatus
            if money:
                money.setCoins(self.coinBalance)
            messenger.send('accountStateChanged')
        return

    @handle('window-event')
    def sendGetAccountStateMsg(self, window):
        if window.getProperties().getForeground():
            MessageOut(getAccountStateMsg)
        return


# return  # was bare module-level return

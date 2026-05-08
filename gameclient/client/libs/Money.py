# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\Money.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.Singleton import Singleton
from proto.framework.utilities import doMethodAfterNFrames
from proto.framework.TextCatalog import TextCatalog
from client.libs.network.Handler import Handler
from client.libs.network.Protocol import chequeNotificationMsg

class Money(Singleton):
    dollarCentRelation = 100

    @staticmethod
    def getDollarsCents():
        money = Money.getSingleton()
        if money:
            return Money.calcDollarsCents(money.__getMoney())
        else:
            return (0, 0)
        return

    @staticmethod
    def calcDollarsCents(totalCents):
        cents = int(totalCents % Money.dollarCentRelation)
        dollars = int((totalCents - cents) / Money.dollarCentRelation)
        return (dollars, cents)

    @staticmethod
    def getCoins():
        money = Money.getSingleton()
        if money:
            return money.__getCoins()
        else:
            return 0
        return

    @staticmethod
    def getCoinString():
        money = Money.getSingleton()
        if money:
            return str(money.__getCoins())
        else:
            return '0'
        return

    def __init__(self, messageDispatcher=None):
        logging.info('Creating money storage.')
        Singleton.__init__(self)
        self.__money = 0
        self.__coins = 0
        if messageDispatcher:
            messageDispatcher.registerHandler(chequeNotificationMsg, Handler(self.chequeNotification))
        return

    def setMoney(self, money):
        if money > self.__money:
            doMethodAfterNFrames(2, messenger.send, args=['showMoneyPlacement', []])
        self.__money = money
        self.__updateBagBar()
        return

    def __getMoney(self):
        return self.__money

    def setCoins(self, coins):
        self.__coins = coins
        self.__updateBagBar()
        return

    def __getCoins(self):
        return self.__coins

    def chequeNotification(self, referenceSerial, price):
        self.setMoney(price)
        return

    def __updateBagBar(self):
        messenger.send('money-updateBagBar', [])
        return


# return  # was bare module-level return

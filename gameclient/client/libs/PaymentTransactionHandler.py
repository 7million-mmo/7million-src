# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\PaymentTransactionHandler.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from direct.interval.IntervalGlobal import Sequence, Wait, Func
from proto.framework.Configurable import Configurable
from proto.framework.Singleton import Singleton
from proto.framework.TextCatalog import TextCatalog
from client.libs.network.Protocol import paymentTransactionCancelMsg
from client.libs.network.Handler import Handler
from client.libs.gui.gamegui.GameGUI import GameGUI
from client.libs.gui.gamegui.DialogFactory import DialogFactory
import client.libs.globalObjects as globalObjects

class PaymentTransactionHandler(Configurable, Singleton):

    def __init__(self, configPath, messageDispatcher):
        self.__transactionItem = None
        self.__transactionBagID = None
        self.__transactionSlotID = None
        self.__messageBox = None
        self.__waitTimer = None
        self.__inputDisabled = False
        self.__wasMsgShown = False
        self.waitTime = 2
        if messageDispatcher:
            messageDispatcher.registerHandler(paymentTransactionCancelMsg, Handler(self.paymentTransactionCancelHandler))
        Configurable.__init__(self, configPath)
        self.initialize()
        Singleton.__init__(self)
        return

    def destroy(self):
        self.__unregisterTransaction()
        return

    def paymentTransactionCancelHandler(self, itemStableID, reasonTextID):
        if self.isPaymentTransactionRunning():
            if self.__transactionItem.stableID == itemStableID:
                self.__unregisterTransaction(reasonTextID)
            else:
                reason = TextCatalog.getScript(reasonTextID)
                logging.error('PaymentTransactionHandler: got paymentTransactionCancel (with stableID %s), but current transaction is %d  (reason: %s)', itemStableID, self.__transactionItem.stableID, reason)
        else:
            reason = TextCatalog.getScript(reasonTextID)
            logging.error('PaymentTransactionHandler: got paymentTransactionCancel (with stableID %s), but no transaction is running  (reason: %s)', itemStableID, reason)
        return

    def isPaymentTransactionRunning(self):
        ret = False
        if self.__transactionItem:
            ret = True
        return ret

    def checkForPaymentTransaction(self, item, bagID, slotID):
        transactionNeeded = self.__doesItemNeedAPaymentTransaction(item)
        if self.isPaymentTransactionRunning() and transactionNeeded:
            self.__stopWaitTimer()
            if self.__messageBox is None:
                self.__showMessageBox()
            return False
        if transactionNeeded:
            self.__registerTransaction(item, bagID, slotID)
        return True

    def checkForEndOfPaymentTransaction(self, item, bagID, slotID):
        if self.isPaymentTransactionRunning():
            if item is not None and self.__transactionItem.stableID == item.stableID and not item.isPlaceHolder():
                self.__unregisterTransaction()
            elif item is None and self.__transactionBagID == bagID and self.__transactionSlotID == slotID:
                self.__unregisterTransaction()
        return

    def __unregisterTransaction(self, errorReason=None):
        self.__transactionItem = None
        self.__transactionBagID = None
        self.__transactionSlotID = None
        self.__stopWaitTimer()
        self.__closeMessageBox()
        if self.__wasMsgShown or errorReason is not None:
            self.__showresultMessageBox(errorReason)
        return

    def __registerTransaction(self, item, bagID, slotID):
        self.__transactionItem = item
        self.__transactionBagID = bagID
        self.__transactionSlotID = slotID
        self.__wasMsgShown = False
        self.__closeMessageBox()
        self.__startWaitTimer()
        return

    def __doesItemNeedAPaymentTransaction(self, item):
        ret = False
        return ret

    def __showMessageBox(self):
        df = DialogFactory.getSingleton()
        if df:
            self.__messageBox = df.createDialog(TextCatalog.getClienttext('transactionOnTheWay'), ['buttonOk'], [self.__closeMessageBox], [[]])
            if self.__messageBox:
                self.__messageBox.reparentTo(globalObjects.getCenter())
                self.__messageBox.setPos(-self.__messageBox.getDimensions() / 2)
                self.__wasMsgShown = True
            else:
                logging.error('PaymentTransactionHandler could not create msgbox dialog.')
        else:
            logging.warning('PaymentTransactionHandler: DialogFactory not instantiated yet - cannot open MessageBox')
        return

    def __showresultMessageBox(self, errorReason=None):
        df = DialogFactory.getSingleton()
        if df:
            if errorReason is None:
                displayText = TextCatalog.getClienttext('transactionSuccess')
            else:
                displayText = TextCatalog.getClienttext('transactionUnsuccess', reason=TextCatalog.getScript(errorReason))
            self.__messageBox = df.createDialog(displayText, ['buttonOk'], [self.__closeMessageBox], [[]])
            if self.__messageBox:
                self.__messageBox.reparentTo(globalObjects.getCenter())
                self.__messageBox.setPos(-self.__messageBox.getDimensions() / 2)
            else:
                logging.error('PaymentTransactionHandler could not create msgbox dialog.')
        else:
            logging.warning('PaymentTransactionHandler: DialogFactory not instantiated yet - cannot open MessageBox')
        return

    def __finishWaiting(self):
        if self.__waitTimer:
            self.__waitTimer = None
            self.__showMessageBox()
        return

    def __startWaitTimer(self):
        self.__stopWaitTimer()
        self.__waitTimer = Sequence(Wait(self.waitTime), Func(self.__finishWaiting))
        self.__waitTimer.start()
        return

    def __stopWaitTimer(self):
        if self.__waitTimer:
            waitTimer = self.__waitTimer
            self.__waitTimer = None
            waitTimer.finish()
        return

    def __closeMessageBox(self):
        if self.__messageBox:
            self.__messageBox.destroy()
            self.__messageBox = None
        return

    def setWaitTime(self, data):
        self.waitTime = data
        return


# return  # was bare module-level return

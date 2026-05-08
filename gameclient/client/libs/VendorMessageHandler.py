# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\VendorMessageHandler.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.TextCatalog import TextCatalog
from client.libs.network.Protocol import rejectedMsg, acknowledgedMsg, placeBagItemWithItemListMsg, buyItemMsg
from client.libs.network.Protocol import abortVendorMsg, executeObjectActionMsg, vendorDiscountMsg, closeVendorMsg, beginEasyBuyMsg
from client.libs.network.Protocol import SISpecial_VendorBag, BI_VendorBag
from client.libs.network.Message import MessageOut
from client.libs.Item import Item
from client.libs.network.Handler import Handler
from client.libs.PlayerCharacterRegistry import getPlayer
from client.libs.gui.dialogs.VendorDialog import VendorDialog
from client.libs.TextOutputDispatcher import TextOutputDispatcher
from client.libs.gui.gamegui.ItemSlot import ItemSlot
import client.libs.globalObjects as globalObjects

class EasyBuyVendor:

    def __init__(self):
        self.stableID = 51868
        self.ID = -2
        self.name = TextCatalog.getName(self.stableID)
        return

    def getName(self):
        return self.name


class VendorMessageHandler:

    def __init__(self, dialogManager, messageDispatcher, answerDispatcher):
        self.dialogManager = dialogManager
        self.dialog = None
        self.messageDispatcher = None
        self.itemFactory = globalObjects.itemFactory
        self.easyBuyVendor = EasyBuyVendor()
        if messageDispatcher:
            self.messageDispatcher = messageDispatcher
            self.answerDispatcher = answerDispatcher
            answerDispatcher.registerAnswerHandler(executeObjectActionMsg, Handler(self.objectActionAnswerHandler))
            answerDispatcher.registerAnswerHandler(beginEasyBuyMsg, Handler(self.easyBuyAnswerHandler))
            answerDispatcher.registerAnswerHandler(buyItemMsg, Handler(self.buyItemAnswerHandler))
            messageDispatcher.registerHandler(abortVendorMsg, Handler(self.closeVendor))
            messageDispatcher.registerHandler(vendorDiscountMsg, Handler(self.setVendorDiscount))
        return

    def destroy(self):
        self.__setDialog(None)
        self.dialogManager = None
        self.easyBuyVendor = None
        return

    def isOpenDialogRequestAllowedForObject(self, objectID):
        return self.dialog is None

    def __setDialog(self, dlg):
        if self.dialog:
            self.dialog.destroy()
        self.dialog = dlg
        return

    def closeDialog(self, *args):
        self.__setDialog(None)
        return

    def objectActionAnswerHandler(self, question, answer):
        if self.__isVendorBag(answer):
            allowOpen = True
            if self.dialogManager:
                allowOpen = self.dialogManager.isOpenDialogAllowedForObject(question.getData()[0], answer.getSerial())
            if allowOpen:
                (npcObjectID, actionCode) = question.getData()
                vendor = getPlayer(npcObjectID)
                self.openDialog(vendor)
            else:
                MessageOut(closeVendorMsg)
        return

    def easyBuyAnswerHandler(self, question, answer):
        if self.__isVendorBag(answer):
            allowOpen = True
            if self.dialogManager:
                allowOpen = self.dialogManager.isOpenDialogAllowedForObject(self.easyBuyVendor.ID, answer.getSerial())
            if allowOpen:
                self.openDialog(self.easyBuyVendor)
            else:
                MessageOut(closeVendorMsg)
        return

    def buyItemAnswerHandler(self, question, answer):
        if self.dialog:
            self.dialog.setBuyingEnabled(True)
        self.messageDispatcher.dispatch(answer)
        return

    def __isVendorBag(self, answer):
        if answer.getID() == placeBagItemWithItemListMsg:
            if self.itemFactory:
                answerData = answer.getData()
                isVendorBag = answerData[2] == SISpecial_VendorBag
                if isVendorBag:
                    self.destroyVendorBag()
                messenger.send('itemslot-eventhandler-toggle-warning', [False])
                self.itemFactory.createBagItemWithContent(*answerData)
                messenger.send('itemslot-eventhandler-toggle-warning', [True])
                return isVendorBag
        return False

    def openDialog(self, vendor):
        if vendor:
            self.closeDialog()
            self.__setDialog(VendorDialog(vendor, self.messageDispatcher, self.answerDispatcher))
        return

    def closeVendor(self, serial):
        self.closeDialog()
        self.destroyVendorBag()
        return

    def cancelDialog(self):
        if self.dialog:
            self.dialog.closeButtonClickHandler()
        return

    def destroyVendorBag(self):
        self.setVendorDiscount(None, None)
        if self.itemFactory and self.itemFactory.getBag(BI_VendorBag):
            self.itemFactory.destroyBag(BI_VendorBag)
        return

    def setVendorDiscount(self, relBuyPrice, relSellPrice):
        Item.setRelBuyPrice(relBuyPrice)
        Item.setRelSellPrice(relSellPrice)
        for (key, itemSlot) in ItemSlot.registry.items():
            itemSlot.tooltipNeedsUpdate = True
            itemSlot.update()

        return


# return  # was bare module-level return

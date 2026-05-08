# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\VendorDialog.pyo
# Compiled at: 2009-12-01 03:22:27
from panda3d.core import Vec3
import logging, direct.gui.DirectGuiGlobals as DGG
from proto.gui.Draggable import Draggable
from proto.gui.utilities import isCursorHidden
from proto.framework.Service import Service, Command, handle
from proto.framework.TextCatalog import TextCatalog
from client.libs.PaymentTransactionHandler import PaymentTransactionHandler
from client.libs.network.Message import MessageOut
from client.libs.network.Protocol import closeVendorMsg, buyItemMsg, sellItemMsg, BI_VendorBag
from client.libs.network.ProtocolDatatypes import BagID, SlotID
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.dialogs.RepositionsDressingRoomMixin import RepositionsDressingRoomMixin
from client.libs.Money import Money
import client.libs.globalObjects as globalObjects

class VendorDialog(GuiBuilder, Draggable, Service, RepositionsDressingRoomMixin):

    def __init__(self, vendor, messageDispatcher, answerDispatcher):
        self.vendor = vendor
        self.itemSlots = None
        GuiBuilder.__init__(self)
        self.buildGuiElements('data/config/dialogs/vendorDialog_Layout.ini', self.getConstants())
        Draggable.__init__(self, ['ItemSlot'], ['ItemSlot'], None)
        self.createItemSlots()
        self.updateMoneyText()
        Service.__init__(self, self.__class__.__name__)
        self.addCommand(Command('item-action', self.sellItem))
        self.addCommand(Command('money-updateBagBar', self.updateMoneyText))
        self.activate()
        topWindow = self.getElementByName('topWindow')
        if topWindow:
            frame = topWindow.frame
            if frame:
                frame.bind(DGG.WITHIN, self.within)
                frame.bind(DGG.WITHOUT, self.without)
        vendorStableID = vendor.stableID
        if vendorStableID is not None:
            messenger.send('vendorDialogStarted', [vendorStableID])
        self.dockDressingRoom()
        self.__buyingEnabled = True
        return

    def destroy(self):
        self.without(None)
        topWindow = self.getElementByName('topWindow')
        if topWindow:
            frame = topWindow.frame
            if frame:
                frame.unbind(DGG.WITHIN)
                frame.unbind(DGG.WITHOUT)
        if self.itemSlots is not None:
            for itemslot in self.itemSlots:
                if itemslot is not None:
                    itemslot.destroy()

        self.itemSlots = None
        self.vendor = None
        GuiBuilder.destroy(self)
        Service.destroy(self)
        Draggable.destroy(self)
        self.undockDressingRoom()
        return

    def setBuyingEnabled(self, enabled):
        self.__buyingEnabled = enabled
        return

    def getConstants(self):
        return {'$vendorName': (self.vendor.getName())}

    def closeButtonClickHandler(self):
        MessageOut(closeVendorMsg)
        return

    def createItemSlots(self):
        itemFactory = globalObjects.itemFactory
        itemSlotFactory = globalObjects.getItemSlotFactory()
        offerVGroup1 = self.getElementByName('offerVGroup1')
        offerVGroup2 = self.getElementByName('offerVGroup2')
        vGroups = [offerVGroup1, offerVGroup2]
        if itemFactory and itemSlotFactory and offerVGroup1 and offerVGroup2:
            numSlots = 0
            vendorBag = itemFactory.getBag(BI_VendorBag)
            if vendorBag:
                numSlots = vendorBag.getSlotCount()
            self.itemSlots = [itemSlotFactory.createItemSlotVendor(BagID(BI_VendorBag), slotID)
                              for slotID in range(numSlots)]
            itemFactory.updateEntireBag(BagID(BI_VendorBag))
            for vGroup in vGroups:
                vGroup.removeAll()

            for (index, slot) in enumerate(self.itemSlots):
                slot.setClickHandler(self.offerSelectedClickHandler, index)
                if slot.getItem():
                    slot.getItem().setVendorItem(True)
                slot.update()
                vGroups[index % 2].addElement(slot)

            for vGroup in vGroups:
                vGroup.update()

            offerHGroup = self.getElementByName('offerHGroup')
            if offerHGroup:
                offerHGroup.update()
            itemSlotsScrollWindow = self.getElementByName('itemSlotsScrollWindow')
            if itemSlotsScrollWindow:
                itemSlotsScrollWindow.scrolledFrame.updateCanvasSize(Vec3(itemSlotsScrollWindow.getDimensions()[0], 0, offerVGroup1.getDimensions()[2]))
                itemSlotsScrollWindow.update()
        return

    def offerSelectedClickHandler(self, slot, index):
        paymentTransactionHandler = PaymentTransactionHandler.getSingleton()
        if paymentTransactionHandler:
            if paymentTransactionHandler.checkForPaymentTransaction(slot.getItem(), slot.bagID, slot.slotID):
                if self.__buyingEnabled:
                    self.setBuyingEnabled(False)
                    MessageOut(buyItemMsg, SlotID(index))
        else:
            logging.error('offerSelectedClickHandler: PaymentTransactionHandler not initialzed correctly')
        return

    @handle('item-action')
    def sellItem(self, slot):
        if slot:
            slot.sellItem()
        return

    @handle('money-updateBagBar')
    def updateMoneyText(self):
        (dollars, cents) = Money.getDollarsCents()
        coinString = Money.getCoinString()
        elem = self.getElementByName('moneyCoins')
        if elem:
            elem.enterText(coinString)
        elem = self.getElementByName('moneyDollars')
        if elem:
            elem.enterText(str(dollars))
        elem = self.getElementByName('moneyCents')
        if elem:
            elem.enterText(str(cents))
        titleLabels = self.getElementByName('titleLabels')
        if titleLabels:
            titleLabels.update()
        return

    def within(self, mouseWatcher):
        if not isCursorHidden():
            messenger.send('draggable-enter', [self])
        return

    def without(self, mouseWatcher):
        if not isCursorHidden():
            messenger.send('draggable-exit', [self])
        return

    def droppingInto(self, dragable, target):
        if dragable:
            if dragable != self and dragable.getItem() and dragable.getItem().price:
                self.sellItem(dragable)
            else:
                dragable.droppingInto(dragable, dragable)
        return


# return  # was bare module-level return

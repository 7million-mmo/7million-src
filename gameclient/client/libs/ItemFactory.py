# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\ItemFactory.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.TextCatalog import TextCatalog
from client.libs.Item import ClothItem, PlanItem, BagItem, ToolItem, ValuableItem, ItemCommon, ChequeItem, HeartItem, TicketItem
from client.libs.Bag import Bag
from client.libs.Money import Money
from client.libs.network.ProtocolDatatypes import *
from client.libs.network.Protocol import *
from client.libs.network.Protocol import _itemCommonPart, _placeItemHeader
from client.libs.network.Handler import Handler, LookupHandler
from client.libs.network.MessageDispatcher import MessageDispatcher
import client.libs.globalObjects as globalObjects
from client.libs.TextOutputDispatcher import TextOutputDispatcher
from client.libs.PaymentTransactionHandler import PaymentTransactionHandler

class DummyDispatcher:

    def dispatch(self, message):
        logging.warning('Encountered unhandled message: %r', message.getID())
        return


def __splitArgs(args):
    return (
     ItemCommon(*args[:itemCommonLength]), args[itemCommonLength:])


_enum2type = {IT_NONE: None, 
   IT_CLOTH: ClothItem, 
   IT_PLAN: PlanItem, 
   IT_BAG: BagItem, 
   IT_TOOL: ToolItem, 
   IT_VALUABLE: ValuableItem, 
   IT_CHEQUE: ChequeItem, 
   IT_HEART: HeartItem, 
   IT_TICKET: TicketItem}

def parseItems(items):
    parsedItems = []
    additional = []
    for (itemDict,) in items:
        typeDescriptor = list(itemDict.keys())[0]
        itemData = list(itemDict.values())[0]
        if typeDescriptor in _enum2type:
            itemCls = _enum2type[typeDescriptor]
            numArgs = len(itemChoice[typeDescriptor])
            if len(itemData) >= numArgs:
                parsedItems.append(createItem(itemCls, itemData[:numArgs]))
                if len(itemData) > numArgs:
                    additional.append(itemData[numArgs:])
            else:
                logging.error('Cannot parse item for quest. Parameter list too short: %s', itemData)
        else:
            logging.error('Cannot parse item for quest. got an unknown type descriptor: %r', typeDescriptor)

    return (
     parsedItems, additional)


def createItem(itemClass, args):
    if itemClass:
        (common, args) = __splitArgs(args)
        return itemClass(common, *args)
    else:
        return
    return


class ItemFactory:
    playerSlot2bagID = {SI_MainBag: BI_MainBag, SI_SecondaryBag: BI_SecondaryBag, SI_TertiaryBag: BI_TertiaryBag, SISpecial_VendorBag: BI_VendorBag}

    def __init__(self, messageDispatcher, answerDispatcher):
        logging.info('Creating ItemFactory')
        self.__bags = [
         None] * len(bagIdToString)
        messageDispatcher.registerHandler(breakInTimeLeftMsg, LookupHandler(PlanItem.registry.lookupObject, 'breakInTimeLeft'))
        messageDispatcher.registerHandler(breakInStatusMsg, LookupHandler(PlanItem.registry.lookupObject, 'breakInStatus'))
        self.__setupPlaceItemMessages(messageDispatcher)
        messageDispatcher.registerHandler(openLootContainerMsg, Handler(self.createLootContainer))
        messageDispatcher.registerHandler(openToolContainerMsg, Handler(self.createToolContainer))
        messageDispatcher.registerHandler(updateItemsQuestRelevanceMsg, Handler(self.updateItemsQuestRelevance))
        answerDispatcher.registerAnswerHandler(moveItemMsg, Handler(self.handleExchangeAnswers))
        answerDispatcher.registerAnswerHandler(takeLootMsg, Handler(self.handleTakeLootAnswers))
        self.__answerMessageDispatcher = MessageDispatcher()
        self.__answerMessageDispatcher.next = DummyDispatcher()
        self.__setupPlaceItemMessages(self.__answerMessageDispatcher)
        self.__answerMessageDispatcher.registerHandler(exchangeBagItemsMsg, Handler(self.exchangeItems))
        return

    def destroy(self):
        for bag in self.__bags:
            if bag is not None:
                bag.destroy()

        self.__answerMessageDispatcher.next = None
        self.__answerMessageDispatcher = None
        return

    def registerBag(self, bagIndex, bag):
        if bagIndex >= 0 and bagIndex < len(self.__bags):
            if self.__bags[bagIndex] == None:
                self.__bags[bagIndex] = bag
                messenger.send('equip-bag', [bagIndex])
            else:
                logging.warning('Trying to register a bag in a non empty slot: %s', bagIndex)
        else:
            logging.error('Trying to register a bag with the index (%d) out of range(%d-%d)', bagIndex, 0, len(self.__bags))
        return

    def destroyBag(self, bagIndex):
        if bagIndex >= 0 and bagIndex < len(self.__bags):
            bag = self.__bags[bagIndex]
            if bag == None:
                logging.warning('Trying to destroy a non-existing bag')
            else:
                bag.destroy()
            self.__bags[bagIndex] = None
            messenger.send('destroy-bag', [bagIndex])
        else:
            logging.error('Trying to destroy a bag with the index (%d) out of range(%d-%d)', bagIndex, 0, len(self.__bags))
        return

    def emptyBag(self, bagIndex):
        bag = self.__lookupBag(bagIndex, 'emptyBag')
        if bag:
            for index in range(bag.getSlotCount()):
                self.store(bagIndex, index, None, 'destroyItem')

        return

    def unregisterBag(self, bagIndex):
        if bagIndex >= 0 and bagIndex < len(self.__bags):
            bag = self.__bags[bagIndex]
            if bag == None:
                logging.warning('Trying to unregister a non-existing bag')
            self.__bags[bagIndex] = None
            messenger.send('destroy-bag', [bagIndex])
        else:
            logging.error('Trying to unregister a bag with the index (%d) out of range(%d-%d)', bagIndex, 0, len(self.__bags))
        return

    def __setupPlaceItemMessages(self, messageDispatcher):
        messageDispatcher.registerHandler(placeClothItemMsg, Handler(self.createClothItem))
        messageDispatcher.registerHandler(placePlanItemMsg, Handler(self.createPlanItem))
        messageDispatcher.registerHandler(placeBagItemMsg, Handler(self.createBagItem))
        messageDispatcher.registerHandler(placeToolItemMsg, Handler(self.createToolItem))
        messageDispatcher.registerHandler(placeValuableItemMsg, Handler(self.createValuableItem))
        messageDispatcher.registerHandler(placeChequeItemMsg, Handler(self.createChequeItem))
        messageDispatcher.registerHandler(placeNoneItemMsg, Handler(self.destroyItem))
        messageDispatcher.registerHandler(placeHeartItemMsg, Handler(self.createHeartItem))
        messageDispatcher.registerHandler(placeTicketItemMsg, Handler(self.createTicketItem))
        messageDispatcher.registerHandler(placeBagItemWithItemListMsg, Handler(self.createBagItemWithContent))
        return

    def __lookupBag(self, bagID, message):
        bag = None
        if bagID >= 0 and bagID < len(self.__bags):
            bag = self.__bags[bagID]
        else:
            logging.warning('%s: Bag not found. Requested Bag: %s', message, bagID)
        return bag

    def __lookupItem(self, bagID, slotID, message):
        bag = self.__lookupBag(bagID, message)
        if bag is not None:
            numSlots = bag.getSlotCount()
            if slotID < 0 or slotID >= numSlots and message is not None:
                logging.warning('%s: slot index out of range. Requested Bag: %s, Num availanble slots: %s requested slot: %s', message, bagID, numSlots, slotID)
        elif message is not None:
            logging.warning('%s: Bag not found. Requested Bag: %s, requested slot: %s', message, bagID, slotID)
        return bag

    def __createItemGeneric(self, itemClass, bagID, slotID, message, sendEvent, args):
        bag = self.__lookupItem(bagID, slotID, message)
        item = None
        if bag is not None:
            if bagID != BI_Player or slotID != SI_MainBag:
                self.destroyItem(0, bagID, slotID)
            item = createItem(itemClass, args)
            self.store(bagID, slotID, item, message)
            if bagID in [BI_MainBag, BI_SecondaryBag, BI_TertiaryBag]:
                item.outputReceivedText()
                messenger.send('itemInBag', [item.stableID])
            paymentTransactionHandler = PaymentTransactionHandler.getSingleton()
            if paymentTransactionHandler:
                paymentTransactionHandler.checkForEndOfPaymentTransaction(item, bagID, slotID)
            else:
                logging.error('__createItemGeneric: PaymentTransactionHandler not initialzed correctly')
        return item

    def createClothItem(self, referencedSerial, bagID, slotID, *args):
        return self.__createItemGeneric(ClothItem, bagID, slotID, 'createClothItem', True, args)

    def createPlanItem(self, referencedSerial, bagID, slotID, *args):
        return self.__createItemGeneric(PlanItem, bagID, slotID, 'createPlanItem', True, args)

    def createToolItem(self, referencedSerial, bagID, slotID, *args):
        return self.__createItemGeneric(ToolItem, bagID, slotID, 'createToolItem', True, args)

    def createValuableItem(self, referencedSerial, bagID, slotID, *args):
        return self.__createItemGeneric(ValuableItem, bagID, slotID, 'createValuableItem', True, args)

    def createChequeItem(self, referencedSerial, bagID, slotID, *args):
        if bagID == BI_LootBag:
            return self.__createItemGeneric(ChequeItem, bagID, slotID, 'createChequeItem', True, args)
        else:
            logging.error('Attempt to create a cheque item not in the LootBag')
        return

    def createHeartItem(self, referencedSerial, bagID, slotID, *args):
        return self.__createItemGeneric(HeartItem, bagID, slotID, 'createHeartItem', True, args)

    def createTicketItem(self, referencedSerial, bagID, slotID, *args):
        return self.__createItemGeneric(TicketItem, bagID, slotID, 'createTicketItem', True, args)

    def createBagItem(self, referencedSerial, bagID, slotID, *args):
        if bagID == BI_Player and (slotID == SISpecial_LootBag or slotID == SISpecial_ToolBag):
            logging.error('The server requested the creation of a bag through the wrong interface. offending bag: %s, slot %s', bagID, slotID)
        else:
            return self.__createItemGeneric(BagItem, bagID, slotID, 'createBagItem', False, args)
        return

    def createBagItemWithContent(self, referencedSerial, bagID, slotID, *args):
        if bagID == BI_Player and slotID in [SI_MainBag, SI_SecondaryBag, SI_TertiaryBag, SISpecial_VendorBag]:
            if len(args) > 0:
                itemList = args[-1]
                if type(itemList) == type([]):
                    newargs = args[:-1] + (Byte(len(itemList)),)
                    bag = self.createBagItem(referencedSerial, bagID, slotID, *newargs)
                    newBagID = ItemFactory.playerSlot2bagID.get(slotID, None)
                    items = parseItems(itemList)[0]
                    for (item, newSlotID) in zip(items, list(range(len(items)))):
                        self.store(newBagID, newSlotID, item, 'createBagItemWithContent')

                    return bag
                else:
                    logging.error('Attempt to create a bag item with content without sending an item list')
        else:
            logging.error('Attempt to create a bag item with content with an invalid SlotID. offending bag: %s, slot %s', bagID, slotID)
        return

    def createToolContainer(self, numSlots):
        if self.__lookupBag(BI_ToolBag, 'createToolContainer'):
            self.destroyBag(BI_ToolBag)
        if numSlots > 0:
            self.registerBag(BI_ToolBag, Bag(numSlots))
        return

    def __createContainer(self, bagID, numSlots):
        if self.__lookupBag(bagID, '%r' % BagID(bagID)):
            logging.error('Got a request to create the bag %r, but one already exists - ignoring', BagID(bagID))
        else:
            self.registerBag(bagID, Bag(numSlots))
        return

    def createLootContainer(self, numSlots):
        self.__createContainer(BI_LootBag, numSlots)
        return

    def createInspectContainer(self):
        self.__createContainer(BI_InspectBag, numSlotsOnPlayer)
        return

    def createDuelContainers(self):
        self.__createContainer(BI_OwnDuelBag, BL_OwnDuelBagSlotCount)
        self.__createContainer(BI_OtherDuelBag, BL_OtherDuelBagSlotCount)
        return

    def createTradeContainers(self):
        self.__createContainer(BI_OwnTradeBag, BL_OwnTradeBagSlotCount)
        self.__createContainer(BI_OtherTradeBag, BL_OtherTradeBagSlotCount)
        return

    def getItem(self, bagID, slotID):
        return self.__getItem(bagID, slotID, 'getItem')

    def getItemSilent(self, bagID, slotID):
        return self.__getItem(bagID, slotID, None)

    def __getItem(self, bagID, slotID, message):
        item = None
        bag = self.__lookupItem(bagID, slotID, message)
        if bag is not None:
            item = bag.getItem(slotID)
        return item

    def getBag(self, bagID):
        return self.__lookupBag(bagID, 'getBag')

    def destroyItem(self, referencedSerial, bagID, slotID):
        paymentTransactionHandler = PaymentTransactionHandler.getSingleton()
        if paymentTransactionHandler:
            paymentTransactionHandler.checkForEndOfPaymentTransaction(None, bagID, slotID)
        else:
            logging.error('__createItemGeneric: PaymentTransactionHandler not initialzed correctly')
        self.store(bagID, slotID, None, 'destroyItem', destroyItem=True)
        return

    def exchangeItems(self, referencedSerial, sourceBagID, sourceSlotID, destBagID, destSlotID):
        sourceBag = self.__lookupItem(sourceBagID, sourceSlotID, 'exchangeItems (source bag)')
        destBag = self.__lookupItem(destBagID, destSlotID, 'exchangeItems (destination bag)')
        if sourceBag and destBag:
            sourceItem = sourceBag.contents[sourceSlotID]
            destItem = destBag.contents[destSlotID]
            if destBagID == BI_Player and destSlotID in [SI_MainBag, SI_SecondaryBag, SI_TertiaryBag] and isinstance(sourceItem, BagItem) or sourceBagID == BI_Player and sourceSlotID in [SI_MainBag, SI_SecondaryBag, SI_TertiaryBag] and isinstance(destItem, BagItem):
                for (bagID, slotID) in [(sourceBagID, sourceSlotID), (destBagID, destSlotID)]:
                    if bagID == BI_Player:
                        bagID = ItemFactory.playerSlot2bagID.get(slotID, None)
                        if bagID is not None:
                            self.unregisterBag(bagID)

            messenger.send('itemslot-stop-cooldown', [sourceBagID, sourceSlotID])
            messenger.send('itemslot-stop-cooldown', [destBagID, destSlotID])
            self.store(sourceBagID, sourceSlotID, destItem, 'exchangeItems', destroyItem=False)
            self.store(destBagID, destSlotID, sourceItem, 'exchangeItems', destroyItem=False)
            messenger.send('itemslot-start-cooldown', [sourceBagID, sourceSlotID])
            messenger.send('itemslot-start-cooldown', [destBagID, destSlotID])
        return

    def __stopDrag(self, bagID, slotID):
        messenger.send('item-stopped-drag', [bagID, slotID])
        return

    def undoMoveItems(self, sourceBagID, sourceSlotID, stacking, destBagID, destSlotID):
        self.__stopDrag(sourceBagID, sourceSlotID)
        self.__stopDrag(destBagID, destSlotID)
        return

    def undoTakeLoot(self, slotID):
        self.__stopDrag(BagID(BI_LootBag), slotID)
        return

    def chequeNotification(self, referencedSerial, price):
        messenger.send('chequeNotification', [price])
        money = Money.getSingleton()
        money.setMoney(price)
        return

    def handleExchangeAnswers(self, question, answer):
        if answer.getID() == rejectedMsg:
            self.undoMoveItems(*question.getData())
            TextOutputDispatcher.writeScript(answer.getData()[1])
        else:
            self.__answerMessageDispatcher.dispatch(answer)
        return

    def handleTakeLootAnswers(self, question, answer):
        if answer.getID() == rejectedMsg:
            self.undoTakeLoot(*question.getData())
            TextOutputDispatcher.writeScript(answer.getData()[1])
        else:
            self.destroyItem(Serial(0), BagID(BI_LootBag), question.getData()[0])
            if answer.getID() == chequeNotificationMsg:
                self.chequeNotification(*answer.getData())
            else:
                self.__answerMessageDispatcher.dispatch(answer)
        return

    def updateEntireBag(self, bagID):
        bag = self.__lookupBag(bagID, 'updateEntireBag')
        if bag:
            for (slotID, item) in enumerate(bag.contents):
                messenger.send('item-update', [bagID, SlotID(slotID), None, item])

        return

    def updateItemsQuestRelevance(self, bags):
        for (bagID, bitfield) in bags:
            bag = self.__lookupBag(bagID, 'updateItemsQuestRelevance')
            if bag:
                for (slotID, item) in enumerate(bag.contents):
                    if item:
                        newIsQuestRelevant = bitfield.getBit(slotID)
                        if newIsQuestRelevant != item.isQuestRelevant:
                            item.isQuestRelevant = newIsQuestRelevant
                            messenger.send('item-update', [bagID, SlotID(slotID), None, item])
                    elif bitfield.getBit(slotID):
                        logging.error('Server attempted to set quest relevance to true for %r, %r, but there is no item stored', bagID, slotID)

        return

    def store(self, bagID, slotID, item, message, destroyItem=True):
        bag = self.__lookupBag(bagID, message)
        if bag is not None:
            if slotID >= 0 and slotID < bag.getSlotCount():
                oldItem = bag.contents[slotID]
                if oldItem != None or item != None:
                    bag.store(slotID, item, destroyItem=destroyItem)
                    messenger.send('item-update', [bagID, slotID, oldItem, item])
            if isinstance(item, BagItem):
                if bagID == BI_Player:
                    bagID = ItemFactory.playerSlot2bagID.get(slotID, None)
                    if bagID is not None:
                        self.registerBag(bagID, item)
                        self.updateEntireBag(bagID)
                    else:
                        logging.warning('Tried to equip a bag on the main player, but the slot is not known: %d', slotID)
            elif item is None and bagID == BI_Player and slotID >= SI_MainBag and slotID <= SI_TertiaryBag:
                bagID = ItemFactory.playerSlot2bagID.get(slotID, None)
                if bagID is not None:
                    self.destroyBag(bagID)
        return


# return  # was bare module-level return

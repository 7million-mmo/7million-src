# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\ItemSlotEventHandler.pyo
# Compiled at: 2009-12-01 03:22:38
import logging, weakref
from proto.framework.Service import Service, handle
from proto.framework.Configurable import Configurable
from proto.engine.SoundSource import SoundSource
from proto.engine.MouseCursor import MouseCursor
from client.libs.gui.gamegui.ItemSlot import ItemSlot
from client.libs.gui.gamegui.DialogFactory import DialogFactory
from proto.framework.TextCatalog import TextCatalog
from client.libs.network.Protocol import BI_Player, SI_Head, SI_Accessory2, BISpecial_Delete
from client.libs.Item import ClothItem
import client.libs.globalObjects as globalObjects

class ItemSlotEventHandler(Service, Configurable, SoundSource):

    def __init__(self, configPath):
        Service.__init__(self, 'ItemSlotEventHandler')
        self.__displayWarnings = True
        Configurable.__init__(self, configPath)
        self.initialize()
        self.currentItemSlot = None
        self.shiftPressed = False
        self.msgBoxDialog = None
        self.activate()
        return

    def destroy(self):
        Service.destroy(self)
        self.currentItemSlot = None
        self.removeAllSounds()
        if self.msgBoxDialog:
            self.msgBoxDialog.destroy()
            self.msgBoxDialog = None
        return

    def __getItemSlot(self, bagID, slotID, event):
        itemSlot = ItemSlot.registry.get((bagID, slotID), None)
        if itemSlot is None and self.__displayWarnings:
            logging.warning("itemSlot %s, %s not found. Cannot handle event '%s' on it", bagID, slotID, event)
        return itemSlot

    @handle('itemslot-eventhandler-toggle-warning')
    def toggleWarningDisplay(self, displayWarnings):
        self.__displayWarnings = displayWarnings
        return

    @handle('item-update')
    def handleItemUpdate(self, bagID, slotID, oldItem, newItem):
        if bagID == BI_Player and slotID >= SI_Head and slotID <= SI_Accessory2:
            return
        itemSlot = self.__getItemSlot(bagID, slotID, 'item-update')
        if itemSlot:
            messenger.send('draggable-abort', [itemSlot])
            icon = None
            if newItem:
                im = globalObjects.getIconResourceManager()
                if im:
                    icon = im.getIcon(newItem.iconID)
                newItem.startCooldown(itemSlot)
            itemSlot.setIcon(icon)
            itemSlot.setIconState(ItemSlot.Normal)
            itemSlot.update()
        return

    @handle('item-update-objectID')
    def handleItemUpdateObjectID(self, objectID):
        for itemSlot in list(ItemSlot.registry.values()):
            item = itemSlot._getItemSilent()
            if item is not None and hasattr(item, 'getObjectID') and item.getObjectID() == objectID:
                itemSlot.update()

        return

    @handle('item-released')
    def handleItemReleased(self, itemSlot):
        toolItem = itemSlot._getItemSilent()
        if toolItem:
            if not toolItem.isUsable():
                self.playSound('notusable')
            else:
                self.playSound('use')
        return

    @handle('item-broken')
    def handleItemBroken(self, itemSlot):
        if itemSlot:
            self.playSound('broken')
        return

    @handle('item-start-drag')
    def handleItemStartDrag(self, itemSlot):
        if itemSlot:
            self.playSound('drag')
        return

    @handle('item-ask-if-sell')
    def handleItemAskIfSell(self, itemSlot):
        if itemSlot and self.msgBoxDialog is None:
            df = DialogFactory.getSingleton()
            if df:
                self.msgBoxDialog = df.createDialog(TextCatalog.getClienttext('sellDSCItem'), ['no', 'yes'], [self.__closeMsgBox, self.__closeMsgBox], [[itemSlot, 0], [itemSlot, 1]])
                messenger.send('enableDragAndDrop', [False])
        return

    def __closeMsgBox(self, itemSlot, buttonId=0):
        if self.msgBoxDialog:
            self.msgBoxDialog.destroy()
            self.msgBoxDialog = None
        if itemSlot and buttonId == 1:
            itemSlot.sendSellItemMsg()
        messenger.send('enableDragAndDrop', [True])
        return

    @handle('item-ongoing-drag')
    def handleItemOngoingDrag(self, bagID, slotID):
        itemSlot = self.__getItemSlot(bagID, slotID, 'item-ongoing-drag')
        if itemSlot:
            itemSlot.setIconState(ItemSlot.Drag)
            self.playSound('drop')
        elif bagID == BISpecial_Delete:
            self.playSound('deleteItem')
        return

    @handle('item-stopped-drag')
    def handleItemStoppedDrag(self, bagID, slotID):
        itemSlot = self.__getItemSlot(bagID, slotID, 'item-stopped-drag')
        if itemSlot:
            itemSlot.setIconState(ItemSlot.Normal)
        return

    @handle('itemslot-start-cooldown')
    def handleItemStartCooldown(self, bagID, slotID):
        itemSlot = self.__getItemSlot(bagID, slotID, 'item-stopped-drag')
        if itemSlot.startCooldown:
            item = itemSlot._getItemSilent()
            if item and hasattr(item, 'cooldownCount') and hasattr(item, 'cooldownTime'):
                itemSlot.startCooldown(item.cooldownCount, item.cooldownTime)
        return

    @handle('itemslot-stop-cooldown')
    def handleItemStopCooldown(self, bagID, slotID):
        itemSlot = self.__getItemSlot(bagID, slotID, 'item-stopped-drag')
        if itemSlot:
            itemSlot.stopCooldown()
        return

    @handle('startLoading')
    def handleHideTooltips(self):
        for itemSlot in list(ItemSlot.registry.values()):
            item = itemSlot._getItemSilent()
            if item is not None:
                itemSlot.hideTooltip()

        return

    @handle(('shift', True), ('shift-up', False))
    def shiftPressed(self, pressed):
        self.shiftPressed = pressed
        self.__handleShiftEvent()
        return

    @handle('itemSlot-within')
    def enteredItemSlot(self, slot):
        self.currentItemSlot = weakref.ref(slot)
        self.__handleShiftEvent()
        return

    @handle('itemSlot-without')
    def leftItemSlot(self, slot):
        if self.currentItemSlot is not None and self.currentItemSlot() is not None:
            self.currentItemSlot = None
            self.__backToDefaultCursor()
        return

    def __handleShiftEvent(self):
        mousecursor = MouseCursor.getSingleton()
        if self.currentItemSlot is not None and self.currentItemSlot() is not None and mousecursor:
            itemSlot = self.currentItemSlot()
            item = itemSlot._getItemSilent()
            if self.shiftPressed and item and isinstance(item, ClothItem):
                mousecursor.setCurrent('lens')
            else:
                mousecursor.setCurrent('default')
        return

    def __backToDefaultCursor(self):
        mousecursor = MouseCursor.getSingleton()
        if mousecursor:
            mousecursor.setCurrent('default')
        return


# return  # was bare module-level return

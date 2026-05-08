# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\ItemSlotFactory.pyo
# Compiled at: 2009-12-01 03:22:30
from client.libs.network.ProtocolDatatypes import BagID
from client.libs.gui.GuiBuilder import createGuiElement

class ItemSlotFactory:

    def __init__(self):
        self.itemSlotWithLabelDimensions = None
        return

    def createItemSlot(self, bagID, slotID, **kwds):
        geom = kwds.get('geom', None)
        if geom is not None:
            kwds.pop('frameSize')
        params = {'bagID': bagID, 'slotID': slotID}
        params.update(kwds)
        return createGuiElement('ItemSlot', params, {}, None)

    def createItemSlotToolBar(self, bagID, slotID, **kwds):
        geom = kwds.get('geom', None)
        if geom is not None:
            kwds.pop('frameSize')
        params = {'bagID': bagID, 'slotID': slotID}
        params.update(kwds)
        return createGuiElement('ItemSlotToolBar', params, {}, None)

    def createItemSlotGraphicInstance(self):
        return createGuiElement('ItemSlotGraphicInstance', {}, {}, None)

    def createItemSlotWithLabel(self, bagID, slotID, **kwds):
        params = {'bagID': bagID, 'slotID': slotID}
        params.update(kwds)
        return createGuiElement('ItemSlotWithLabel', params, {}, None)

    def createItemSlotVendor(self, bagID, slotID, **kwds):
        params = {'bagID': bagID, 'slotID': slotID}
        params.update(kwds)
        return createGuiElement('ItemSlotVendor', params, {}, None)

    def createItemSlotQuest(self, **kwds):
        return createGuiElement('ItemSlotQuest', {}, {}, None)

    def __calcItemSlotWithLabelDimensions(self):
        slot = self.createItemSlotWithLabel(BagID(99), 99)
        self.itemSlotWithLabelDimensions = slot.getDimensions()
        slot.destroy()
        return

    def getItemSlotWithLabelDimensions(self):
        if self.itemSlotWithLabelDimensions is None:
            self.__calcItemSlotWithLabelDimensions()
        return self.itemSlotWithLabelDimensions


# return  # was bare module-level return

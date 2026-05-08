# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\ItemSlotQuest.pyo
# Compiled at: 2009-12-01 03:22:30
from proto.gui.utilities import extractParams
from client.libs.gui.gamegui.ItemSlot import ItemSlotBase
from client.libs.gui.gamegui.ItemSlotWithLabel import ItemSlotLabelMixin
import client.libs.globalObjects as globalObjects

class ItemSlotQuest(ItemSlotLabelMixin, ItemSlotBase):

    def __init__(self, label_geom=None, **kwds):
        nameLabel_kwds = extractParams(kwds, 'nameLabel_')
        selectionManager = kwds.pop('selectionManager', None)
        ItemSlotBase.__init__(self, selectionManager, **kwds)
        self.initialiseoptions(ItemSlotQuest)
        self._attachLabel(label_geom, nameLabel_kwds)
        self.setItem(None)
        return

    def destroy(self):
        self.item = None
        ItemSlotLabelMixin.destroy(self)
        ItemSlotBase.destroy(self)
        return

    def setItem(self, item):
        self.item = item
        return

    def _getItem(self):
        return self.item

    def _getItemSilent(self):
        return self.item

    def update(self):
        self._update(ItemSlotBase)
        im = globalObjects.getIconResourceManager()
        if im and self.item:
            icon = im.getIcon(self.item.iconID)
            self.setIcon(icon)
            self.setIconState(ItemSlotBase.Normal)
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\ItemSlotWithLabel.pyo
# Compiled at: 2009-12-01 03:22:30
from panda3d.core import Vec3
from proto.gui.GuiElement import GuiElement
from proto.gui.Frame import Frame
from proto.gui.utilities import extractParams
from client.libs.gui.gamegui.ItemSlot import ItemSlot, ItemSlotBase
from client.libs.network.ProtocolDatatypes import BagID

class ItemSlotLabelMixin:

    def destroy(self):
        if self.label is not None:
            self.label.destroy()
            self.label = None
        self.label = None
        return

    def _attachLabel(self, label_geom, nameLabel_kwds):
        self.label = Frame(geom=label_geom, parent=self, pos=(self._slotDimensions()[0], 0, 0), **nameLabel_kwds)
        return

    def _slotDimensions(self):
        return ItemSlotBase.getDimensions(self) - Vec3(1, 0, 0)

    def _labelDimensions(self):
        if self.label:
            return self.label.getDimensions()
        else:
            return Vec3(0, 0, 0)
        return

    def getDimensions(self):
        if self.isStashed() or self.isHidden():
            return Vec3(0, 0, 0)
        sd = self._slotDimensions()
        ld = self._labelDimensions()
        return Vec3(sd[0] + ld[0], 0, max(sd[2], ld[2]))

    def _update(self, base):
        base.update(self)
        item = self._getItem()
        if item:
            self.trimText(item)
        else:
            self.label['text'] = ''
            self.label.resetFrameSize()
        return

    def trimText(self, item):
        self.label.trimText(item.getName())
        self.label.resetFrameSize()
        return


class ItemSlotWithLabel(ItemSlotLabelMixin, ItemSlot):

    def __init__(self, bagID=BagID(0), slotID=0, label_geom=None, enableDragNDrop=False, **kwds):
        nameLabel_kwds = extractParams(kwds, 'nameLabel_')
        ItemSlot.__init__(self, BagID(bagID), slotID, enableDragNDrop=enableDragNDrop, **kwds)
        self.initialiseoptions(ItemSlotWithLabel)
        self._attachLabel(label_geom, nameLabel_kwds)
        return

    def destroy(self):
        ItemSlot.destroy(self)
        ItemSlotLabelMixin.destroy(self)
        return

    def update(self):
        self._update(ItemSlot)
        return


# return  # was bare module-level return

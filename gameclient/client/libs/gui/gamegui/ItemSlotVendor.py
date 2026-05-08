# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\ItemSlotVendor.pyo
# Compiled at: 2009-12-01 03:22:30
from panda3d.core import Vec3
from client.libs.gui.gamegui.ItemSlotWithLabel import ItemSlotWithLabel

class ItemSlotVendor(ItemSlotWithLabel):

    def __init__(self, bagID=0, slotID=0, label_geom=None, enableDragNDrop=False, **kwds):
        kwds['nameLabel_text_pos'] = (kwds['nameLabel_text_pos'][0], kwds['nameLabel_text_pos'][1] - 5)
        ItemSlotWithLabel.__init__(self, bagID, slotID, label_geom, enableDragNDrop, **kwds)
        self.initialiseoptions(ItemSlotVendor)
        return

    def update(self):
        ItemSlotWithLabel.update(self)
        return

    def trimText(self, item):
        self.label.trimText(item.getName())
        oldtext = self.label['text']
        newText = oldtext
        if oldtext.count('\n') + 1 < self.label.getTextTrimlines():
            newText += '\n' * (self.label.getTextTrimlines() - (oldtext.count('\n') + 1))
        newText += '\n' + item.getPriceOnlyText()
        self.label['text'] = newText
        self.label.resetFrameSize()
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\Bag.pyo
# Compiled at: 2009-12-01 03:22:38
import logging

class Bag:

    def __init__(self, slotCount):
        self.__contents = [
         None] * slotCount
        return

    def store(self, slotIndex, item, destroyItem=True):
        if slotIndex < len(self.__contents):
            oldItem = self.__contents[slotIndex]
            if oldItem is not None and destroyItem:
                oldItem.destroy()
            self.__contents[slotIndex] = item
        else:
            logging.error('SlotIndex (%s) out of range (%s) - ignoring store', slotIndex, len(self.__contents))
        return

    def getItem(self, slotIndex):
        item = None
        if slotIndex < len(self.__contents):
            item = self.__contents[slotIndex]
        else:
            logging.error('SlotIndex (%s) out of range (%s) - returning None Item', slotIndex, len(self.__contents))
        return item

    def destroy(self):
        for i in range(self.getSlotCount()):
            self.store(i, None)

        return

    def getSlotCount(self):
        return len(self.__contents)

    contents = property((lambda self: tuple(self.__contents)))


# return  # was bare module-level return

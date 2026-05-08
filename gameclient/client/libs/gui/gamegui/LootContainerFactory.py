# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\LootContainerFactory.pyo
# Compiled at: 2009-12-01 03:22:30
from panda3d.core import Vec3
from proto.framework.Configurable import Configurable
from proto.gui.VerticalGroup import VerticalGroup
from proto.gui.ScrolledFrame import ScrolledFrame
from proto.gui.ScrolledWindow import ScrolledWindow
from client.libs.network.Protocol import BI_LootBag
from client.libs.network.ProtocolDatatypes import BagID
from client.libs.gui.WindowConfigurationMixin import WindowConfigurationMixin

class LootContainerFactory(Configurable, WindowConfigurationMixin):

    def __init__(self, configPath, itemSlotFactory):
        self.itemSlotFactory = itemSlotFactory
        WindowConfigurationMixin.__init__(self)
        self.displayNumItems = 4
        self.lootContainerPos = Vec3(20, 0, 100)
        self.scrollIncrement = 10
        self.delayBetweenIncrements = 1
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def createLootContainer(self, numSlots, **kwds):
        scrollWindow = None
        if self.itemSlotFactory:
            itemSlots = [slotID for slotID in range(numSlots)]
            elementDimensions = self.itemSlotFactory.getItemSlotWithLabelDimensions()
            content = VerticalGroup(self.verticalBorder, self.verticalSpacing, itemSlots)
            size = (
             elementDimensions[0], (elementDimensions[2] + self.verticalSpacing) * self.displayNumItems + self.verticalBorder)
            sf = ScrolledFrame(relief=None, size=size, contents=content)
            if numSlots > self.displayNumItems:
                scrollDownButton = self.scrollDownButton
                scrollUpButton = self.scrollUpButton
            else:
                scrollDownButton = None
                scrollUpButton = None
            scrollWindow = ScrolledWindow(templateBorder=self.templateBorder, templateFill=self.templateFill, colorFill=self.colorFill, closeButton=self.closeButton, scrollDownButton=scrollDownButton, scrollUpButton=scrollUpButton, border=self.windowBorder, scrollIncrement=self.scrollIncrement, delayBetweenIncrements=self.delayBetweenIncrements, contents=sf)
            scrollWindow.itemSlots = itemSlots
            scrollWindow.vg = content
        return scrollWindow

    def setDisplayNumItems(self, numItems):
        self.displayNumItems = numItems
        return

    def setLootContainerPos(self, data):
        self.lootContainerPos = data
        return

    def setScrollIncrement(self, increment):
        self.scrollIncrement = increment
        return

    def setDelayBetweenIncrements(self, delay):
        self.delayBetweenIncrements = delay
        return


# return  # was bare module-level return

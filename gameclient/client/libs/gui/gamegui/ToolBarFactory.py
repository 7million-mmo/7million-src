# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\ToolBarFactory.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from panda3d.core import Vec4
from proto.framework.Configurable import Configurable
from proto.gui.HorizontalGroup import HorizontalGroup
from proto.gui.FrameTemplate import FrameTemplate
from client.libs.network.ProtocolBag import *
import client.libs.globalObjects as globalObjects
from client.libs.gui.gamegui.ToolBar import ToolBar

class ToolBarFactory(Configurable):

    def __init__(self, configPath):
        self.setScaleSmall(0.4)
        self.setScaleBig(1.0)
        self.setScaleInitial(0.8)
        self.setDuration(1.0)
        self.horizontalSpacing = 1
        self.horizontalBorder = 1
        self.tooltipTextID = None
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def createToolBar(self, numSlots):
        isf = globalObjects.getItemSlotFactory()
        params = {}
        if self.tooltipTextID is not None:
            params['tooltipTextID'] = self.tooltipTextID
        itemSlots = [slotID for slotID in range(numSlots)]
        hg = HorizontalGroup(self.horizontalBorder, self.horizontalSpacing, itemSlots)
        for (index, slot) in enumerate(itemSlots):
            slot.setClickHandler(self.__clickHandler, index)

        toolbar = ToolBar(hg, scaleInitial=self.scaleInitial, scaleSmall=self.scaleSmall, scaleBig=self.scaleBig, duration=self.duration)
        toolbar.itemSlots = itemSlots
        return toolbar

    def __clickHandler(self, slot, index):
        messenger.send('toolbar-item-click', [slot, index])
        return

    def setScaleSmall(self, scale):
        self.scaleSmall = scale
        return

    def setScaleBig(self, scale):
        self.scaleBig = scale
        return

    def setScaleInitial(self, scale):
        self.scaleInitial = scale
        return

    def setDuration(self, duration):
        self.duration = duration
        return

    def setHorizontalSpacing(self, value):
        self.horizontalSpacing = value
        return

    def setHorizontalBorder(self, value):
        self.horizontalBorder = value
        return

    def setTooltipTextID(self, value):
        self.tooltipTextID = value
        return


# return  # was bare module-level return

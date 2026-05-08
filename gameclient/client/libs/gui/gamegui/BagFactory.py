# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\BagFactory.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from proto.framework.Configurable import Configurable
from proto.engine.Font import Font
from proto.gui.HorizontalGroup import HorizontalGroup
from proto.gui.VerticalGroup import VerticalGroup
from proto.gui.Label import Label
from proto.gui.ClosableWindow import ClosableWindow
import client.libs.globalObjects as globalObjects
from client.libs.gui.gamegui.MainBagWindow import MainBagWindow
from client.libs.network.Protocol import BI_MainBag
from client.libs.gui.WindowConfigurationMixin import WindowConfigurationMixin
from panda3d.core import Vec3, Vec4, TextNode

class BagFactory(Configurable, WindowConfigurationMixin):

    def __init__(self, configPath, itemSlotFactory):
        self.itemSlotFactory = itemSlotFactory
        WindowConfigurationMixin.__init__(self)
        self.font = None
        self.fontSize = 0
        self.fontColor = Vec4(0, 0, 0, 0)
        self.namePos = Vec3(0, 0, 0)
        self.nameTrim = 180
        self.bagWidth = 4
        self.minimalDimensions = None
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def destroy(self):
        WindowConfigurationMixin.destroy(self)
        self.itemSlotFactory = None
        self.font = None
        return

    def createBag(self, bagID, numSlots, slotsPerRow=None, **kwds):
        if not slotsPerRow:
            slotsPerRow = self.bagWidth
        itemSlots = [slotID for slotID in range(numSlots)]
        slotGroups = [_[2] for startIndex in range(0, len(itemSlots), slotsPerRow)]
        content = VerticalGroup(self.verticalBorder, self.verticalSpacing, [_[3] for slots in slotGroups])
        kwds['templateBorder'] = self.templateBorder
        kwds['templateFill'] = self.templateFill
        kwds['closeButton'] = self.closeButton
        kwds['colorFill'] = self.colorFill
        kwds['decoration'] = self.decoration
        kwds['decorationPos'] = self.decorationPos
        kwds['border'] = self.windowBorder
        kwds['contents'] = content
        kwds['minimalDimensions'] = self.minimalDimensions
        if bagID == BI_MainBag:
            kwds['font'] = self.font
            kwds['fontSize'] = self.fontSize
            kwds['fontColor'] = self.fontColor
            window = MainBagWindow(**kwds)
        else:
            window = ClosableWindow(**kwds)
        for itemSlot in itemSlots:
            isg = self.itemSlotFactory.createItemSlotGraphicInstance()
            isg.setPos(itemSlot.getPos())
            isg.reparentTo(window.frame)

        content.stash()
        window.frame.flattenStrong()
        content.unstash()
        window.itemSlots = itemSlots
        if globalObjects.itemFactory:
            bag = globalObjects.itemFactory.getBag(int(bagID))
            if bag is not None:
                nameText = bag.getName()
                nameLabel = Label(text=nameText, frameColor=(0, 0, 0, 0), text_align=TextNode.ALeft, text_font=self.font, text_scale=(float(self.fontSize), -float(self.fontSize)), text_fg=self.fontColor, textMayChange=0, text_trim=self.nameTrim)
                nameLabel.reparentTo(window.frame)
                nameLabel.setPos(self.namePos)
                im = globalObjects.getIconResourceManager()
                if im:
                    icon = im.getIcon(bag.iconID)
                    if icon:
                        icon.reparentTo(window.frame)
                        icon.setPos(Vec3(self.decorationPos[0], 0, self.decorationPos[1]))
        else:
            logging.warning('tried to access global itemfactory, but it is not set yet')
        return window

    def setFont(self, data):
        self.font = Font(data).getTextFont()
        return

    def setFontSize(self, data):
        self.fontSize = data
        return

    def setFontColor(self, data):
        self.fontColor = data
        return

    def setNamePos(self, data):
        self.namePos = data
        return

    def setBagWidth(self, data):
        self.bagWidth = data
        return

    def setMinimalDimensions(self, data):
        self.minimalDimensions = data
        return

    def setNameTrim(self, data):
        self.nameTrim = data
        return


# return  # was bare module-level return

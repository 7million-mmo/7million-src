# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\TooltipFactory.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from math import ceil
from direct.gui.DirectGui import DirectLabel
from panda3d.core import Vec3, Vec4, TextProperties, TextPropertiesManager, TextNode
from proto.framework.Configurable import Configurable
from proto.gui.Frame import Frame
from proto.gui.FrameTemplate import FrameTemplate
from proto.gui.utilities import extractParams
from proto.engine.Font import Font
from client.libs.gui.WindowConfigurationMixin import WindowConfigurationMixin
import client.libs.globalObjects as globalObjects
from client.libs.network.Protocol import rarityCodeToString

class TooltipFactory(Configurable, WindowConfigurationMixin):
    Left = 0
    Right = 1
    Calc = 2
    Pivot = 3
    Moving = 4
    RightCorner = 5

    def __init__(self, configPath):
        WindowConfigurationMixin.__init__(self)
        self.textProperties = {}
        self.alignmentOffset = Vec3(0, 0, 0)
        self.sortOrder = 10
        self.pivotPointPosition = Vec3(0, 0, 0)
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def createTooltip(self, item, **kwds):
        self.item = item
        sizeX = 0
        sizeY = 0
        if self.item is None:
            return
        colorBorder = None
        if hasattr(item, 'getTooltipBorderColor'):
            colorBorder = item.getTooltipBorderColor()
        if colorBorder is None:
            colorBorder = Vec4(1, 1, 1, 1)
        description = self.item.getTooltipText()
        return self.createTextElement(description, self.colorFill, colorBorder, self.templateBorder, self.templateFill, Vec4(1, 1, 1, 1), self.textScaling, self.textFont, **kwds)

    def createTextElement(self, text, colorFill, colorBorder, templateBorder, templateFill, textColor, textScaling, textFont, guiBin='gui-mouse', **kwds):
        label_kwds = extractParams(kwds, 'label_')
        textLabel = DirectLabel(text=text, relief=None, frameColor=(0, 0, 0, 0), text_align=TextNode.ALeft, text_fg=textColor, text_font=textFont, text_scale=(float(textScaling), -float(textScaling)), textMayChange=0, **label_kwds)
        bounds = textLabel.getBounds()
        sizeX = ceil(self.textMargin[0] * 2.0 + (bounds[1] - bounds[0]))
        sizeY = ceil(self.textMargin[2] * 2.0 + (bounds[3] - bounds[2]))
        textOffset = Vec3(bounds[0], 0, bounds[2])
        textElement = Frame(frameSize=(0, sizeX, sizeY, 0), colorFill=colorFill, colorBorder=colorBorder, templateBorder=templateBorder, templateFill=templateFill, relief=None, sortOrder=self.sortOrder, **kwds)
        textLabel.reparentTo(textElement)
        textLabel.setPos(self.textMargin - textOffset)
        textElement.setBin(guiBin, 0)
        textElement.setName('ToolTip')
        return textElement

    def calcTooltipPosition(self, displayingIS, tooltip, direction=Calc, position=Vec3(0, 0, 0)):
        if direction == TooltipFactory.Pivot:
            position = self.pivotPointPosition - tooltip.getDimensions()
        elif direction == TooltipFactory.Moving:
            position = self.__calcDynamicPositionMovingTooltip(tooltip, position)
        elif direction == TooltipFactory.RightCorner:
            position = Vec3(displayingIS.getWidth(), 0, 0)
        else:
            position = self.__calcDynamicPositionItemSlotTooltip(displayingIS, tooltip, direction)
        position = Vec3(ceil(position[0]), ceil(position[1]), ceil(position[2]))
        return position

    def __calcDynamicPositionMovingTooltip(self, tooltip, position):
        anchorPoint = position
        offset = Vec3(0, 0, 0)
        sSanchorPoint = render2d.getRelativePoint(globalObjects.getTopLeft4by3(), anchorPoint)
        sSanchorPointDiag = render2d.getRelativePoint(globalObjects.getTopLeft4by3(), anchorPoint + tooltip.getDimensions())
        if sSanchorPointDiag[0] > 1.0:
            offset.setX(sSanchorPointDiag[0] - 1.0)
        elif sSanchorPoint[0] < -1.0:
            offset.setX(sSanchorPoint[0] + 1.0)
        if sSanchorPoint[2] > 1.0:
            offset.setZ(sSanchorPoint[2] - 1.0)
        elif sSanchorPointDiag[2] < -1.0:
            offset.setZ(sSanchorPointDiag[2] + 1.0)
        return self.__applyOffset(sSanchorPoint, offset, tooltip.getParent())

    def __calcDynamicPositionItemSlotTooltip(self, displayingIS, tooltip, direction):
        alignmentOffsets = []
        alignmentOffsets.append(Vec3(-self.alignmentOffset[0], 0, -self.alignmentOffset[2]))
        alignmentOffsets.append(Vec3(self.alignmentOffset[0], 0, -self.alignmentOffset[2]))
        tooltipDimensions = displayingIS.getRelativeVector(tooltip, tooltip.getDimensions())
        anchorPoints = []
        anchorPoints.append(Vec3(-tooltipDimensions[0], 0, -tooltipDimensions[2]) + alignmentOffsets[0])
        anchorPoints.append(Vec3(displayingIS.getWidth(), 0, -tooltipDimensions[2]) + alignmentOffsets[1])
        if direction == TooltipFactory.Calc:
            itemSlotCenter = render2d.getRelativePoint(displayingIS, Vec3(displayingIS.getWidth() / 2.0, 0, displayingIS.getHeight() / 2.0))
            if itemSlotCenter[0] < 0.0:
                anchorPointIndex = 1
            else:
                anchorPointIndex = 0
        else:
            anchorPointIndex = direction
        anchorPoint = anchorPoints[anchorPointIndex]
        SSanchorPoint = render2d.getRelativePoint(displayingIS, anchorPoint)
        SSanchorPointDiag = render2d.getRelativePoint(displayingIS, anchorPoint + tooltipDimensions)
        SSItemSlotExtends = render2d.getRelativeVector(displayingIS, displayingIS.getDimensions() + self.alignmentOffset)
        SSItemSlotExtends = Vec3(abs(SSItemSlotExtends[0]), 0, abs(SSItemSlotExtends[2]))
        offset = Vec3(0, 0, 0)
        if SSanchorPointDiag[2] < -1.0 or SSanchorPoint[2] > 1.0:
            if SSanchorPointDiag[2] < -1.0:
                offset.setZ(SSanchorPointDiag[2] + 1.0)
                if abs(offset[2]) < SSItemSlotExtends[2]:
                    offset.setZ(-SSItemSlotExtends[2])
            if SSanchorPoint[2] > 1.0:
                offset.setZ(SSanchorPoint[2] - 1.0)
                if abs(offset[2]) < SSItemSlotExtends[2]:
                    offset.setZ(SSItemSlotExtends[2])
        elif SSanchorPointDiag[0] > 1.0:
            offset.setX(SSanchorPointDiag[0] - 1.0)
            if abs(offset[0]) < SSItemSlotExtends[0]:
                offset.setX(SSItemSlotExtends[0])
        if SSanchorPoint[0] < -1.0:
            offset.setX(SSanchorPoint[0] + 1.0)
            if abs(offset[0]) < SSItemSlotExtends[0]:
                offset.setX(-SSItemSlotExtends[0])
        return self.__applyOffset(SSanchorPoint, offset, tooltip.getParent())

    def __applyOffset(self, SSanchorPoint, offset, targetNode):
        SSanchorPoint = SSanchorPoint - offset
        finalAnchorPoint = targetNode.getRelativePoint(render2d, SSanchorPoint)
        finalAnchorPoint.setX(ceil(finalAnchorPoint[0]))
        finalAnchorPoint.setZ(ceil(finalAnchorPoint[2]))
        return finalAnchorPoint

    def setTextMargin(self, data):
        self.textMargin = data
        return

    def setTextScaling(self, data):
        self.textScaling = data
        return

    def setTextFont(self, data):
        self.textFont = Font(data).getTextFont()
        return

    def setAlignmentOffset(self, data):
        self.alignmentOffset = data
        return

    def setSortOrder(self, data):
        self.sortOrder = data
        return

    def setPivotPointPosition(self, data):
        self.pivotPointPosition = data
        return


# return  # was bare module-level return

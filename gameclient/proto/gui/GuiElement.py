# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\GuiElement.pyo
# Compiled at: 2009-12-01 03:22:47
import logging, weakref
from panda3d.core import Vec3, NodePath, TextNode
from direct.interval.IntervalGlobal import Sequence, Wait, Func
import direct.gui.DirectGuiGlobals as DGG
from proto.gui.utilities import isCursorHidden, hideAllTooltips

class GuiElement:
    TooltipFactory = None
    tooltipShowMask = -1

    @staticmethod
    def setTooltipShowMask(mask):
        GuiElement.tooltipShowMask = mask
        hideAllTooltips()
        return

    def __init__(self, name=None, kwds=None):
        self.__name = name
        self.tooltip = None
        self.tooltipText = None
        self.__tooltipParent = weakref.ref(self)
        self.__showTooltipsOnWindow = False
        self.__tooltipPlacementStrategy = None
        self.__tooltipDelay = 0
        self.__tooltipShowMask = 1
        self.__tooltipInterval = None
        self.__tooltipWordWrap = 24
        self.__textTrim = None
        self.__textTrimlines = 1
        self.__textFont = None
        self.__textScale = None
        self.__textFg = None
        if kwds:
            self.__prepareTextTrimming(kwds)
            if 'text' in kwds:
                kwds['text'] = self.__trimText(kwds['text'], self.__textTrimlines)
            self.resolveTextIDs(kwds)
            self.__showTooltipsOnWindow = kwds.pop('tooltipDisplayedOnParentWindow', False)
            self.__tooltipPlacementStrategy = kwds.pop('tooltipPlacementStrategy', None)
            self.__tooltipDelay = kwds.pop('tooltipDelay', 0)
            self.__tooltipWordWrap = kwds.pop('tooltipWordWrap', 24)
            self.__tooltipShowMask = kwds.pop('tooltipShowMask', 1)
            self.resolveTooltipTextIDs(kwds)
        return

    def destroy(self):
        self.destroyTooltip()
        self.tooltipText = None
        self.__textTrim = None
        self.__textTrimlines = 1
        self.__textFont = None
        self.__textScale = None
        self.__textFg = None
        self.textID = None
        self.textCatalog = None
        return

    def _destroy(self, baseClass):
        baseClass.destroy(self)
        GuiElement.destroy(self)
        return

    def destroyInterval(self):
        if self.__tooltipInterval is not None:
            self.__tooltipInterval.finish()
            self.__tooltipInterval = None
        return

    def destroyTooltip(self):
        self.destroyInterval()
        if self.tooltip:
            self.tooltip.destroy()
            self.tooltip = None
        return

    def getElementName(self):
        return self.__name

    def getElements(self):
        return

    def getAllElements(self, withNames=None):
        ret = self.getElements()
        if ret and type(ret) == list:
            if withNames:
                ret = []
                for element in self.getElements():
                    if element and element.getElementName() and element.getElementName() in withNames:
                        ret.append(element)

            for element in self.getElements():
                if element:
                    ret.extend(element.getAllElements(withNames))

        else:
            ret = []
        return ret

    def getDimensions(self):
        geoms = self['geom']
        if type(geoms) != tuple:
            geoms = (
             geoms,)
        maxDimension = Vec3(0, 0, 0)
        for geom in geoms:
            if geom and hasattr(geom, 'getTightBounds') and not (hasattr(geom, 'isEmpty') and geom.isEmpty()):
                bounds = geom.getTightBounds()
                if bounds is None:
                    currentDimension = self.getFrameDimension()
                else:
                    currentDimension = bounds[1] - bounds[0]
                    scale = self.getScale()
                    currentDimension = Vec3(currentDimension[0] * scale[0], currentDimension[1] * scale[1], currentDimension[2] * scale[2])
            elif self['image'] is not None:
                imageScale = self['image_scale']
                currentDimension = Vec3(abs(imageScale[0]), abs(imageScale[1]), abs(imageScale[2])) * 2.0
            else:
                currentDimension = self.getFrameDimension()
            maxDimension = maxDimension.fmax(currentDimension)

        return maxDimension

    def getFrameDimension(self):
        if self.guiItem.hasFrame():
            frame = self.guiItem.getFrame()
            return Vec3(frame[1] - frame[0], 0, abs(frame[2] - frame[3]))
        else:
            return Vec3(0, 0, 0)
        return

    def setPos(self, pos):
        return

    def reparentTo(self, parent, order=0):
        return

    def hide(self):
        return

    def show(self):
        return

    def isHidden(self):
        return False

    def isStashed(self):
        return False

    def enable(self):
        self['state'] = DGG.NORMAL
        return

    def disable(self):
        self['state'] = DGG.DISABLED
        return

    def isEnabled(self):
        return self['state'] == DGG.NORMAL

    def wantsTooltip(self):
        return self.tooltipText is not None

    def showTooltipsOnWindow(self):
        return self.__showTooltipsOnWindow

    def setTooltipParent(self, parent):
        if parent is not None:
            self.__tooltipParent = weakref.ref(parent)
        return

    def prepareTooltip(self):
        self.setTooltipText(self.tooltipText)
        if self.tooltip is not None:
            self.__reparentTooltip()
            self.hideTooltip()
        return

    def setTooltip(self, tooltip):
        self.destroyTooltip()
        self.tooltip = tooltip
        self.unbind(DGG.WITHIN)
        self.unbind(DGG.WITHOUT)
        if tooltip is not None:
            self.bind(DGG.WITHIN, self.within)
            self.bind(DGG.WITHOUT, self.without)
            self.hideTooltip()
        return

    def setTooltipText(self, text):
        self.tooltipText = text
        if GuiElement.TooltipFactory:
            if text is not None:
                self.setTooltip(GuiElement.TooltipFactory.createTooltip(self, label_text_wordwrap=self.__tooltipWordWrap))
            else:
                self.destroyTooltip()
        return

    def getTooltipText(self):
        return self.tooltipText

    def getTooltip(self):
        return self.tooltip

    def within(self, mouseWatcher):
        if not isCursorHidden():
            self.showTooltip()
        return

    def without(self, mouseWatcher):
        if not isCursorHidden():
            self.hideTooltip()
        return

    def __reparentTooltip(self):
        parent = self.__tooltipParent()
        if parent is None:
            parent = self
        self.tooltip.reparentTo(parent)
        return parent

    def __unstashTooltip(self):
        if self.tooltip is not None:
            self.tooltip.unstash()
        return

    def showTooltip(self):
        self.destroyInterval()
        if self.tooltip is not None:
            if self.shouldTooltipBeShown() and GuiElement.TooltipFactory:
                parent = self.__reparentTooltip()
                self.tooltip.stash()
                placement = {}
                if self.__tooltipPlacementStrategy is not None:
                    placement['direction'] = self.__tooltipPlacementStrategy
                self.tooltip.setPos(GuiElement.TooltipFactory.calcTooltipPosition(parent, self.tooltip, **placement))
                self.__tooltipInterval = Sequence(Wait(self.__tooltipDelay), Func(self.__unstashTooltip))
                self.__tooltipInterval.start()
        return

    def shouldTooltipBeShown(self):
        return GuiElement.tooltipShowMask & self.__tooltipShowMask

    def hideTooltip(self):
        self.destroyInterval()
        if self.tooltip:
            self.tooltip.stash()
        return

    def bind(self, event, command, extraArgs=[]):
        return

    def unbind(self, event):
        return

    def resolveTextIDs(self, kwds):
        self.textID = kwds.pop('textID', None)
        self.textCatalog = kwds.pop('textCatalog', None)
        textParams = kwds.pop('textParams', {})
        if type(textParams) != type({}):
            logging.warning('textParams is not a dictionary, ignoring it')
            textParams = {}
        if self.textID is not None and self.textCatalog is not None:
            kwds['text'] = self.__trimText(self.textCatalog(self.textID, decodeStringEscape=True, **textParams), self.__textTrimlines)
        return

    def resolveTooltipTextIDs(self, kwds):
        textID = kwds.pop('tooltipTextID', None)
        textCatalog = kwds.pop('tooltipTextCatalog', None)
        if textID is not None and textCatalog is not None:
            kwds['tooltipText'] = textCatalog(textID, decodeStringEscape=True)
        self.tooltipText = kwds.pop('tooltipText', None)
        return

    def updateTextParams(self, **params):
        if self.textID is not None and self.textCatalog is not None:
            self.trimText(self.textCatalog(self.textID, decodeStringEscape=True, **params))
            self.resetFrameSize()
        return

    def __prepareTextTrimming(self, kwds):
        if 'text_trim' in kwds:
            self.__textTrim = kwds.pop('text_trim')
        if 'text_trimlines' in kwds:
            self.__textTrimlines = kwds.pop('text_trimlines')
        if 'text_font' in kwds:
            self.__textFont = kwds['text_font']
        if 'text_scale' in kwds:
            self.__textScale = kwds['text_scale'][0]
        if 'text_fg' in kwds:
            self.__textFg = kwds['text_fg']
        return

    def __trimText(self, text, numLines):
        if numLines == 0:
            return ''
        if text is not None and not isinstance(text, str):
            text = getattr(text, 'value', None) or str(text)
        if text and self.__textTrim and numLines > 0:
            trimSuffix = '...'
            if self.__textScale != 0:
                tn = TextNode('temp')
                tn.setFont(self.__textFont)
                width = tn.calcWidth(text)
                targetWidth = float(self.__textTrim) / self.__textScale
                if width <= targetWidth:
                    return text
                suffixWidth = tn.calcWidth(trimSuffix)
                targetWidthWithoutSuffix = targetWidth - suffixWidth
                if targetWidth > 0:
                    l = 0
                    r = len(text)
                    m = r
                    foundSpace = -1
                    while l < r:
                        m = (l + r) // 2
                        textWidth = tn.calcWidth(text[:m])
                        if textWidth < targetWidthWithoutSuffix:
                            l = m + 1
                        else:
                            latestSpaceIdx = text[:m].rfind(' ')
                            if textWidth < targetWidth and latestSpaceIdx > 0 and foundSpace < 0:
                                foundSpace = latestSpaceIdx
                            r = m

                    if tn.calcWidth(text[:m]) > targetWidth:
                        m = max(0, m - 1)
                    if numLines > 1:
                        if foundSpace >= 0:
                            return text[:foundSpace] + '\n' + self.__trimText(text[foundSpace + 1:], numLines - 1)
                        else:
                            nextFoundSpace = text[m:].find(' ')
                            if nextFoundSpace > 0 and numLines > 1:
                                return text[:m] + trimSuffix + '\n' + self.__trimText(text[nextFoundSpace + 1:], numLines - 1)
                            else:
                                return text[:m] + trimSuffix
                    else:
                        return text[:m] + trimSuffix
        return text

    def trimText(self, text):
        splitText = text.split('\n')
        if len(splitText) > 0:
            splitText[0] = self.__trimText(splitText[0], self.__textTrimlines)
        self['text'] = ('\n').join(splitText)
        self.resetFrameSize()
        return

    def getTextTrimlines(self):
        return self.__textTrimlines

    def getTextFont(self):
        return self.__textFont

    def getTextScale(self):
        return self.__textScale

    def getTextFg(self):
        return self.__textFg


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\MainBagWindow.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from panda3d.core import Vec3, Vec4, TextNode
from proto.gui.Label import Label
from proto.gui.HorizontalGroup import HorizontalGroup
from proto.gui.ClosableWindow import ClosableWindow
from proto.gui.Button import Button
from proto.gui.Graphics2D import v2t3
from proto.gui.OrderedGeom import OrderedGeom
from proto.gui.GuiElement import GuiElement
from proto.framework.Service import handle
from proto.framework.Configurable import Configurable
from proto.framework.TextCatalog import TextCatalog
from proto.engine.TextureModel import TextureModel
from client.libs.Money import Money
from client.libs.gui.gamegui.ButtonUtilsMixIn import ButtonUtilsMixIn
import client.libs.globalObjects as globalObjects

class MainBagWindow(ButtonUtilsMixIn, ClosableWindow, Configurable):

    def __init__(self, resizeHandler=None, **kwds):
        self.clickHandlerInstance = None
        self.font = kwds.pop('font', None)
        self.fontSize = kwds.pop('fontSize', 0)
        self.fontColor = kwds.pop('fontColor', Vec4(0, 0, 0, 0))
        content = kwds.pop('contents', None)
        if content:
            self.moneyLabel = Label(text='', frameColor=(0, 0, 0, 0), text_align=TextNode.ALeft, text_font=self.font, text_scale=(float(self.fontSize), -float(self.fontSize)), text_fg=self.fontColor, textMayChange=1)
            if content.elements:
                previousItem = content.elements[-1]
                previousDims = previousItem.getDimensions()
            else:
                previousDims = Vec3(0, 0, 0)
            self.buttonName = 'subscriptionStatus'
            self.button = []
            self.loadButtonsData({})
            self.subscriptionButton = None
            self.subscriptionButtonDisabled = None
            Configurable.__init__(self, 'data/config/mainBagWindow.ini')
            self.initialize()
            self.createButtons(self.__buttonsData)
            self.moneyGroup = HorizontalGroup(0, 0, [self.subscriptionButton, self.subscriptionButtonDisabled, self.moneyLabel], elementAlignments=[HorizontalGroup.ALeft, HorizontalGroup.ALeft, HorizontalGroup.ARight], minimalDimensions=Vec3(previousDims[0], 0, 0))
            content.addElement(self.moneyGroup)
            self.updateMoney()
            kwds['contents'] = content
        ClosableWindow.__init__(self, resizeHandler, **kwds)
        return

    def updateMoney(self):
        (dollars, cents) = Money.getDollarsCents()
        self.moneyLabel['text'] = TextCatalog.getClienttext('moneyWithCoinsDisplayText', dollars=dollars, cents=cents, coins=Money.getCoinString(), decodeStringEscape=True)
        self.moneyLabel.resetFrameSize()
        self.moneyGroup.update()
        return

    def getButton(self, name):
        return (self.subscriptionButton, self.subscriptionButtonDisabled)

    def createButtons(self, data):
        tooltipFactory = globalObjects.getTooltipFactory()
        if tooltipFactory is None:
            logging.warning('Cannot create tooltips for the ActionBar buttons, because the tooltipFactory has not been istantiated yet')
        else:
            GuiElement.TooltipFactory = tooltipFactory
        self.subscriptionButton = self.createButton(data['subscriptionStatus'], '', self.buttonName)
        self.subscriptionButtonDisabled = self.createButton(data['subscriptionStatusDisabled'], '', self.buttonName, 'Disabled')
        self.enable('', False)
        return

    def createButton(self, geomPath, prefix, name, suffix=''):
        if geomPath:
            textureModel = TextureModel(geomPath)
            if textureModel:
                b = Button(relief=None, geom=textureModel, name=name + suffix, pressEffect=0)
                textKey = prefix + name.capitalize() + suffix
                b.tooltipText = TextCatalog.getClienttext(textKey, decodeStringEscape=True)
                b.setTooltipText(b.tooltipText)
                return b
        return

    def loadButtonsData(self, data):
        self.__buttonsData = data
        return


# return  # was bare module-level return

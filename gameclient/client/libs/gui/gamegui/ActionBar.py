# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\ActionBar.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from panda3d.core import Vec3
from proto.framework.Configurable import Configurable
from proto.framework.TextCatalog import TextCatalog
from proto.gui.HorizontalGroup import HorizontalGroup
from proto.gui.OrderedGeom import OrderedGeom
from proto.gui.GuiElement import GuiElement
from proto.gui.Button import Button
from client.libs.gui.gamegui.ButtonUtilsMixIn import ButtonUtilsMixIn
from client.libs.TutorialLogic import isTutorialEnabled
import client.libs.globalObjects as globalObjects

class ActionBar(Configurable, ButtonUtilsMixIn, HorizontalGroup):

    def __init__(self, configPath, clickHandlerInstance=None):
        self.buttonNames = [1, 2, 3, 4, 5, 6, 7, 8]
        self.clickHandlerInstance = clickHandlerInstance
        HorizontalGroup.__init__(self, 0, 0)
        self.setPos(Vec3(0, 0, -25))
        self.setBorder(0)
        self.setSpacing(0)
        self.setTooltipWordWrap(24)
        self.loadButtonsData({})
        Configurable.__init__(self, configPath)
        self.initialize()
        self.createButtons(self.__buttonsData)
        self.hideButton('leave')
        self.hideButton('kick')
        self.hideButton('gotStar')
        self.setPos(self.pos - self.getDimensions() / 2.0)
        self.reparentTo(globalObjects.getBottomCenter())
        return

    def destroy(self):
        GuiElement.TooltipFactory = None
        self.clickHandlerInstance = None
        self.buttonNames = None
        HorizontalGroup.destroy(self)
        return

    def hide(self):
        self.stash()
        return

    def show(self):
        self.unstash()
        return

    def update(self):
        HorizontalGroup.update(self)
        if isTutorialEnabled():
            self.hide()
        return

    def getButton(self, name):
        button = None
        buttonDisabled = None
        if name in self.buttonNames:
            index = self.buttonNames.index(name)
            if index * 2 < len(self.elements):
                (button, buttonDisabled) = self.elements[index * 2:index * 2 + 2]
        return (
         button, buttonDisabled)

    def createButtons(self, data):
        tooltipFactory = globalObjects.getTooltipFactory()
        if tooltipFactory is None:
            logging.warning('Cannot create tooltips for the ActionBar buttons, because the tooltipFactory has not been istantiated yet')
        else:
            GuiElement.TooltipFactory = tooltipFactory
        for key in self.buttonNames:
            geom = OrderedGeom(data.get(key, None), {'Clicked': 1, 'MO': 2, 'Disabled': 3}).geom
            self.addElement(self.createButton(geom, key))
            disabledGeom = None
            if type(geom) == tuple and len(geom) >= 4:
                disabledGeom = geom[3]
            self.addElement(self.createButton(disabledGeom, key, 'Disabled'))
            self.enable(key)

        return

    def createButton(self, geom, name, suffix=''):
        sname = str(name)
        if geom:
            b = Button(relief=None, geom=geom, name=sname + suffix, holder=self.clickHandlerInstance, pressEffect=0)
        else:
            b = Button(frameSize=(0, 46, 46, 0), name=sname + suffix, holder=self.clickHandlerInstance, pressEffect=0)
        b.placeTooltipAtPivot = True
        textKey = 'tooltipActionBar' + sname.capitalize() + suffix
        b.tooltipText = TextCatalog.getClienttext(textKey, decodeStringEscape=True)
        self.createTooltip(b, label_text_wordwrap=self.__tooltipWordWrap)
        return b

    def updateStarButtonTooltip(self, selectedCharReceivedStar, isTemporaryCharacter):
        (bEn, bDis) = self.getButton('star')
        if bDis is None:
            return
        suffix = ''
        if isTemporaryCharacter:
            suffix = '_Temporary'
        elif selectedCharReceivedStar:
            suffix = '_Received'
        textKey = 'tooltipActionBarStarDisabled' + suffix
        bDis.tooltipText = TextCatalog.getClienttext(textKey, decodeStringEscape=True)
        ButtonUtilsMixIn.createTooltip(self, bDis, label_text_wordwrap=self.__tooltipWordWrap)
        return

    def updateHeartButtonTooltip(self, charSelected, numHearts, isTemporaryCharacter):
        (bEn, bDis) = self.getButton('heart')
        if bEn is None or bDis is None:
            return
        suffix = ''
        if isTemporaryCharacter:
            suffix = '_Temporary'
        elif charSelected and numHearts == 0:
            suffix = '_NoHeart'
        textKeyEnabled = 'tooltipActionBarHeart'
        textKeyDisabled = textKeyEnabled + 'Disabled' + suffix
        bEn.tooltipText = TextCatalog.getClienttext(textKeyEnabled, hearts=numHearts, decodeStringEscape=True)
        bDis.tooltipText = TextCatalog.getClienttext(textKeyDisabled, hearts=numHearts, decodeStringEscape=True)
        ButtonUtilsMixIn.createTooltip(self, bEn, label_text_wordwrap=self.__tooltipWordWrap)
        ButtonUtilsMixIn.createTooltip(self, bDis, label_text_wordwrap=self.__tooltipWordWrap)
        return

    def hideTooltips(self):
        for element in self.getElements():
            if element:
                element.hideTooltip()

        return

    def loadButtonsData(self, data):
        self.__buttonsData = data
        return

    def setTooltipWordWrap(self, data):
        self.__tooltipWordWrap = data
        return


# return  # was bare module-level return

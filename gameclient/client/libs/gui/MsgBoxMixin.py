# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\MsgBoxMixin.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from proto.framework.TextCatalog import TextCatalog
from client.libs.gui.gamegui.DialogFactory import DialogFactory
import client.libs.globalObjects as globalObjects

class MsgBoxMixin:

    def __init__(self):
        self.msgBoxDialog = None
        self.msgBoxDisabledElements = []
        self.usedShadeScreen = False
        return

    def destroy(self):
        if self.msgBoxDialog:
            self.msgBoxDialog.destroy()
            self.msgBoxDialog = None
        return

    def enableElement(self, elementName, enable):
        element = self.getElementByName(elementName)
        if element:
            if enable:
                element.enable()
            else:
                element.disable()
        return

    def enableElements(self, elementList):
        completeList = self.getAllElements()
        completeList.reverse()
        for element in completeList:
            if element in elementList:
                element.enable()
            else:
                element.disable()

        return

    def disableElementsList(self, elementList):
        for element in elementList:
            element.disable()

        return

    def disableElements(self):
        ret = []
        elements = self.getAllElements()
        for element in elements:
            if element.isEnabled():
                ret.append(element)

        self.disableElementsList(ret)
        return ret

    def closeMsgBox(self, buttonId=0):
        if self.usedShadeScreen:
            df = DialogFactory.getSingleton()
            if df:
                df.unShadeWindow()
        self.usedShadeScreen = False
        if self.msgBoxDialog:
            if self.msgBoxDisabledElements:
                self.enableElements(self.msgBoxDisabledElements)
            self.msgBoxDisabledElements = []
            self.msgBoxDialog.destroy()
            self.msgBoxDialog = None
        return

    def __msgBox(self, shadeScreen, *args):
        if self.msgBoxDialog is not None:
            self.closeMsgBox(0)
        df = DialogFactory.getSingleton()
        if df:
            if shadeScreen:
                df.shadeWindow()
                self.usedShadeScreen = True
            self.msgBoxDialog = df.createDialog(*args)
            self.__doMsgBoxSettings(shadeScreen)
        else:
            logging.warning('DialogFactory not instantiated yet - cannot open MessageBox')
        return

    def msgBox(self, text, buttonTextID=None, shadeScreen=False, descriptionText=''):
        if buttonTextID is None:
            buttonTextID = 'buttonOk'
        self.__msgBox(shadeScreen, text, [buttonTextID], [self.closeMsgBox], [[0]], descriptionText)
        return

    def msgBoxYesNo(self, text, buttonTextNo, buttonTextYes, shadeScreen=False):
        self.__msgBox(shadeScreen, text, [buttonTextNo, buttonTextYes], [self.closeMsgBox, self.closeMsgBox], [[0], [1]])
        return

    def msgBoxEx(self, text, buttonTextIDs, pressHandlers, shadeScreen=False, descriptionText=''):
        # Each button's command receives its own button-index as extraArgs,
        # so wrap each index in its own list (matches msgBoxYesNo above).
        params = [[i] for i in range(max(len(buttonTextIDs), len(pressHandlers)))]
        self.__msgBox(shadeScreen, text, buttonTextIDs, pressHandlers, params, descriptionText)
        return

    def __doMsgBoxSettings(self, shadeScreen):
        self.msgBoxDialog.reparentTo(globalObjects.getCenter())
        self.msgBoxDialog.setPos(-self.msgBoxDialog.getDimensions() / 2)
        if not shadeScreen:
            self.msgBoxDisabledElements = self.disableElements()
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\DropDown.pyo
# Compiled at: 2009-12-01 03:22:47
import sys
from panda3d.core import Vec3
import direct.gui.DirectGuiGlobals as DGG
from proto.gui.Window import Window
from proto.gui.HorizontalGroup import HorizontalGroup
from proto.gui.VerticalGroup import VerticalGroup
from proto.gui.Button import Button
from proto.gui.Tab import Tab
from proto.gui.Label import Label
from proto.gui.InputField import InputField
from proto.gui.ScrolledFrame import ScrolledFrame
from proto.gui.ScrolledWindow import ScrolledWindow
from proto.gui.utilities import extractParams, mergeDictionaries, addDefaultParam
from proto.framework.utilities import toUnicode

class DropDown(Window):

    def __init__(self, name=None, holder=None, options=[], defaultIndex=0, minimalWidth=0, openBelow=False, maxHeight=sys.maxsize, hideFirstOption=False, **kwds):
        self.hasInput = kwds.pop('hasInput', True)
        input_kwds = extractParams(kwds, 'input_')
        self.inputEnabled = input_kwds.get('state', DGG.DISABLED)
        self.openBelow = openBelow
        self.maxHeight = maxHeight
        group_kwds = extractParams(kwds, 'group_')
        button_kwds = extractParams(kwds, 'button_')
        window_kwds = extractParams(kwds, 'window_')
        window_kwds['name'] = name
        self.minimalWidth = minimalWidth
        self.hideFirstOption = hideFirstOption
        self.optionGroup_kwds = extractParams(kwds, 'optionGroup_')
        self.optionLabel_kwds = extractParams(kwds, 'optionButton_')
        self.optionFrame_kwds = extractParams(kwds, 'optionFrame_')
        self.button = Tab(name='button', holder=self, **button_kwds)
        self.button.setInactiveGeom()
        if self.hasInput:
            self.inputField = InputField(name='input', holder=self, **input_kwds)
            elementsInGroup = [self.inputField, self.button]
        else:
            self.inputField = None
            elementsInGroup = [self.button]
        self.hg = HorizontalGroup(contents=elementsInGroup, elementAlignments=[HorizontalGroup.ALeft, HorizontalGroup.ARight], **group_kwds)
        if minimalWidth:
            self.hg.setMinimalDimensions(Vec3(minimalWidth, 0, 0))
        Window.__init__(self, contents=self.hg, **window_kwds)
        self.options = []
        self.selectedOption = None
        self.option_window = None
        self.__optionSelectHandler = None
        self.__optionClickHandler = None
        self.__optionInputFocusOutHandler = None
        if holder and name:
            funcName = name + 'OptionSelectHandler'
            if hasattr(holder, funcName):
                self.__optionSelectHandler = getattr(holder, funcName)
            funcName = name + 'InputFocusOutHandler'
            if hasattr(holder, funcName):
                self.__optionInputFocusOutHandler = getattr(holder, funcName)
            funcName = name + 'ClickHandler'
            if hasattr(holder, funcName):
                self.__optionClickHandler = getattr(holder, funcName)
        self.setOptions(options, False, defaultIndex)
        return

    def destroy(self):
        self.__optionSelectHandler = None
        self.__optionClickHandler = None
        self.__optionInputFocusOutHandler = None
        self.__destroyOptionsWindow()
        self.optionGroup_kwds = None
        self.optionLabel_kwds = None
        self.optionFrame_kwds = None
        self.hg = None
        self.button.destroy()
        self.button = None
        if self.inputField is not None:
            self.inputField.destroy()
            self.inputField = None
        self.options = []
        Window.destroy(self)
        return

    def enable(self):
        Window.enable(self)
        if self.inputField:
            self.inputField['state'] = self.inputEnabled
        return

    def __createOptionsWindow(self):
        self.__destroyOptionsWindow()
        optionButtons = []
        for (idx, optionOptions) in enumerate(self.options):
            if isinstance(optionOptions, dict):
                btnKwds = dict(self.optionLabel_kwds)
                btnKwds.update(optionOptions)
            else:
                btnKwds = dict(self.optionLabel_kwds)
                btnKwds.setdefault('text', str(optionOptions))
            btn = Button(name='option_%d' % idx, **btnKwds)
            btn['command'] = self.optionButtonClickHandler
            btn['extraArgs'] = [idx]
            optionButtons.append(btn)
        self.option_hg = VerticalGroup(contents=optionButtons, **self.optionGroup_kwds)
        optionDims = self.option_hg.getDimensions()
        dim = self.frame.getDimensions()
        size = (
         max(dim[0], optionDims[0]), max(1, min(optionDims[2], self.maxHeight)))
        sf = ScrolledFrame(relief=None, size=size, contents=self.option_hg)
        if self.minimalWidth:
            self.option_hg.setMinimalDimensions(Vec3(self.minimalWidth, 0, 0))
        self.option_window = ScrolledWindow(contents=sf, **self.optionFrame_kwds)
        if self.openBelow:
            ownDims = self.getDimensions()
            self.option_window.frame.setPos(Vec3(0, 0, ownDims[2]))
        else:
            optWinDims = self.option_window.getDimensions()
            self.option_window.frame.setPos(Vec3(0, 0, -optWinDims[2]))
        self.option_window.reparentTo(self.frame)
        self.option_window.setBin('gui-popup+1', 0)
        return

    def __destroyOptionsWindow(self):
        self.option_hg = None
        if self.option_window is not None:
            self.option_window.destroy()
            self.option_window = None
        return

    def getOptions(self):
        return self.options

    def setOptions(self, options, doCallback=True, selectIndex=0, supressSelection=False):
        self.options = options
        self.__createOptionsWindow()
        if not supressSelection:
            if self.options:
                self.optionButtonClickHandler(selectIndex, doCallback)
            else:
                self.optionButtonClickHandler(None, doCallback)
        return

    def hideOptions(self):
        if self.option_window and not self.option_window.frame.isHidden():
            self.buttonClickHandler()
        return

    def showOptions(self):
        if self.option_window and self.option_window.frame.isHidden():
            self.buttonClickHandler()
        return

    def getSelectedOption(self):
        return self.selectedOption

    def setSelectedOption(self, text, doCallback=False):
        idx = self.__getIndexFromText(text)
        if idx is not None:
            self.optionButtonClickHandler(idx, doCallback)
        return

    def getSelectedText(self):
        return self.inputField.get()

    def setText(self, newText):
        if self.inputField:
            self.inputField.enterText(newText)
        return

    def setFocus(self, val):
        if self.inputField:
            self.inputField['focus'] = val
        return

    def hasFocus(self):
        if self.inputField:
            return self.inputField.hasFocus()
        return False

    def buttonClickHandler(self):
        if self.option_window.frame.isHidden():
            self.option_window.frame.show()
            if self.__optionClickHandler:
                self.__optionClickHandler()
            self.button.setActiveGeom()
        else:
            self.option_window.frame.hide()
            self.button.setInactiveGeom()
        return

    def optionButtonClickHandler(self, index, doCallback=True):
        self.selectedOption = index
        self.hideOptions()
        if self.inputField:
            newText = ''
            if not (self.hideFirstOption and index == 0):
                if index is not None and self.option_hg and index < len(self.option_hg.elements):
                    newText = self.option_hg.elements[index]['text']
            self.inputField.enterText(newText)
        if doCallback:
            self.__doOptionSelectCallback()
        return

    def __doOptionSelectCallback(self):
        if self.__optionSelectHandler:
            element = None
            if self.selectedOption is not None:
                element = self.option_hg.elements[self.selectedOption]
            self.__optionSelectHandler(self.selectedOption, element)
        return

    def __getIndexFromText(self, text):
        ret = None
        if type(text) == type(''):
            text = toUnicode(text)
        searchIdx = 0
        while searchIdx < len(self.option_hg.elements) and ret is None:
            if self.option_hg.elements[searchIdx]['text'] == text:
                ret = searchIdx
            searchIdx = searchIdx + 1

        return ret

    def inputFocusOutHandler(self):
        if self.__optionInputFocusOutHandler and self.inputField:
            self.__optionInputFocusOutHandler(self.inputField.get())
        return

    def inputTextEnteredHandler(self, input):
        self.selectedOption = self.__getIndexFromText(input)
        if self.selectedOption is not None:
            self.optionButtonClickHandler(self.selectedOption, True)
        else:
            self.__doOptionSelectCallback()
        return


# return  # was bare module-level return

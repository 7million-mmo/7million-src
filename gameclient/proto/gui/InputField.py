# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\InputField.pyo
# Compiled at: 2009-12-01 03:22:47
import re
from panda3d.core import Vec3, PGEntry, ButtonHandle, KeyboardButton, NodePath
import direct.gui.DirectGuiGlobals as DGG
from direct.gui.DirectGui import DirectEntry
from proto.gui.GuiElement import GuiElement
from proto.framework.utilities import toUnicode

class InputField(DirectEntry, GuiElement):

    def __init__(self, parent=None, name=None, holder=None, **kwds):
        self.enableScrolling = kwds.pop('enableScrolling', False)
        self.enableLineBreak = kwds.pop('enableLineBreak', False)
        if self.enableScrolling and self.enableLineBreak:
            logging.warning('InputField: Scrolling AND Linebreak is enabled - this may cause strange behaviour')
        allowedRegExStr = kwds.pop('allowedRegEx', None)
        self.maxSize = kwds.pop('maxSize', None)
        self.allowedRegEx = None
        if allowedRegExStr:
            self.allowedRegEx = re.compile(toUnicode(allowedRegExStr), re.UNICODE)
        GuiElement.__init__(self, name, kwds)
        DirectEntry.__init__(self, parent, **kwds)
        self.initialiseoptions(InputField)
        self.__leftText = ''
        self.__rightText = ''
        self.__hasFocus = False
        self.__oldText = self.get()
        self.__oldCursorPos = self.guiItem.getCursorPosition()
        self.focusInHandler = None
        self.focusOutHandler = None
        self.tabHandler = None
        if name and holder:
            self.focusInHandler = getattr(holder, name + 'FocusInHandler', None)
            self['focusInCommand'] = self.__focusIn
            self.focusOutHandler = getattr(holder, name + 'FocusOutHandler', None)
            self['focusOutCommand'] = self.__focusOut
            self.textEnteredHandler = getattr(holder, name + 'TextEnteredHandler', None)
            self['command'] = self.__textEntered
            self.typeHandler = getattr(holder, name + 'TextChangedHandler', None)
            handler = getattr(holder, name + 'PressHandler', None)
            if handler:
                self.bind(DGG.B1PRESS, handler)
            handler = getattr(holder, name + 'ReleaseHandler', None)
            if handler:
                self.bind(DGG.B1RELEASE, handler)
            self.tabHandler = getattr(holder, 'switchInputByTabHandler', None)
        self.bind(DGG.OVERFLOW, self.__overflow)
        self.bind(DGG.TYPE, self.__type)
        self.bind(DGG.ERASE, self.__erase)
        if 'text_fg' in kwds:
            color = kwds['text_fg']
            cursorDef = self.guiItem.getCursorDef()
            if cursorDef is not None:
                if cursorDef.getNumChildren() > 0:
                    cursor = cursorDef.getChild(0)
                    cursor.setColor(color, priority=1)
        return

    def get(self):
        return self.__leftText + DirectEntry.get(self) + self.__rightText

    def set(self, newText):
        self.__leftText = ''
        self.__rightText = ''
        self.__oldText = ''
        if self.maxSize is not None:
            if len(newText) > self.maxSize:
                newText = newText[:self.maxSize]
        if self.allowedRegEx:
            matchText = self.allowedRegEx.search(newText)
            newText = matchText.group()
        while not DirectEntry.set(self, newText) and len(newText) > 0:
            overFlowChar = newText[-1]
            newText = newText[:-1]
            if self.enableScrolling:
                self.__rightText = overFlowChar + self.__rightText

        if not self.__textChanged():
            self.__leftText = ''
            self.__rightText = ''
            self.__oldText = ''
            DirectEntry.set(self, self.__oldText)
        return

    def __textChanged(self):
        newTextComplete = self.get()
        newText = DirectEntry.get(self)
        isOk = self.__isTextOk(newTextComplete)
        if not isOk:
            newText = self.__oldText
            DirectEntry.set(self, self.__oldText)
            self.setCursorPosition(self.__oldCursorPos)
        else:
            newCursorPos = self.guiItem.getCursorPosition()
            self.__oldCursorPos = newCursorPos
        self.__oldText = newText
        return isOk

    def __isTextOk(self, text):
        isOk = True
        if self.allowedRegEx:
            matchText = self.allowedRegEx.search(text)
            isOk = isOk and matchText is not None and matchText.group() == text
        if self.maxSize is not None:
            isOk = isOk and len(text) <= self.maxSize
        return isOk

    def destroy(self):
        self.focusOutHandler = None
        self.textEnteredHandler = None
        self.typeHandler = None
        self.tabHandler = None
        if self.__hasFocus:
            self.__focusOut()
        self._destroy(DirectEntry)
        return

    def __overflow(self, params):
        if self.enableScrolling:
            cursorPos = self.guiItem.getCursorPosition()
            if params.hasKeycode():
                char2Add = u'%c' % params.getKeycode()
                oldText = DirectEntry.get(self)
                newText = oldText[0:cursorPos] + char2Add + oldText[cursorPos:]
                isOk = self.__isTextOk(self.__leftText + newText + self.__rightText)
                if isOk:
                    firstTime = True
                    if cursorPos >= len(oldText) - 1:
                        while not DirectEntry.set(self, newText) and len(newText) > 0 or firstTime:
                            overFlowChar = newText[0]
                            newText = newText[1:]
                            self.__leftText = self.__leftText + overFlowChar
                            firstTime = False

                    else:
                        while not DirectEntry.set(self, newText) and len(newText) > 0 or firstTime:
                            overFlowChar = newText[-1]
                            newText = newText[:-1]
                            self.__rightText = overFlowChar + self.__rightText
                            firstTime = False

                        self.setCursorPosition(cursorPos + 1)
                    self.__oldText = newText
                    newCursorPos = self.guiItem.getCursorPosition()
                    self.__oldCursorPos = newCursorPos
            elif params.hasButton():
                button = params.getButton()
                if button.matches(KeyboardButton.left()):
                    self.__arrowKeyLeft()
                elif button.matches(KeyboardButton.right()):
                    self.__arrowKeyRight()
        return

    def __type(self, params):
        if self.enableScrolling:
            if params.hasKeycode():
                self.__textChanged()
            elif params.hasButton():
                button = params.getButton()
                if button.matches(KeyboardButton.home()):
                    self.__arrowKeyHome()
                elif button.matches(KeyboardButton.end()):
                    self.__arrowKeyEnd()
                elif button.matches(KeyboardButton.tab()):
                    self.__keyTab()
                newCursorPos = self.guiItem.getCursorPosition()
                self.__oldCursorPos = newCursorPos
        if self.typeHandler:
            self.typeHandler(self.get())
        return

    def __erase(self, params):
        oldCursorPos = self.__oldCursorPos
        if self.__textChanged():
            if self.enableScrolling:
                if len(self.__rightText) > 0:
                    charToMove = self.__rightText[0]
                    oldText = DirectEntry.get(self)
                    newText = oldText + charToMove
                    if DirectEntry.set(self, newText):
                        self.__rightText = self.__rightText[1:]
                        self.__oldText = newText
                    else:
                        DirectEntry.set(self, oldText)
                        self.__oldText = oldText
                elif len(self.__leftText) > 0:
                    charToMove = self.__leftText[-1]
                    oldText = DirectEntry.get(self)
                    newText = charToMove + oldText
                    if DirectEntry.set(self, newText):
                        self.__leftText = self.__leftText[:-1]
                        self.__oldText = newText
                        if oldCursorPos != self.__oldCursorPos:
                            self.setCursorPosition(oldCursorPos)
                            self.__oldCursorPos = oldCursorPos
                    else:
                        DirectEntry.set(self, oldText)
                        self.__oldText = oldText
            if self.typeHandler:
                self.typeHandler(self.get())
        return

    def __arrowKeyLeft(self):
        if len(self.__leftText) > 0:
            newCursorPos = self.guiItem.getCursorPosition()
            charToMove = self.__leftText[-1]
            self.__leftText = self.__leftText[0:-1]
            newText = charToMove + DirectEntry.get(self)
            while not DirectEntry.set(self, newText) and len(newText) > 0:
                overFlowChar = newText[-1]
                newText = newText[:-1]
                self.__rightText = overFlowChar + self.__rightText

            self.__oldText = newText
            self.__oldCursorPos = newCursorPos
        return

    def __arrowKeyRight(self):
        if len(self.__rightText) > 0:
            newCursorPos = self.guiItem.getCursorPosition()
            charToMove = self.__rightText[0]
            self.__rightText = self.__rightText[1:]
            newText = DirectEntry.get(self) + charToMove
            while not DirectEntry.set(self, newText) and len(newText) > 0:
                overFlowChar = newText[0]
                newText = newText[1:]
                self.__leftText = self.__leftText + overFlowChar

            self.__oldText = newText
            self.__oldCursorPos = newCursorPos
        return

    def __arrowKeyHome(self):
        if len(self.__leftText) > 0:
            newText = self.__leftText + DirectEntry.get(self)
            self.__leftText = ''
            while not DirectEntry.set(self, newText) and len(newText) > 0:
                overFlowChar = newText[-1]
                newText = newText[:-1]
                self.__rightText = overFlowChar + self.__rightText

            self.__oldText = newText
            self.setCursorPosition(0)
            self.__oldCursorPos = 0
        return

    def __arrowKeyEnd(self):
        if len(self.__rightText) > 0:
            newText = DirectEntry.get(self) + self.__rightText
            self.__rightText = ''
            while not DirectEntry.set(self, newText) and len(newText) > 0:
                overFlowChar = newText[0]
                newText = newText[1:]
                self.__leftText = self.__leftText + overFlowChar

            self.__oldText = newText
            self.setCursorPosition(len(newText))
            self.__oldCursorPos = len(newText)
        return

    def __keyTab(self):
        if self.tabHandler is not None:
            self.tabHandler(self.getElementName())
        return

    def __focusIn(self):
        self.__hasFocus = True
        messenger.send('InputFieldFocusIn')
        if self.focusInHandler:
            self.focusInHandler()
        return

    def __focusOut(self):
        self.__hasFocus = False
        messenger.send('InputFieldFocusOut')
        if self.enableScrolling:
            self.__arrowKeyHome()
        if self.focusOutHandler:
            self.focusOutHandler()
        return

    def __textEntered(self, args):
        if self.enableScrolling:
            self.__arrowKeyHome()
        if self.enableLineBreak:
            insertPos = self.getCursorPosition()
            newText = args[:insertPos] + '\n' + args[insertPos:]
            self.set(newText)
            self.setCursorPosition(insertPos + 1)
            self['focus'] = True
        if self.textEnteredHandler:
            self.textEnteredHandler(args)
        return

    def getCursorPosition(self):
        if self.enableScrolling:
            return len(self.__leftText) + self.guiItem.getCursorPosition()
        else:
            return self.guiItem.getCursorPosition()
        return

    def hasFocus(self):
        return self.__hasFocus


# return  # was bare module-level return

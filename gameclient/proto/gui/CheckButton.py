# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\CheckButton.pyo
# Compiled at: 2009-12-01 03:22:47
from panda3d.core import Vec3, NodePath
import direct.gui.DirectGuiGlobals as DGG
from proto.gui.Button import Button
from proto.gui.GuiElement import GuiElement
from proto.gui.utilities import extractParams

def replaceParams(kwds, paramsToReplace):
    for (name, value) in paramsToReplace.items():
        if name in kwds:
            logging.warning("Found unexpected keyword: '%s' it's overriden with a default value of %r", paramname, value)
        kwds[name] = value

    return


def addParams(kwds, paramsToAdd):
    for (name, value) in paramsToAdd.items():
        if name not in kwds:
            kwds[name] = value

    return


class CheckButton(NodePath, GuiElement):

    def __init__(self, name=None, parent=None, holder=None, pos=Vec3(0, 0, 0), **kwds):
        self.__currentButton = kwds.pop('default', 0)
        if type(self.__currentButton) == str:
            self.__currentButton = 0
        buttonUnchecked_kwds = extractParams(kwds, 'buttonUnchecked_')
        paramsToReplace = {'name': None, 'parent': parent, 'holder': None, 'pos': pos, 'command': (self.__internalClickHandler)}
        replaceParams(buttonUnchecked_kwds, paramsToReplace)
        buttonChecked_kwds = extractParams(kwds, 'buttonChecked_')
        replaceParams(buttonChecked_kwds, paramsToReplace)
        addParams(buttonUnchecked_kwds, kwds)
        addParams(buttonChecked_kwds, buttonUnchecked_kwds)
        self.__changedHandler = None
        NodePath.__init__(self, 'CheckButton')
        GuiElement.__init__(self, name, kwds)
        self.__buttons = [
         Button(**buttonUnchecked_kwds), Button(**buttonChecked_kwds)]
        self.__showCurrentButton()
        if name and holder:
            self.__changedHandler = getattr(holder, name + 'ChangedHandler', None)
        self.__dimensions = self.__calcDimensions()
        frameSize = (0, self.__dimensions[0], self.__dimensions[2], 0)
        for button in self.__buttons:
            button['frameSize'] = frameSize
            button.reparentTo(self)

        if parent:
            self.reparentTo(parent)
        else:
            self.reparentTo(aspect2d)
        return

    def destroy(self):
        self.changedHandler = None
        for button in self.__buttons:
            if button:
                button.destroy()
            self.__buttons = []
            self.__currentButton = 0

        return

    def getDimensions(self):
        return self.__dimensions

    def enable(self):
        self.__buttons[self.__currentButton]['state'] = DGG.NORMAL
        return

    def disable(self):
        self.__buttons[self.__currentButton]['state'] = DGG.DISABLED
        return

    def isEnabled(self):
        return self.__buttons[self.__currentButton]['state'] == DGG.NORMAL

    def __calcDimensions(self):
        dimensions = Vec3(0, 0, 0)
        for button in self.__buttons:
            if button.hascomponent('text0'):
                text = button.component('text0')
                bounds = text.getTightBounds()
                textDims = Vec3(bounds[1] - bounds[0])
                textDims = Vec3(textDims[0], 0, -textDims[2])
                pos = text.getPos()
                pos = Vec3(pos[0], 0, pos[1])
                textDims += pos
                dimensions = dimensions.fmax(button.getDimensions()).fmax(textDims)
            else:
                dimensions = dimensions.fmax(button.getDimensions())

        return dimensions

    def __showCurrentButton(self):
        for i in range(0, self.__currentButton):
            self.__buttons[i].hide()

        self.__buttons[self.__currentButton].show()
        for i in range(self.__currentButton + 1, len(self.__buttons)):
            self.__buttons[i].hide()

        return

    def __internalClickHandler(self):
        self.__currentButton = int(not self.__currentButton)
        self.__showCurrentButton()
        if self.__changedHandler:
            self.__changedHandler(self.__currentButton)
        return

    def isChecked(self):
        return self.__currentButton


# return  # was bare module-level return

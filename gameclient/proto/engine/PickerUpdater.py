# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\PickerUpdater.pyo
# Compiled at: 2009-12-01 03:22:48
from proto.framework.Runnable import Runnable
from proto.framework.Service import Service, Command
from proto.engine.Picker import Picker
from proto.gui.utilities import isCursorOverGui

class PickerUpdater(Service, Runnable):

    def __init__(self):
        self.__reset()
        Service.__init__(self, 'PickerUpdater')
        self.addCommand(Command('select object', self.selectObjectKeyPressed))
        self.addCommand(Command('object action', self.objectActionKeyPressed))
        Runnable.__init__(self)
        self.picker = Picker('PickerUpdaterPicker')
        return

    def __reset(self):
        self.objectUnderMouse = None
        self.objectSelected = None
        self.selectObjectRequested = False
        self.objectActionRequested = False
        return

    def destroy(self):
        self.deactivate()
        self.__reset()
        self.picker.destroy()
        self.picker = None
        Service.destroy(self)
        return

    def getSelectedObject(self):
        return self.objectSelected

    def getObjectUnderMouse(self):
        return self.objectUnderMouse

    def unselect(self):
        self.__update(None)
        return

    def selectObject(self, object):
        self.__requestSelection()
        self.__select(object)
        return

    def getPicker(self):
        return self.picker

    def activate(self):
        Service.activate(self)
        Runnable.activate(self)
        return

    def deactivate(self):
        Service.deactivate(self)
        Runnable.deactivate(self)
        return

    def isActivated(self):
        return Service.isActivated(self) and Runnable.isActivated(self)

    def __sendEvent(self, object, event):
        if object is not None:
            messenger.send(event, [object, self.picker.getHitPosition()])
        return

    def __requestSelection(self):
        self.selectObjectRequested = True
        return

    def selectObjectKeyPressed(self):
        if not isCursorOverGui() and self.picker.isMouseCursorActive():
            self.__requestSelection()
        return

    def objectActionKeyPressed(self):
        if self.picker.isMouseCursorActive():
            self.objectActionRequested = True
        return

    def tick(self, dt):
        if not isCursorOverGui():
            target = self.picker.update()
        else:
            target = None
        self.__update(target)
        return

    def __update(self, target):
        if self.picker.isMouseCursorActive():
            if target != self.objectUnderMouse:
                self.__sendEvent(self.objectUnderMouse, 'pickerMouseLeave')
                self.__sendEvent(target, 'pickerMouseEnter')
            self.objectUnderMouse = target
            self.__sendEvent(target, 'pickerMouseOver')
        self.__select(target)
        if self.objectActionRequested:
            self.objectActionRequested = False
            self.__sendEvent(target, 'pickerObjectAction')
        return

    def __select(self, target):
        if self.selectObjectRequested:
            self.selectObjectRequested = False
            if self.objectSelected != target:
                self.__sendEvent(self.objectSelected, 'pickerObjectUnselect')
                self.objectSelected = target
                self.__sendEvent(self.objectSelected, 'pickerObjectSelect')
            else:
                self.__sendEvent(self.objectSelected, 'pickerObjectClick')
        return


# return  # was bare module-level return

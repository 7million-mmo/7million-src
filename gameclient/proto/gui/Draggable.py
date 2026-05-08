# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\Draggable.pyo
# Compiled at: 2009-12-01 03:22:47
from panda3d.core import NodePath
from proto.gui.Graphics2D import textureFrame

class Draggable:

    def __init__(self, draggableType, allowedDropTypes, iconPath=None):
        self.icon = None
        self.setDraggableTypes(draggableType)
        self.setAllowedDropTypes(allowedDropTypes)
        self.setDelayedDrag(False)
        self.__emptyIconInstances()
        if iconPath is not None:
            self.setIconPath(iconPath)
        return

    def destroy(self):
        self.__destroyIcon()
        self.__setIconInstances()
        self.draggableTypes = None
        self.allowedDropTypes = None
        return

    def setIconPath(self, iconPath):
        self.__destroyIcon()
        self.icon = textureFrame(iconPath)
        self.icon.detachNode()
        self.__setIconInstances()
        return

    def __destroyIcon(self):
        if self.icon is not None:
            if hasattr(self.icon, 'destroy'):
                self.icon.destroy()
            self.icon = None
        return

    def setIcon(self, icon):
        if self.icon != icon:
            self.__destroyIcon()
            self.icon = icon
            self.__setIconInstances()
        return

    def __setIconInstances(self):
        if self.iconDisplayInstance is not None:
            self.iconDisplayInstance.removeNode()
        if self.iconDraggingInstance is not None:
            self.iconDraggingInstance.removeNode()
        self.__emptyIconInstances()
        if self.icon:
            self.icon.instanceTo(self.iconDisplayInstance)
            self.icon.instanceTo(self.iconDraggingInstance)
        return

    def __emptyIconInstances(self):
        self.iconDisplayInstance = NodePath('icon')
        self.iconDraggingInstance = NodePath('dragging icon')
        return

    def getIcon(self):
        return self.icon

    def getDraggingIcon(self):
        return self.iconDraggingInstance

    def setDraggableTypes(self, draggableTypes):
        self.draggableTypes = draggableTypes
        return

    def getDraggableTypes(self):
        return self.draggableTypes

    def setAllowedDropTypes(self, allowedDropTypes):
        self.allowedDropTypes = allowedDropTypes
        return

    def getAllowedDropTypes(self):
        return self.allowedDropTypes

    def setDelayedDrag(self, delayedDrag):
        self.delayedDrag = delayedDrag
        return

    def getDelayedDrag(self):
        return self.delayedDrag

    def dragButtonPressed(self):
        return

    def dragButtonReleased(self):
        return

    def dragStart(self):
        return

    def droppingInto(self, dragable, target):
        return

    def dragEnter(self, dragSource):
        return

    def dragExit(self, dragSource):
        return


# return  # was bare module-level return

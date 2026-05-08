# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\DragNDropManager.pyo
# Compiled at: 2009-12-01 03:22:47
from panda3d.core import Vec2, Vec3
from proto.framework.Service import Service, Command, handle
from proto.framework.Runnable import Runnable

class DragNDropManager(Runnable, Service):

    def __init__(self, displayParent=None):
        self.dragStartPos = None
        self.dragging = False
        self.dragTarget = None
        self.dragSource = None
        self.draggingIcon = None
        if displayParent is None:
            self.displayParent = aspect2d
        else:
            self.displayParent = displayParent
        self.delayedDrag = False
        Runnable.__init__(self)
        Service.__init__(self, 'DragNDropManager')
        self.addCommand(Command('drag start', self.startDrag))
        self.addCommand(Command('drag stop', self.stopDrag))
        return

    def activate(self):
        Runnable.activate(self)
        Service.activate(self)
        return

    def deactivate(self):
        Runnable.deactivate(self)
        Service.deactivate(self)
        return

    def destroy(self):
        self.__stopDragVisually()
        self.dragTarget = None
        self.displayParent = None
        Service.destroy(self)
        return

    def isActivated(self):
        return Service.isActivated(self) and Runnable.isActivated(self)

    def __startDragging(self):
        self.dragging = True
        self.draggingIcon = self.dragSource.getDraggingIcon()
        self.draggingIcon.setBin('gui-mouse', 0)
        messenger.send('drag-MouseMoved')
        self.dragSource.dragStart()
        return

    def __getMousePos(self):
        mw = base.mouseWatcherNode
        if mw.hasMouse():
            return Vec2(mw.getMouse())
        return

    def tick(self, dt):
        currentPos = self.__getMousePos()
        if currentPos and self.dragStartPos is not None:
            if currentPos != self.dragStartPos:
                if not self.dragging:
                    if self.delayedDrag:
                        if self.dragSource is not None:
                            if self.dragTarget != self.dragSource:
                                self.__startDragging()
                        else:
                            self.dragSource = self.dragTarget
                    elif self.dragSource is not None or self.dragTarget is not None:
                        if self.dragSource is None:
                            self.dragSource = self.dragTarget
                        self.__startDragging()
            if self.dragging == True and self.dragSource is not None and self.draggingIcon:
                self.draggingIcon.reparentTo(self.displayParent)
                pos = self.displayParent.getRelativePoint(render2d, Vec3(currentPos[0], 0, currentPos[1]))
                self.draggingIcon.setPos(pos)
        return

    def __compatible(self, source, target):
        if source is not None and target is not None:
            return len(set(source.getDraggableTypes()).intersection(set(target.getAllowedDropTypes()))) > 0
        elif source is not None and target is None:
            return True
        else:
            return False
        return

    def startDrag(self):
        self.dragStartPos = self.__getMousePos()
        self.dragging = False
        self.dragSource = self.dragTarget
        if self.dragSource is not None:
            self.dragSource.dragButtonPressed()
        return

    def stopDrag(self):
        if self.dragging:
            if self.dragTarget is not None and self.__compatible(self.dragSource, self.dragTarget):
                self.dragTarget.droppingInto(self.dragSource, self.dragTarget)
            if self.dragSource is not None and self.dragSource != self.dragTarget:
                if self.__compatible(self.dragSource, self.dragTarget):
                    self.dragSource.droppingInto(self.dragSource, self.dragTarget)
                else:
                    self.dragSource.droppingInto(self.dragSource, None)
        elif self.dragSource is not None:
            self.dragSource.dragButtonReleased()
        self.__stopDragVisually()
        return

    def __stopDragVisually(self):
        if self.draggingIcon is not None:
            self.draggingIcon.detachNode()
            self.draggingIcon = None
        self.dragSource = None
        self.dragStartPos = None
        self.dragging = False
        return

    @handle('draggable-enter')
    def enterDragTarget(self, target):
        self.dragTarget = target
        self.delayedDrag = target.getDelayedDrag()
        self.tick(0)
        if self.dragTarget is not None and self.dragSource is not None and self.__compatible(self.dragSource, self.dragTarget):
            self.dragTarget.dragEnter(self.dragSource)
        return

    @handle('draggable-exit')
    def exitDragTarget(self, target):
        if self.dragTarget is not None and self.dragging and self.__compatible(self.dragSource, self.dragTarget):
            self.dragTarget.dragExit(self.dragSource)
        self.dragTarget = None
        return

    @handle('draggable-abort')
    def abortDragging(self, draggable):
        if self.dragSource == draggable:
            if self.dragTarget is not None:
                messenger.send('draggable-exit', [self.dragTarget])
            self.__stopDragVisually()
            messenger.send('drag stop')
        elif self.dragTarget == draggable:
            self.__stopDragVisually()
        self.dragTarget = None
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\securityhacker\SecurityHackerCell.pyo
# Compiled at: 2009-12-01 03:22:37
from panda3d.core import NodePath
from direct.interval.IntervalGlobal import LerpScaleInterval
from proto.gui.Draggable import Draggable
from client.libs.minigames.core.MiniGameCell import MiniGameCell

class DraggableCell(Draggable):
    iconScale = 1.5
    iconAlpha = 0.8
    droppingIntoCallback = None
    startDraggingCallback = None
    draggableType = ['SecurityHacker']

    @staticmethod
    def setIconScale(scale):
        DraggableCell.iconScale = scale
        return

    @staticmethod
    def setIconAlpha(alpha):
        DraggableCell.iconAlpha = alpha
        return

    @staticmethod
    def setDroppingIntoCallback(callback):
        DraggableCell.droppingIntoCallback = callback
        return

    @staticmethod
    def setStartDraggingCallback(callback):
        DraggableCell.startDraggingCallback = callback
        return

    def __init__(self, withinCallback, withoutCallback, geom, positiveHighlight):
        Draggable.__init__(self, DraggableCell.draggableType, DraggableCell.draggableType)
        self.__withinCallback = withinCallback
        self.__withoutCallback = withoutCallback
        self.__positiveHighlight = self.__getGeom(positiveHighlight)
        if self.__positiveHighlight:
            self.__positiveHighlight.setBin('gui-mouse', 1)
        self.__dragable = True
        self.dragging = False
        if geom:
            self.setIcon(geom[0])
            self.iconDraggingInstance.setScale(SecurityHackerCell.iconScale)
            self.iconDraggingInstance.setAlphaScale(SecurityHackerCell.iconAlpha)
        return

    def destroy(self):
        self.enableDragging(False)
        messenger.send('draggable-abort', [self])
        messenger.send('draggable-exit', [self])
        return

    def __getGeom(self, geom):
        if geom and type(geom) == tuple:
            return geom[0]
        else:
            return
        return

    def enableDragging(self, dragable):
        if (dragable and not self.__dragable or not dragable and self.__dragable) and self.dragging:
            messenger.send('draggable-abort', [self])
            messenger.send('draggable-exit', [self])
            self.dragging = False
        self.__dragable = dragable
        return

    def isDraggable(self):
        return self.__dragable

    def within(self, cell, mouseWatcher):
        if self.__withinCallback:
            self.__withinCallback(cell, mouseWatcher)
        if self.isDraggable():
            if self.stoneType != 0 and not self.dragging:
                self.highlight(True)
            messenger.send('draggable-enter', [self])
        return

    def without(self, cell, mouseWatcher):
        if self.__withoutCallback:
            self.__withoutCallback(cell, mouseWatcher)
        if self.isDraggable():
            if self.stoneType != 0 and not self.dragging:
                self.highlight(False)
            messenger.send('draggable-exit', [self])
        return

    def dragStart(self):
        if self.__dragable:
            self.dragging = True
            if callable(SecurityHackerCell.startDraggingCallback):
                SecurityHackerCell.startDraggingCallback(self)
        else:
            messenger.send('draggable-abort', [self])
            messenger.send('draggable-exit', [self])
        return

    def dragEnter(self, dragSource):
        if self.__positiveHighlight:
            self.select(self.__positiveHighlight)
        return

    def dragExit(self, dragSource):
        self.unselect()
        return

    def droppingInto(self, draggable, target):
        self.dragging = False
        if draggable == self:
            if callable(SecurityHackerCell.droppingIntoCallback):
                SecurityHackerCell.droppingIntoCallback(draggable, target)
        return


class SecurityHackerCell(MiniGameCell, DraggableCell):

    def __init__(self, geom, stoneType, index, position, movable, parentNode, clickCallback, rightClickCallback, withinCallback, withoutCallback, **kwds):
        DraggableCell.__init__(self, withinCallback, withoutCallback, geom, kwds.pop('positiveHighlight', None))
        MiniGameCell.__init__(self, geom, stoneType, index, position, parentNode, clickCallback=clickCallback, rightClickCallback=rightClickCallback, withinCallback=self.within, withoutCallback=self.without, sortOrder=2, **kwds)
        self.movable = movable
        self.initialiseoptions(SecurityHackerCell)
        if self.stoneType == 0:
            self.setDraggableTypes([])
        return

    def destroy(self):
        DraggableCell.destroy(self)
        MiniGameCell.destroy(self)
        return

    def getDeleteInterval(self, removeDuration):
        return LerpScaleInterval(self, removeDuration, 0.0)

    def isDraggable(self):
        return self.movable and DraggableCell.isDraggable(self)

    def dragStart(self):
        DraggableCell.dragStart(self)
        if self.dragging:
            self.setCellState(2)
        return


class SecurityHackerChooserCell(MiniGameCell, DraggableCell):

    def __init__(self, geom, stoneType, index, position, handleMaxCellCount, stoneCount, parentNode, clickCallback, rightClickCallback, withinCallback, withoutCallback, **kwds):
        DraggableCell.__init__(self, withinCallback, withoutCallback, geom, None)
        self.setAllowedDropTypes([])
        MiniGameCell.__init__(self, geom, stoneType, index, position, parentNode, clickCallback=clickCallback, rightClickCallback=rightClickCallback, withinCallback=self.within, withoutCallback=self.without, **kwds)
        self.handleMaxCellCount = handleMaxCellCount
        self.stoneCount = stoneCount
        self.initialCount = stoneCount
        self.initialiseoptions(SecurityHackerChooserCell)
        if self.stoneCount > 0 or not self.handleMaxCellCount:
            self.__enableDragState()
        else:
            self.__disableDragState()
        return

    def destroy(self):
        DraggableCell.destroy(self)
        MiniGameCell.destroy(self)
        return

    def incrementCount(self):
        self.stoneCount = self.stoneCount + 1
        if self.handleMaxCellCount:
            if self.stoneCount > 0:
                self.__enableDragState()
        return

    def decrementCount(self):
        self.stoneCount = self.stoneCount - 1
        if self.handleMaxCellCount:
            self.stoneCount = max(self.stoneCount, 0)
            if self.stoneCount == 0:
                self.__disableDragState()
        return

    def __disableDragState(self):
        self.setCellState(2)
        self.setDraggableTypes([])
        return

    def __enableDragState(self):
        self.setCellState(0)
        self.setDraggableTypes(DraggableCell.draggableType)
        return

    def isDraggable(self):
        ret = DraggableCell.isDraggable(self)
        if ret and self.handleMaxCellCount:
            return self.stoneCount > 0
        return ret

    def getDeleteInterval(self, removeDuration):
        return LerpScaleInterval(self, removeDuration, 0.0)

    def dragStart(self):
        DraggableCell.dragStart(self)
        self.highlight(0)
        return

    def unselect(self, exception=None):
        if exception:
            exception.detachNode()
        MiniGameCell.unselect(self)
        if exception:
            exception.reparentTo(self, 2)
        return


# return  # was bare module-level return

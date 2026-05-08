# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\ToolBar.pyo
# Compiled at: 2009-12-01 03:22:30
from panda3d.core import Vec3, Vec4, NodePath
from direct.interval.IntervalGlobal import Sequence, Func, Parallel, LerpPosInterval, LerpScaleInterval, LerpColorInterval
from proto.gui.Window import Window

class ToolBar:

    def __init__(self, horizontalGroup, scaleInitial=0.8, scaleSmall=0.4, scaleBig=1.0, duration=1.0):
        self.scaleInitial = scaleInitial
        self.scaleSmall = scaleSmall
        self.scaleBig = scaleBig
        self.duration = duration
        self.startPos = Vec3(0, 0, 0)
        self.startColor = Vec4(1, 1, 1, 1)
        self.interval = None
        self.handle = NodePath('ToolBarHandle')
        self.docked = False
        self.horizontalGroup = horizontalGroup
        self.horizontalGroup.setPos(Vec3(-self.horizontalGroup.getDimensions()[0] / 2.0, 0, 0))
        self.horizontalGroup.reparentTo(self.handle)
        self.handle.setScale(self.scaleInitial)
        return

    def __destroyInterval(self):
        if self.interval:
            self.interval.finish()
            self.interval = None
        return

    def __playInterval(self, interval):
        self.__destroyInterval()
        self.interval = interval
        self.interval.start()
        return

    def destroy(self):
        self.horizontalGroup.destroy()
        self.handle.removeNode()
        self.__destroyInterval
        return

    def hide(self):
        self.horizontalGroup.hide()
        return

    def show(self):
        self.horizontalGroup.show()
        return

    def dock(self, targetPos, targetParent):
        if not self.docked:
            targetPos = self.handle.getParent().getRelativePoint(targetParent, targetPos)
            self.startPos = self.handle.getPos()
            self.__playInterval(Parallel(LerpPosInterval(self.handle, self.duration, targetPos), Sequence(LerpScaleInterval(self.handle, self.duration / 2.0, self.scaleSmall, blendType='easeOut'), LerpScaleInterval(self.handle, self.duration / 2.0, self.scaleBig, blendType='easeIn'))))
        self.docked = True
        return

    def undock(self):
        if self.docked:
            self.__playInterval(Parallel(LerpPosInterval(self.handle, self.duration, self.startPos), Sequence(LerpScaleInterval(self.handle, self.duration / 2.0, self.scaleSmall, blendType='easeOut'), LerpScaleInterval(self.handle, self.duration / 2.0, self.scaleInitial, blendType='easeIn'))))
            if hasattr(self, 'itemSlots'):
                for slot in self.itemSlots:
                    slot.highlight(False)

        self.docked = False
        return

    def enableDragNDrop(self, enable):
        if hasattr(self, 'itemSlots'):
            for slot in self.itemSlots:
                slot.enableDragNDrop(enable)

        return


# return  # was bare module-level return

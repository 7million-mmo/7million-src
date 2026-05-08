# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\DressingRoomDialog.pyo
# Compiled at: 2009-12-01 03:22:27
import direct.gui.DirectGuiGlobals as DGG
from proto.framework.Service import Service, handle, Command
from proto.framework.Runnable import Runnable
from proto.gui.Draggable import Draggable
from proto.gui.utilities import isCursorHidden
from proto.gui.Window import Window
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.Item import ClothItem
from client.libs.PlayerCharacterRegistry import getOwnPlayer, getOwnPlayerID
import client.libs.globalObjects as globalObjects

class DressingRoomDialog(GuiBuilder, Service, Runnable, Draggable):

    def __init__(self):
        GuiBuilder.__init__(self)
        self.buildGuiElements('data/config/dialogs/dressingRoomDialog_Layout.ini')
        self.portraitWidget = self.getElementByName('characterPortraitWidget')
        self.stash()
        Service.__init__(self, 'DressingRoom')
        Service.activate(self)
        self.rotateSpeed = 0.0
        Runnable.__init__(self)
        Runnable.deactivate(self)
        Draggable.__init__(self, ['ItemSlot'], ['ItemSlot'], None)
        self.setDelayedDrag(True)
        self.__hosts = []
        if self.portraitWidget:
            self.portraitWidget.bind(DGG.WITHIN, self.within)
            self.portraitWidget.bind(DGG.WITHOUT, self.without)
        self.addCommand(Command('toggleDressingRoom', self.toggle))
        return

    def destroy(self):
        Runnable.deactivate(self)
        Service.destroy(self)
        GuiBuilder.destroy(self)
        self.__hosts = []
        return

    def tick(self, dt):
        if self.portraitWidget is not None:
            self.portraitWidget.rotateActor(dt * self.rotateSpeed)
        return

    def __openDressingRoom(self):
        if self.isStashed():
            self.resetClickHandler()
            self.portraitWidget.rotateActor(0, relative=False)
            self.portraitWidget.setActive(True)
            self.unstash()
        return

    def droppingInto(self, dragable, target):
        originalTarget = target
        if dragable is not None and dragable != self and dragable._getItem():
            self.__attemptDressItem(dragable._getItem())
        if originalTarget and hasattr(originalTarget, 'setIconState'):
            originalTarget.setIconState(ItemSlot.Normal)
        return

    def within(self, mouseWatcher):
        if not isCursorHidden():
            messenger.send('draggable-enter', [self])
        return

    def without(self, mouseWatcher):
        if not isCursorHidden():
            messenger.send('draggable-exit', [self])
        return

    def __attemptDressItem(self, item):
        if isinstance(item, ClothItem):
            self.__openDressingRoom()
            if self.portraitWidget is not None:
                self.portraitWidget.dressSet([item.resourceID])
        return

    @handle('closedDressingRoomHost')
    def closedHost(self, host):
        if host in self.__hosts:
            self.__hosts.remove(host)
        self.__dockToHost()
        return

    @handle('openedDressingRoomHost')
    def openedHost(self, host):
        if host not in self.__hosts:
            self.__hosts.append(host)
        self.__dockToHost()
        return

    def __dockToHost(self):
        if self.__hosts:
            host = self.__hosts[-1]
            dressingRoomParent = globalObjects.getDressingRoomParent()
            root = None
            area = 0
            for relem in host.getRootElements():
                dimensions = relem.getDimensions()
                currentArea = dimensions[0] * dimensions[2]
                if currentArea > area:
                    if isinstance(relem, Window):
                        dressingRoomParent.reparentTo(relem.frame)
                    else:
                        dressingRoomParent.reparentTo(relem.frame)
                    dressingRoomParent.setPos(dimensions[0] + 2, 0, 0)

        else:
            globalObjects.resetDressingRoomParent()
        return

    @handle('toggleDressingRoom')
    def toggle(self):
        if self.isStashed():
            self.__openDressingRoom()
        else:
            self.closeButtonClickHandler()
        return

    @handle('item-shift-released')
    def shiftClickHandler(self, itemslot):
        if itemslot is not None:
            self.__attemptDressItem(itemslot._getItemSilent())
        return

    @handle('avatarCreated')
    def cloneAvatar(self, objectID):
        if objectID == getOwnPlayerID():
            player = getOwnPlayer()
            if self.portraitWidget is not None:
                self.portraitWidget.update(player)
                if self.isStashed():
                    self.portraitWidget.setActive(False)
        return

    def resetClickHandler(self):
        player = getOwnPlayer()
        if player is not None:
            if self.portraitWidget is not None:
                self.portraitWidget.setClothingSet(player.getAvatar().getClothingSet())
        return

    def turnLeftPressHandler(self, *args):
        self.rotateSpeed = 140.0
        Runnable.activate(self)
        return

    def turnLeftReleaseHandler(self, *args):
        Runnable.deactivate(self)
        return

    def turnRightPressHandler(self, *args):
        self.rotateSpeed = -140.0
        Runnable.activate(self)
        return

    def turnRightReleaseHandler(self, *args):
        Runnable.deactivate(self)
        return

    def closeButtonClickHandler(self):
        if self.portraitWidget is not None:
            self.portraitWidget.setActive(False)
        self.stash()
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\ItemSlot.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from panda3d.core import Vec4, NodePath, KeyboardButton
from direct.gui.DirectGui import DirectFrame, DirectLabel
import direct.gui.DirectGuiGlobals as DGG
from proto.gui.GuiElement import GuiElement
from proto.gui.Draggable import Draggable
from proto.gui.OrderedGeom import OrderedGeom
from proto.gui.Graphics2D import getGeomFromFile
from proto.gui.utilities import isCursorHidden, isCursorOverGui, extractParams
from client.libs.network.Message import MessageOut
from client.libs.OwnPlayerCharacter import OwnPlayerCharacter
from client.libs.PlayerCharacter import PlayerCharacter
from client.libs.NonPlayerCharacter import NonPlayerCharacter
from client.libs.network.Protocol import moveItemMsg, sellItemMsg, initiateTradeMsg, BI_OwnTradeBag, NC_VendorValue, BI_VendorBag
from client.libs.network.ProtocolDatatypes import BagID, SlotID, Byte, ObjectID
from client.libs.network.ProtocolDatatypes import *
from client.libs.network.Protocol import BISpecial_Delete
from client.libs.Item import *
from client.libs.gui.gamegui.TooltipFactory import TooltipFactory
from client.libs.gui.RegisterFeedbackElementMixin import RegisterFeedbackElementMixin
from client.libs.gui.gamegui.ItemSlotSelectionStates import MOUSE_OVER, SELECT, SELECT_MO, CLICK
from client.libs.gui.gamegui.ScaleDown import ScaleDown
import client.libs.globalObjects as globalObjects

class ItemSlotBase(DirectFrame, GuiElement, RegisterFeedbackElementMixin):
    Normal = 0
    Placeholder = 1
    Locked = 2
    Broken = 3
    Drag = 4
    State2Color = {Normal: (Vec4(1, 1, 1, 1)), Placeholder: (Vec4(0.3, 0.3, 0.3, 1)), 
       Locked: (Vec4(1, 0.3, 0.3, 1)), 
       Broken: (Vec4(0.5, 0.5, 0.5, 1)), 
       Drag: (Vec4(0.4, 0.4, 0.5, 0.9))}

    def __init__(self, selectionManager, name=None, **kwds):
        kwds['relief'] = None
        kwds['state'] = DGG.NORMAL
        kwds['suppressMouse'] = 0
        time_kwds = extractParams(kwds, 'time_')
        stacking_kwds = extractParams(kwds, 'stacking_')
        tooltip_kwds = extractParams(kwds, 'tooltip', cutPrefix=False)
        self.selectionManager = selectionManager
        self.setClickHandler(None)
        self.defaultGeom = kwds.get('geom', None)
        DirectFrame.__init__(self, **kwds)
        self.initialiseoptions(ItemSlotBase)
        kwds.update(tooltip_kwds)
        GuiElement.__init__(self, name, kwds)
        self.selectionState = 0
        self.aboutToClick = False
        self.__iconState = None
        self.timeLabel = DirectLabel(parent=self, **time_kwds)
        self.stackingLabel = DirectLabel(parent=self, **stacking_kwds)
        self.tooltipNeedsUpdate = True
        self.bind(DGG.B1PRESS, self.__pressHandler)
        self.bind(DGG.B1RELEASE, self.__releaseHandler)
        RegisterFeedbackElementMixin.__init__(self, self.within, self.without)
        self.selector = NodePath('Selector')
        self.selector.reparentTo(self, 2)
        self.selector.stash()
        self.selector.setColorOff()
        self.iconDisplayInstance = NodePath('icon')
        if self.wantsTooltip():
            self.prepareTooltip()
        return

    def destroy(self):
        self.defaultGeom = None
        if self.selector is not None:
            self.selector.removeNode()
            self.selector = None
        if self.iconDisplayInstance is not None:
            self.iconDisplayInstance.removeNode()
            self.iconDisplayInstance = None
        if self.timeLabel is not None:
            self.timeLabel.destroy()
            self.timeLabel = None
        if self.stackingLabel is not None:
            self.stackingLabel.destroy()
            self.stackingLabel = None
        self.selectionManager = None
        self.clickHandler = None
        self.clickHandlerArgs = None
        RegisterFeedbackElementMixin.destroy(self)
        self._destroy(DirectFrame)
        return

    def setClickHandler(self, handler, *args):
        self.clickHandler = handler
        self.clickHandlerArgs = args
        return

    def __pressHandler(self, mouseWatcher):
        item = self._getItem()
        self.aboutToClick = True
        self['state'] = DGG.NORMAL
        return

    def __releaseHandler(self, mouseWatcher):
        item = self._getItem()
        self.aboutToClick = False
        if mouseWatcher.getModifierButtons().isDown(KeyboardButton.shift()):
            messenger.send('item-shift-released', [self])
        else:
            messenger.send('item-released', [self])
            if self.clickHandler:
                self.clickHandler(self, *self.clickHandlerArgs)
        return

    def __setNodePathState(self, state, nodePath):
        color = ItemSlot.State2Color.get(state, None)
        if color:
            nodePath.setColor(color)
        else:
            logging.warning('Got an unknown state: %s', state)
        return

    def setItemState(self, state):
        self.__setNodePathState(state, self)
        return

    def setIconState(self, state):
        self.__setNodePathState(state, self.iconDisplayInstance)
        self.__iconState = state
        return

    def getIconState(self):
        return self.__iconState

    def setIcon(self, icon):
        self.icon = icon
        if self.icon is not None and not self.icon.isEmpty():
            self['geom'] = self.icon
        else:
            self['geom'] = self.defaultGeom
        return

    def within(self, mouseWatcher):
        if not isCursorHidden():
            GuiElement.within(self, mouseWatcher)
            messenger.send('itemSlot-within', [self])
            self.mouseover(True)
        return

    def without(self, mouseWatcher):
        if not isCursorHidden():
            GuiElement.without(self, mouseWatcher)
            messenger.send('itemSlot-without', [self])
            self.mouseover(False)
            self.clickHighlight(False)
        return

    def _getItem(self):
        raise 'overload this function..'
        return

    def _getItemSilent(self):
        raise 'overload this function..'
        return

    def update(self):
        if self.stackingLabel:
            self.stackingLabel.stash()
        if self.timeLabel:
            self.timeLabel.stash()
        item = self._getItem()
        if item:
            if item.isLocked():
                self.setIconState(ItemSlot.Drag)
            elif item.isUsable():
                self.setIconState(ItemSlot.Normal)
            elif self.getIconState() != ItemSlot.Broken:
                self.setIconState(ItemSlot.Broken)
                messenger.send('item-broken', [self])
            if item.isPlaceHolder():
                self.setItemState(ItemSlot.Placeholder)
            elif not item.areConditionsMet():
                self.setItemState(ItemSlot.Locked)
            else:
                self.setItemState(ItemSlot.Normal)
            if self.stackingLabel:
                stacking = item.getStacking()
                if stacking < 2:
                    stacking = None
                if not stacking:
                    stacking = item.getCharges()
                if stacking is not None:
                    self.stackingLabel.unstash()
                    self.stackingLabel['text'] = '%d' % stacking
            if self.timeLabel:
                if item.showTime():
                    self.timeLabel.unstash()
                    self.timeLabel['text'] = item.getTime()
        else:
            self.setIconState(ItemSlot.Normal)
            self.setItemState(ItemSlot.Normal)
        self.tooltipNeedsUpdate = True
        tt = self.getTooltip()
        if tt and not tt.isStashed():
            self.showTooltip()
        return

    def showTooltip(self):
        tooltipFactory = globalObjects.getTooltipFactory()
        if tooltipFactory is None:
            logging.warning('Cannot update tooltip, because the tooltipFactory has not been istantiated yet')
            return
        if self.tooltipNeedsUpdate == True or self.getTooltip() is None:
            self.destroyTooltip()
            item = self._getItem()
            if item is None:
                self.prepareTooltip()
                GuiElement.showTooltip(self)
                return
            else:
                self.tooltip = tooltipFactory.createTooltip(item)
            self.tooltipNeedsUpdate = False
        tooltip = self.getTooltip()
        if tooltip and self.shouldTooltipBeShown():
            tooltip.reparentTo(globalObjects.getTopLeft4by3())
            finalAnchorPoint = tooltipFactory.calcTooltipPosition(self, self.tooltip)
            tooltip.setPos(finalAnchorPoint)
        return

    def __setSelection(self, enable, bitmask):
        if enable:
            self.selectionState |= bitmask
        else:
            self.selectionState &= ~bitmask
        self.selector.getChildren().detach()
        if self.selectionState and self.selectionManager:
            state = self.selectionState
            if self.selectionState & CLICK:
                state = CLICK
            item = self._getItem()
            itemClass = 'Default'
            if item:
                itemClass = item.getClass()
            geom = self.selectionManager.getSelection(itemClass, state)
            if geom:
                geom.instanceTo(self.selector)
        if self.selectionState:
            self.selector.unstash()
        else:
            self.selector.stash()
        return

    def highlight(self, enable):
        self.__setSelection(enable, SELECT)
        return

    def mouseover(self, enable):
        self.__setSelection(enable, MOUSE_OVER)
        return

    def clickHighlight(self, enable):
        item = self._getItem()
        if enable and item or not enable:
            self.__setSelection(enable, CLICK)
        return

    def getDebugInfo(self):
        item = self._getItem()
        debugInfo = 'Item\n'
        if item:
            debugInfo = debugInfo + 'Name: %s\nStableID: %s' % (item.getName(), item.stableID)
        else:
            debugInfo = debugInfo + 'Item is None'
        return debugInfo


class ItemSlot(ItemSlotBase, Draggable):
    registry = {}

    def __init__(self, bagID=BagID(0), slotID=0, selectionManager=None, cooldownGeom=None, cooldownColor=Vec4(1, 1, 1, 1), cooldownItemUseColor=Vec4(1, 1, 1, 1), **kwds):
        Draggable.__init__(self, ['ItemSlot'], ['ItemSlot'], kwds.pop('iconPath', None))
        enableDragNDrop = kwds.pop('enableDragNDrop', True)
        ItemSlotBase.__init__(self, selectionManager, **kwds)
        self.bagID = BagID(bagID)
        self.slotID = slotID
        self.cooldownColor = cooldownColor
        self.cooldownItemUseColor = cooldownItemUseColor
        self.setDelayedDrag(True)
        self.initialiseoptions(ItemSlot)
        self.acceptedItemTypes = None
        self.allowedSlots = None
        self.DroppingDelegate = None
        self.enableDragNDrop(enableDragNDrop)
        self.bind(DGG.B3PRESS, self.__rightPressHandler)
        self.bind(DGG.B3RELEASE, self.__rightReleaseHandler)
        self.aboutToRightClick = False
        self.setIcon(self.icon)
        self.__register()
        self.__cooldown = None
        if cooldownGeom is not None:
            cooldownGeom = getGeomFromFile(cooldownGeom)
            cooldown = ScaleDown(geom=cooldownGeom, relief=None, parent=None, sortOrder=1)
            cooldown.setColor(1, 1, 1, 1)
            cooldown.detachNode()
            self.setCooldown(cooldown)
        return

    def destroy(self):
        self.unbind(DGG.B3PRESS)
        self.unbind(DGG.B3RELEASE)
        self.__unregister()
        self.__destroyCooldown()
        Draggable.destroy(self)
        ItemSlotBase.destroy(self)
        self.bagID = None
        self.slotID = None
        return

    def __register(self):
        key = (self.bagID, self.slotID)
        if key in ItemSlot.registry:
            logging.error('Duplicate ItemSlot registration detected: %s, %s', key[0], key[1])
        ItemSlot.registry[key] = self
        return

    def __unregister(self):
        key = (self.bagID, self.slotID)
        if key in ItemSlot.registry:
            ItemSlot.registry.pop(key)
        else:
            logging.warning("Tried to unregister an ItemSlot that wasn't registered first: %s, %s", key[0], key[1])
        return

    def __destroyCooldown(self):
        if self.__cooldown:
            self.__cooldown.destroy()
            self.__cooldown = None
        return

    def setCooldown(self, cooldown):
        self.__destroyCooldown()
        self.__cooldown = cooldown
        return

    def __startCooldown(self, currentCooldown, totalCooldown, color):
        if self.__cooldown:
            self.__cooldown.setColorScale(color)
            self.__cooldown.reparentTo(self)
            self.__cooldown.startCooldown(currentCooldown, totalCooldown)
        else:
            logging.warning('Could not start cooldown, because no cooldown object was set')
        return

    def startCooldown(self, currentCooldown, totalCooldown):
        self.__startCooldown(currentCooldown, totalCooldown, self.cooldownColor)
        return

    def stopCooldown(self):
        if self.__cooldown:
            self.__cooldown.stopCooldown()
        return

    def startItemUseCooldown(self, cooldownTime):
        self.__startCooldown(cooldownTime, cooldownTime, self.cooldownItemUseColor)
        return

    def enableDragNDrop(self, enable):
        self.__originalEnableDragNDrop = enable
        self.__enableDragNDrop = enable
        return

    def update(self):
        ItemSlotBase.update(self)
        item = self._getItem()
        if item and self.__originalEnableDragNDrop:
            self.__enableDragNDrop = not item.isLocked() and not item.isPlaceHolder()
        if not item:
            self.stopCooldown()
        return

    def setIcon(self, icon):
        Draggable.setIcon(self, icon)
        ItemSlotBase.setIcon(self, icon)
        return

    def within(self, mouseWatcher):
        if not isCursorHidden():
            ItemSlotBase.within(self, mouseWatcher)
            if self.__enableDragNDrop:
                messenger.send('draggable-enter', [self])
        return

    def without(self, mouseWatcher):
        if self.aboutToClick:
            self.aboutToClick = False
        if self.aboutToRightClick:
            self.aboutToRightClick = False
        if not isCursorHidden():
            ItemSlotBase.without(self, mouseWatcher)
            if self.__enableDragNDrop:
                messenger.send('draggable-exit', [self])
        return

    def dragButtonPressed(self):
        self.clickHighlight(True)
        return

    def dragButtonReleased(self):
        self.clickHighlight(False)
        return

    def targetHighlight(self, enable):
        messenger.send('charWin-highLightItemSlot', [self._getItem(), enable])
        return

    def dragStart(self):
        self.aboutToClick = False
        self.setIconState(ItemSlot.Drag)
        self.targetHighlight(True)
        messenger.send('item-start-drag', [self])
        return

    def dragEnter(self, dragSource):
        if dragSource != self:
            if isinstance(dragSource, ItemSlot) and dragSource.getItem():
                self.setIconState(ItemSlot.Drag)
        return

    def dragExit(self, dragSource):
        if dragSource != self:
            self.setIconState(ItemSlot.Normal)
        return

    def __rightPressHandler(self, mouseWatcher):
        self.aboutToRightClick = True
        return

    def __rightReleaseHandler(self, mouseWatcher):
        if self.aboutToRightClick:
            self.aboutToRightClick = False
            if self.__enableDragNDrop:
                messenger.send('item-action', [self])
        return

    def sellItem(self):
        item = self.getItem()
        if item is not None:
            if item.price and item.coinPrice:
                messenger.send('item-ask-if-sell', [self])
            else:
                self.sendSellItemMsg()
        return

    def sendSellItemMsg(self):
        MessageOut(sellItemMsg, BagID(self.bagID), SlotID(self.slotID))
        return

    def droppingInto(self, dragable, target):
        self.aboutToClick = False
        if dragable == self and self._getItem():
            self.targetHighlight(False)
            if target is None:
                if isCursorOverGui():
                    target = self
                else:
                    pickingTarget = globalObjects.getPicker().getTarget()
                    if type(pickingTarget) == OwnPlayerCharacter:
                        messenger.send('charWin-droppingInto', [dragable, target])
                    elif type(pickingTarget) == NonPlayerCharacter and pickingTarget.getCategoryBits() & NC_VendorValue:
                        pickingTarget.onObjectAction()
                        self.sellItem()
                    elif type(pickingTarget) == PlayerCharacter:
                        MessageOut(initiateTradeMsg, ObjectID(pickingTarget.getObjectID()))
                        MessageOut(moveItemMsg, self.bagID, SlotID(self.slotID), Byte(1), BagID(BI_OwnTradeBag), SlotID(0))
                    else:
                        messenger.send('gamegui-showDestroyDialog', [self, self._getItem()])
                    return
            elif isinstance(target, ItemSlot):
                targetID = target.bagID
                targetSlot = SlotID(target.slotID)
            else:
                return
            if target != self:
                acceptDrop = True
            else:
                acceptDrop = False
            if acceptDrop and target is not None:
                acceptDrop = target.checkIfItemAccepted(self._getItem())
            if acceptDrop:
                messenger.send('item-ongoing-drag', [targetID, targetSlot])
                MessageOut(moveItemMsg, self.bagID, SlotID(self.slotID), Byte(1), targetID, targetSlot)
            elif target is not None and target.DroppingDelegate is not None and target != self:
                target.DroppingDelegate.droppingInto(dragable, target)
            else:
                self.setIconState(ItemSlot.Normal)
        return

    def _getItem(self):
        item = None
        if globalObjects.itemFactory:
            item = globalObjects.itemFactory.getItem(self.bagID, self.slotID)
        else:
            logging.warning("Tried to access the itemFactory, but it's not registred yet as a globalObject")
        return item

    def getItem(self):
        return self._getItem()

    def _getItemSilent(self):
        item = None
        if globalObjects.itemFactory:
            item = globalObjects.itemFactory.getItemSilent(self.bagID, self.slotID)
        return item

    def addAcceptedItemType(self, acceptedItemType):
        if self.acceptedItemTypes is not None:
            self.acceptedItemTypes.append(acceptedItemType)
        else:
            self.acceptedItemTypes = [
             acceptedItemType]
        return

    def acceptAllTypes(self):
        self.acceptedItemTypes = None
        return

    def checkIfItemAccepted(self, item):
        if self.acceptedItemTypes is None:
            returnValue = True
        elif item.__class__ in self.acceptedItemTypes:
            returnValue = True
        else:
            returnValue = False
        if returnValue:
            if item.__class__ == ClothItem and self.allowedSlots is not None:
                if self.allowedSlots.value & item.allowedSlots.value == 0:
                    returnValue = False
        return returnValue

    def setAllowedSlots(self, bitfield):
        self.allowedSlots = bitfield
        return

    def getDebugInfo(self):
        return ItemSlotBase.getDebugInfo(self) + '\nBagID: %s\nSlotID: %s' % (self.bagID, self.slotID)


# return  # was bare module-level return

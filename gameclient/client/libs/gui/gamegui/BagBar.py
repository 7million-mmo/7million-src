# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\BagBar.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from panda3d.core import Vec3
from proto.framework.Configurable import Configurable
from proto.framework.Service import Service, Command, handle
from proto.engine.SoundSource import SoundSource
from proto.gui.HorizontalGroup import HorizontalGroup
from proto.gui.VerticalGroup import VerticalGroup
from client.libs.AccountStateMessageHandler import AccountStateMessageHandler
from client.libs.network.Protocol import BI_Player, SI_MainBag, SI_SecondaryBag, SI_TertiaryBag, BI_MainBag, BI_SecondaryBag, BI_TertiaryBag, BI_LootBag
from client.libs.network.ProtocolDatatypes import BagID
from client.libs.gui.gamegui.ItemSlot import ItemSlot
from client.libs.gui.gamegui.BagGroup import BagGroup
import client.libs.globalObjects as globalObjects

class BagBar(Configurable, HorizontalGroup, Service, SoundSource):

    def __init__(self, configPath, itemSlotFactory, bagFactory):
        self.setMainBagScale(1.0)
        self.setOffset(Vec3(0, 0, 0))
        self.__bagDisplayMaxHeight = 800
        HorizontalGroup.__init__(self, 0, 0)
        Configurable.__init__(self, configPath)
        self.initialize()
        self.itemSlotFactory = itemSlotFactory
        self.bagFactory = bagFactory
        self.setAlign(HorizontalGroup.ABottom)
        self.addElement(self.itemSlotFactory.createItemSlot(BagID(BI_Player), SI_TertiaryBag))
        self.addElement(self.itemSlotFactory.createItemSlot(BagID(BI_Player), SI_SecondaryBag))
        mainBag = self.itemSlotFactory.createItemSlot(BagID(BI_Player), SI_MainBag)
        mainBag.setScale(self.mainBagScale)
        mainBag.enableDragNDrop(False)
        self.addElement(mainBag)
        self.bagWindows = []
        numBags = 3
        for bagIndex in range(numBags):
            self.bagWindows.append(None)
            self.elements[bagIndex].setClickHandler(self.__toggleBag, bagIndex)

        self.bagDisplay = BagGroup(self.__bagDisplayMaxHeight, self.__bagDisplayBorder, self.__bagDisplaySpacing)
        Service.__init__(self, 'BagBar')
        self.activate()
        self.setPos(-self.getDimensions() - self.__offset)
        self.reparentTo(globalObjects.getBottomRight())
        return

    def destroy(self):
        for bw in self.bagWindows:
            if bw is not None:
                bw.destroy()

        self.bagWindows = []
        self.bagDisplay.destroy()
        HorizontalGroup.destroy(self)
        Service.destroy(self)
        self.removeAllSounds()
        return

    def __rearrangeBagWindows(self, bagWindow):
        stashed = []
        for bw in self.bagWindows:
            if bw:
                stashed.append(bw.isStashed())
            else:
                stashed.append(False)

        ownDims = self.getDimensions()
        ownDims = Vec3(0, 0, ownDims[2])
        self.bagDisplay.setPos(-ownDims - Vec3(self.__offset[0], 0, 0))
        self.bagDisplay.reparentTo(globalObjects.getBottomRight())
        for (index, bagWindow) in enumerate(self.bagWindows):
            bagSlot = self.elements[index]
            if not stashed[index] and bagWindow:
                bagSlot.highlight(True)
            elif bagWindow:
                bagWindow.frame.stash()
            bagSlot.highlight(False)

        return

    def __toggleBag(self, bagSlot, elementIndex):
        if elementIndex >= 0 and elementIndex < len(self.bagWindows):
            bagWindow = self.bagWindows[elementIndex]
            if bagWindow:
                if bagWindow.isStashed():
                    bagWindow.unstash()
                    self.playSound('openBag')
                else:
                    bagWindow.stash()
                    self.playSound('closeBag')
        else:
            logging.warning('got an invalid bag index to toggle')
        return

    def __closeBagCallBack(self, window):
        self.playSound('closeBag')
        return

    def __rebuildBagDisplay(self):
        self.bagDisplay.elements = []
        for bag in self.bagWindows:
            if bag:
                self.bagDisplay.addElement(bag)

        self.bagDisplay.elements.reverse()
        self.__rearrangeBagWindows(None)
        return

    def __getStoreIndex(self, bagID, message):
        storeIndex = None
        if bagID in range(BI_MainBag, BI_TertiaryBag + 1):
            storeIndex = abs(bagID - BI_TertiaryBag)
            if storeIndex < 0 or storeIndex >= len(self.bagWindows):
                logging.error('%s: Internal failure: storeIndex(%s) for bag to create (%s) is out of range', message, storeIndex, bagID)
                storeIndex = None
        else:
            logging.warning('%s: bag index unknown: %s', message, bagID)
        return storeIndex

    def __getBag(self, bagID, message, bagMayBeMissing=False):
        bag = None
        storeIndex = None
        if globalObjects.itemFactory:
            if bagID in [BI_MainBag, BI_SecondaryBag, BI_TertiaryBag]:
                bag = globalObjects.itemFactory.getBag(bagID)
                if bag is None and not bagMayBeMissing:
                    logging.warning("%s: can't get bag %s because it doesn't exist yet", message, bagID)
                storeIndex = self.__getStoreIndex(bagID, message)
        else:
            logging.warning("%s: can't get bag %s because the ItemFactory doesn't exist yet", message, bagID)
        return (
         bag, storeIndex)

    @handle('equip-bag')
    def equipBag(self, bagID):
        (bag, storeIndex) = self.__getBag(bagID, "In message-handler for 'equip-bag'")
        if bag is not None:
            if storeIndex is not None and self.bagWindows[storeIndex] == None:
                self.bagWindows[storeIndex] = self.bagFactory.createBag(BagID(bagID), bag.getSlotCount(), parent=globalObjects.getTopLeft4by3(), closeCallBack=self.__closeBagCallBack)
                self.bagWindows[storeIndex].setResizeHandler(self.__rearrangeBagWindows)
                self.bagWindows[storeIndex].stash()
                messenger.send('item-update', [BI_Player, SI_TertiaryBag - storeIndex, None, bag])
                self.__rebuildBagDisplay()
            else:
                logging.error('Tried to equip bag with id %s, but a gui window for this bag already exists', bagID)
        return

    @handle('destroy-bag')
    def unequipBag(self, bagID):
        (bag, storeIndex) = self.__getBag(bagID, "In message-handler for 'unequip-bag'", bagMayBeMissing=True)
        if bag is None and storeIndex is not None:
            if self.bagWindows[storeIndex]:
                self.bagWindows[storeIndex].destroy()
            self.bagWindows[storeIndex] = None
            messenger.send('item-update', [BI_Player, SI_TertiaryBag - storeIndex, None, bag])
            self.__rebuildBagDisplay()
        return

    @handle('money-updateBagBar')
    def moneyUpdateBagBar(self):
        mainBagItemSlot = self.elements[-1]
        if mainBagItemSlot:
            mainBagItemSlot.update()
        storeIndex = self.__getStoreIndex(BI_MainBag, 'moneyUpdateBagBar')
        if storeIndex is not None:
            mainBag = self.bagWindows[storeIndex]
            if mainBag:
                self.playSound('moneyUpdate')
                mainBag.updateMoney()
        return

    @handle('accountStateChanged')
    def updateSubscriptionStatus(self):
        storeIndex = self.__getStoreIndex(BI_MainBag, 'moneyUpdateBagBar')
        mainBag = None
        if storeIndex is not None:
            mainBag = self.bagWindows[storeIndex]
        if mainBag is None:
            return
        asmh = AccountStateMessageHandler.getSingleton()
        if asmh:
            if mainBag and asmh.subscriptionStatus == 1:
                mainBag.enable('', False)
                mainBag.moneyGroup.update()
            else:
                mainBag.disable('', False)
                mainBag.moneyGroup.update()
        return

    def setMainBagScale(self, scale):
        self.mainBagScale = scale
        return

    def setOffset(self, offset):
        self.__offset = offset
        return

    def setBagDisplayMaxHeight(self, bagDisplayMaxHeight):
        self.__bagDisplayMaxHeight = bagDisplayMaxHeight
        return

    def setBagDisplayBorder(self, border):
        self.__bagDisplayBorder = border
        return

    def setBagDisplaySpacing(self, spacing):
        self.__bagDisplaySpacing = spacing
        return


# return  # was bare module-level return

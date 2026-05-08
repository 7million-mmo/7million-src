# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\LootContainerLogic.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from panda3d.core import Vec3, Vec4, TextNode
from direct.interval.IntervalGlobal import Sequence, Func, Wait
from proto.framework.Service import Service, handle
from proto.framework.Configurable import Configurable
from proto.framework.TextCatalog import TextCatalog
from proto.engine.Font import Font
from proto.engine.SoundSource import SoundSource
from proto.gui.Label import Label
from client.libs.ContainerMessageHandler import ContainerMessageHandler
from client.libs.network.Protocol import BI_LootBag, takeLootMsg, MT_Duel, closeLootWindowMsg
from client.libs.network.ProtocolDatatypes import SlotID
from client.libs.network.Message import MessageOut
from client.libs.gui.gamegui.LootContainerFactory import LootContainerFactory
from client.libs.gui.gamegui.utilities import destroyContainer
from client.libs.gui.gamegui.DialogFactory import DialogFactory
from client.libs.gui.DialogOrder import DO_LOOTCONTAINER
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName, finishAllPendingIntervals
import client.libs.globalObjects as globalObjects

class LootContainerLogic(Service, Configurable, SoundSource):

    def __init__(self, configPath):
        Service.__init__(self, 'LootContainerLogic')
        self.lootContainerFactory = LootContainerFactory('data/config/lootContainerFactory.ini', globalObjects.getItemSlotFactory())
        self.lootContainer = None
        self.__lootItemSet = set()
        DialogFactory.instantiateSingleton('data/config/dialogFactory.ini')
        self.msgBoxDialog = None
        self.lootDelayWindow = None
        self.lootDelayFadeOutSeq = None
        self.duelOngoing = False
        self.duelRewardContainer = False
        self.setLootContainerPos(Vec3(20, 0, 100))
        self.setLootDelayOffset(Vec3(0, 0, -60))
        self.lootBarDelayFinishColor = None
        self.lootBarDelayFinishWait = 0.2
        self.lootBarDelayInterruptColor = None
        self.lootBarDelayInterruptWait = 0.2
        self.loadLootDelayFadeOutIntervalData({})
        self.loadLootDelayFinishFadeOutIntervalData({})
        self.setTextColor(Vec4(1, 1, 1, 1))
        self.setTextScale(17)
        self.setTextPos(Vec3(0, 0, 0))
        self.setTextFont(None)
        Configurable.__init__(self, configPath)
        self.initialize()
        self.activate()
        return

    def destroy(self):
        Service.destroy(self)
        finishAllPendingIntervals(self)
        self.__destroyLootDelayWindow()
        self.__destroyLootContainer()
        self.__destroyMessageBox()
        self.removeAllSounds()
        return

    def __createLootContainer(self):
        if self.lootContainer:
            logging.error('Got a create LootContainer request, while there was already a loot container. Overwriting old lootContainer')
            self.lootContainer.destroy()
        bag = None
        self.__lootItemSet = set()
        if globalObjects.itemFactory:
            bag = globalObjects.itemFactory.getBag(BI_LootBag)
        if bag:
            if self.lootContainerFactory:
                self.lootContainer = self.lootContainerFactory.createLootContainer(bag.getSlotCount())
                if self.lootContainer:
                    self.lootContainer.reparentTo(globalObjects.getTopLeft(), DO_LOOTCONTAINER)
                    self.lootContainer.setPos(self.lootContainerPos)
                    if self.lootContainer.closeButton:
                        self.lootContainer.closeButton['command'] = self.lootCloseButtonClickHandler
                    for (index, slot) in enumerate(self.lootContainer.itemSlots):
                        slot.setClickHandler(self.lootSelectedClickHandler, index)

                    if self.duelOngoing or bag.getSlotCount():
                        self.lootContainer.hide()
                    self.duelRewardContainer = self.duelOngoing
            else:
                logging.warning("Couldn't create the lootContainer, because the factory doesn't exist yet")
        else:
            logging.warning("Got a create LootContainer request, but the loot bag wasn't created yet in the ItemFactory")
        self.__fadeOutLootDelayWindow(True)
        return

    def __destroyLootContainer(self):
        if hasattr(self.lootContainer, 'vg'):
            self.lootContainer.vg = None
        destroyContainer(self.lootContainer, BI_LootBag)
        self.lootContainer = None
        return

    def __showLootIfConditionsAreMet(self):
        if self.lootContainer and len(self.__lootItemSet) == len(self.lootContainer.itemSlots) and not self.duelOngoing:
            self.lootContainer.show()
            self.playSound('openLootContainer')
        return

    def __createLootDelayWindow(self):
        self.__destroyLootDelayWindow()
        text = TextCatalog.getClienttext('lootDelayDialog')
        self.lootDelayWindow = DialogFactory.getSingleton().createProgressDialog(text)
        self.lootDelayWindow.reparentTo(globalObjects.getBottomCenter())
        self.lootDelayWindow.setPos(-self.lootDelayWindow.getDimensions() / 2 + self.lootDelayOffset)
        return

    def __destroyLootDelayWindow(self):
        if self.lootDelayFadeOutSeq:
            lootDelayFadeOutSeq = self.lootDelayFadeOutSeq
            self.lootDelayFadeOutSeq = None
            lootDelayFadeOutSeq.finish()
        if self.lootDelayWindow:
            self.lootDelayWindow.destroy()
            self.lootDelayWindow = None
        return

    def __getProgressBarFrame(self):
        if self.lootDelayWindow and hasattr(self.lootDelayWindow, 'progressBar'):
            return self.lootDelayWindow.progressBar.frame
        return

    def __fadeOutLootDelayWindow(self, success=True):
        if self.lootDelayWindow:
            if not self.lootDelayFadeOutSeq:
                if self.lootDelayWindow.intervals and len(self.lootDelayWindow.intervals) > 0:
                    self.lootDelayWindow.intervals[0].finish()
                if success:
                    if self.lootBarDelayFinishColor:
                        self.__getProgressBarFrame().setColor(self.lootBarDelayFinishColor)
                    self.lootDelayFadeOutSeq = Sequence(Wait(self.lootBarDelayFinishWait), self.lootDelayFinishFadeOutInterval.interval(self.lootDelayWindow.frame), Func(self.__destroyLootDelayWindow))
                elif self.lootBarDelayInterruptColor:
                    self.__getProgressBarFrame().setColor(self.lootBarDelayInterruptColor)
                self.lootDelayFadeOutSeq = Sequence(Wait(self.lootBarDelayInterruptWait), self.lootDelayFadeOutInterval.interval(self.lootDelayWindow.frame), Func(self.__destroyLootDelayWindow))
                self.lootDelayFadeOutSeq.start()
                self.stopSound('progressContainer')
        return

    def __calcNumItemsTooLoot(self):
        itemsToLoot = 0
        for itemSlot in self.lootContainer.itemSlots:
            if not itemSlot.isHidden():
                itemsToLoot += 1

        return itemsToLoot

    def __warnUserAboutClosingLoot(self):
        if not self.msgBoxDialog:
            if self.__calcNumItemsTooLoot() > 0:
                msgText = TextCatalog.getClienttext('duelDialogWarningTakeLoot', decodeStringEscape=True)
                df = DialogFactory.getSingleton()
                if df:
                    self.msgBoxDialog = df.createDialog(msgText, ['buttonNo', 'buttonYes'], [self.msgBoxNoClicked, self.msgBoxYesClicked], [[], []])
                    self.msgBoxDialog.reparentTo(globalObjects.getCenter())
                    self.msgBoxDialog.setPos(-self.msgBoxDialog.getDimensions() / 2)
                else:
                    logging.warning('DialogFactory not instantiated yet - cannot open MessageBox')
            else:
                self.msgBoxYesClicked()
        return

    def __destroyMessageBox(self):
        if self.msgBoxDialog:
            self.msgBoxDialog.destroy()
        self.msgBoxDialog = None
        return

    @handle('equip-bag')
    def equipBag(self, bagID):
        if bagID == BI_LootBag:
            self.__createLootContainer()
        return

    @handle('destroy-bag')
    def destroyBag(self, bagID):
        if bagID == BI_LootBag:
            self.__destroyLootContainer()
        return

    @handle('gamegui-abortLoot')
    def abortLoot(self):
        if self.lootContainer:
            self.__destroyLootContainer()
        self.__fadeOutLootDelayWindow(False)
        return

    @handle('item-update')
    def handleItemUpdate(self, bagID, slotID, oldItem, newItem):
        if bagID == BI_LootBag:
            if self.lootContainer:
                if newItem is not None:
                    self.__lootItemSet.add(slotID)
                    self.__showLootIfConditionsAreMet()
                else:
                    self.lootContainer.itemSlots[slotID].hide()
                    if hasattr(self.lootContainer, 'vg'):
                        self.lootContainer.vg.update()
                        self.lootContainer.update()
                    if self.__calcNumItemsTooLoot() == 0:
                        self.lootCloseButtonClickHandler()
            else:
                logging.error('got an item update for the lootContainer but none is open')
        return

    @handle('minigame-activate')
    def handleMinigameActivate(self, minigame):
        self.duelOngoing = minigame.minigameType == MT_Duel
        return

    @handle('minigame-deactivate')
    def handleMinigameDeactivate(self, minigame):
        self.duelOngoing = False
        self.__showLootIfConditionsAreMet()
        return

    @handle('gamegui-displayLootDelay')
    def handleDisplayLootDelay(self):
        self.__createLootDelayWindow()
        self.playSound('progressContainer')
        return

    def msgBoxNoClicked(self):
        self.__destroyMessageBox()
        return

    def msgBoxYesClicked(self):
        self.__destroyMessageBox()
        self.duelRewardContainer = False
        MessageOut(closeLootWindowMsg)
        messenger.send('gamegui-abortLoot')
        return

    def lootCloseButtonClickHandler(self):
        if self.lootContainer:
            if self.duelRewardContainer:
                self.__warnUserAboutClosingLoot()
            else:
                ContainerMessageHandler.closeLootContainer()
        return

    def lootSelectedClickHandler(self, slot, index):
        MessageOut(takeLootMsg, SlotID(index))
        return

    def setLootDelayOffset(self, data):
        self.lootDelayOffset = data
        return

    def setLootContainerPos(self, data):
        self.lootContainerPos = data
        return

    def setTextColor(self, data):
        self.textColor = data
        return

    def setTextPos(self, data):
        self.textPos = data
        return

    def setTextScale(self, data):
        self.textScale = (data, -data)
        return

    def setTextFont(self, data):
        self.textFont = Font(data).getTextFont()
        return

    def setLootBarDelayFinishColor(self, data):
        self.lootBarDelayFinishColor = data
        return

    def setLootBarDelayInterruptColor(self, data):
        self.lootBarDelayInterruptColor = data
        return

    def setLootBarDelayFinishWait(self, data):
        self.lootBarDelayFinishWait = data
        return

    def setLootBarDelayInterruptWait(self, data):
        self.lootBarDelayInterruptWait = data
        return

    def loadLootDelayFadeOutIntervalData(self, data):
        self.lootDelayFadeOutInterval = SimpleInterval(buildIntervalName(self, 'lootDelayFadeOut'), data)
        return

    def loadLootDelayFinishFadeOutIntervalData(self, data):
        self.lootDelayFinishFadeOutInterval = SimpleInterval(buildIntervalName(self, 'lootDelayFadeOut'), data)
        return


# return  # was bare module-level return

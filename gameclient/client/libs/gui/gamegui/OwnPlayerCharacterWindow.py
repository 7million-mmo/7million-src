# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\OwnPlayerCharacterWindow.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from panda3d.core import Vec3, Vec4
import direct.gui.DirectGuiGlobals as DGG
from proto.framework.Service import Service, Command, handle
from proto.framework.TextCatalog import TextCatalog
from proto.engine.SoundSource import SoundSource
from proto.gui.Draggable import Draggable
from proto.gui.utilities import isCursorHidden
from client.libs.gui.gamegui.PlayerCharacterWindow import PlayerCharacterWindow
from client.libs.network.Protocol import BI_Player
from client.libs.network.Message import MessageOut
from client.libs.network.Protocol import chooseTitleMsg
from client.libs.network.ProtocolDatatypes import StableID
from client.libs.gui.gamegui.ItemSlot import ItemSlot
from client.libs.AchievementLog import AchievementLog

class OwnPlayerCharacterWindow(PlayerCharacterWindow, Draggable, SoundSource):

    def __init__(self, configPath, character):
        PlayerCharacterWindow.__init__(self, configPath, character, BI_Player)
        self.addCommand(Command('charWin-droppingInto', self.droppingInto))
        self.addCommand(Command('charWin-highLightItemSlot', self.highlightTargetItemSlot))
        self.addCommand(Command('achievementStatesChanged', self.setTitleChooserOptions))
        self.activate()
        Draggable.__init__(self, ['ItemSlot'], ['ItemSlot'], None)
        self.setDelayedDrag(True)
        characterFrame = self.getElementByName('characterPortraitWidget')
        if characterFrame:
            characterFrame.bind(DGG.WITHIN, self.within)
            characterFrame.bind(DGG.WITHOUT, self.without)
        return

    def destroy(self):
        characterFrame = self.getElementByName('characterPortraitWidget')
        if characterFrame is not None:
            characterFrame.unbind(DGG.WITHIN)
            characterFrame.unbind(DGG.WITHOUT)
        PlayerCharacterWindow.destroy(self)
        Draggable.destroy(self)
        self.removeAllSounds()
        return

    def buildGuiElementsFromChildList(self, nodes, constants):
        PlayerCharacterWindow.buildGuiElementsFromChildList(self, nodes, constants)
        al = AchievementLog.getSingleton()
        if al:
            self.setTitleChooserOptions(al.getAchievementTitles(), setTitle=False)
        return

    def _updateName(self):
        PlayerCharacterWindow._updateName(self)
        if self.character is not None:
            title = self.character.getTitle()
            if title:
                titleChooser = self.getElementByName('titleChooser')
                if titleChooser:
                    titleChooser.setSelectedOption(title)
        return

    def modifyNodes(self, nodes):
        nodes = PlayerCharacterWindow.modifyNodes(self, nodes)
        return nodes

    def getExcludeElements(self):
        return [
         'titelLabel']

    def within(self, mouseWatcher):
        if not isCursorHidden():
            messenger.send('draggable-enter', [self])
        return

    def without(self, mouseWatcher):
        if not isCursorHidden():
            messenger.send('draggable-exit', [self])
        return

    def update(self, character):
        PlayerCharacterWindow.update(self, character)
        self._updateSkillProgress()
        return

    def _updateSkillProgress(self):
        skillBar = self.getElementByName('skillBar')
        if self.character and skillBar:
            skillBar.update(self.character.getSkillProgress())
        return

    def updateSkillProgress(self):
        self._updateSkillProgress()
        return

    def _dressUndressOnUpdate(self, oldItem, newItem):
        if self.character is not None:
            avatar = self.character.getAvatar()
            if avatar and self.character.getAvatarCustomized():
                if newItem is not None:
                    self.dressAvatar(avatar, newItem.resourceID)
                elif oldItem is not None:
                    self.undressAvatar(avatar, oldItem.resourceID)
                else:
                    logging.warning('bad attempt to update ItemSlot - oldItem AND newItem is None')
        return

    def notifyPlayerEquipChanged(self, *args):
        self._updateCharacterFrame()
        messenger.send('playerEquipChanged', [self.character])
        return

    def dressAvatar(self, avatar, id):
        avatar.dressSet([id], self.notifyPlayerEquipChanged)
        self.playSound('dress')
        return

    def undressAvatar(self, avatar, id):
        avatar.undress(id)
        self.playSound('undress')
        self.notifyPlayerEquipChanged()
        return

    @handle('charWin-droppingInto')
    def droppingInto(self, dragable, target):
        originalTarget = target
        if dragable is not None and dragable != self and dragable._getItem():
            target = None
            for itemSlot in self.itemSlots:
                if itemSlot.checkIfItemAccepted(dragable._getItem()):
                    target = itemSlot
                    break

            if target is None:
                target = dragable
            dragable.droppingInto(dragable, target)
        if originalTarget and hasattr(originalTarget, 'setIconState'):
            originalTarget.setIconState(ItemSlot.Normal)
        return

    @handle('charWin-highLightItemSlot')
    def highlightTargetItemSlot(self, item, enable):
        for itemSlot in self.itemSlots:
            itemSlot.highlight(item and enable and itemSlot.checkIfItemAccepted(item))

        return

    @handle('achievementStatesChanged')
    def setTitleChooserOptions(self, options, setTitle=True):
        completeOptions = [
         TextCatalog.getClienttext('characterWindowNoTitle')]
        completeOptions.extend(options)
        chooseroptions = [text for text in completeOptions]
        titleChooser = self.getElementByName('titleChooser')
        if titleChooser:
            titleChooser.setOptions(chooseroptions, doCallback=False)
            if setTitle:
                self._updateName()
        return

    def titleChooserOptionSelectHandler(self, optIndex, element):
        titleChooser = self.getElementByName('titleChooser')
        if titleChooser:
            selectedTitle = titleChooser.getSelectedText()
            al = AchievementLog.getSingleton()
            if al:
                achievementID = al.getAchievementIDByTitle(selectedTitle)
                if achievementID is None:
                    achievementID = -1
                MessageOut(chooseTitleMsg, StableID(achievementID))
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\NonPlayerCharacterWindow.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from proto.framework.Configurable import Configurable
from proto.framework.IndentedFileParser import parse, buildChildLists, ParserNode
from proto.framework.Runnable import Runnable
from client.libs.network.Protocol import factionIDToString
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.DuplicateGuiElementsMixin import DuplicateGuiElementsMixin

class NonPlayerCharacterWindow(GuiBuilder, Configurable, DuplicateGuiElementsMixin, Runnable):

    def __init__(self, configPath, character):
        GuiBuilder.__init__(self)
        self.itemEnableDragNDrop = None
        self.layoutFile = None
        Configurable.__init__(self, configPath)
        self.initialize()
        self.rotateSpeed = 0.0
        Runnable.__init__(self)
        Runnable.deactivate(self)
        nodes = self.readNodes(self.layoutFile)
        nodes = self.modifyNodes(nodes)
        nodes = buildChildLists(nodes)
        self.buildGuiElementsFromChildList(nodes, self.getConstants())
        self.stash()
        self.update(character)
        return

    def destroy(self):
        Runnable.deactivate(self)
        GuiBuilder.destroy(self)
        self.character = None
        return

    def tick(self, dt):
        characterFrame = self.getElementByName('characterPortraitWidget')
        if characterFrame:
            characterFrame.rotateActor(dt * self.rotateSpeed)
        return

    def getConstants(self):
        return {}

    def getExcludeElements(self):
        return [1, 2, 3, 4, 5, 6]

    def modifyNodes(self, nodes):
        return DuplicateGuiElementsMixin.modifyNodes(self, nodes)

    def closeButtonClickHandler(self):
        self.stash()
        return

    def update(self, character):
        self.character = character
        if self.character:
            self._updateName()
            self._updateFaction()
            self._updateCharacterFrame()
        return

    def _updateName(self):
        nameText = ''
        titelText = ''
        if self.character:
            nameText = self.character.getName()
            title = self.character.getTitle()
            if title:
                titelText = title
        textLabel = self.getElementByName('nameLabel')
        if textLabel:
            textLabel.updateTextParams(characterName=nameText)
        if self.hasElementWithName('titelLabel'):
            titelLabel = self.getElementByName('titelLabel')
            titelLabel.updateTextParams(characterTitle=titelText)
        return

    def _updateFaction(self):
        factionLogo = self.getElementByName('factionLogo')
        if factionLogo and self.character:
            factionLogo.update(factionIDToString.get(self.character.getFaction(), ''))
        return

    def _updateCharacterFrame(self):
        if self.character:
            characterFrame = self.getElementByName('characterPortraitWidget')
            if characterFrame:
                characterFrame.update(self.character)
                if self.isStashed():
                    characterFrame.setActive(False)
        return

    def _getElementsByPrefix(self, prefix, count):
        elements = []
        for suffix in [num for num in range(count)]:
            element = self.getElementByName(prefix + str(suffix))
            if element:
                elements.append(element)

        return elements

    def stash(self):
        GuiBuilder.stash(self)
        characterFrame = self.getElementByName('characterPortraitWidget')
        if characterFrame:
            characterFrame.setActive(False)
        return

    def unstash(self):
        if self.isStashed():
            characterFrame = self.getElementByName('characterPortraitWidget')
            if characterFrame:
                characterFrame.setActive(True)
                characterFrame.rotateActor(0, relative=False)
            GuiBuilder.unstash(self)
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

    def setItemEnableDragNDrop(self, itemEnableDragNDrop):
        self.itemEnableDragNDrop = itemEnableDragNDrop
        return

    def setWindowLayout(self, layoutFile):
        self.layoutFile = layoutFile
        return


# return  # was bare module-level return

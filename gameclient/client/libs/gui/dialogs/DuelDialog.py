# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\DuelDialog.pyo
# Compiled at: 2009-12-01 03:22:27
import logging
from os.path import dirname
from panda3d.core import Vec3, Vec4
from proto.framework.IndentedFileParser import parse, buildChildLists, ParserNode
from proto.framework.Configurable import Configurable
from proto.engine.SoundSource import SoundSource
from client.libs.utilities import firstCharacterToLowercase
from client.libs.network.Message import MessageOut
from client.libs.network.Protocol import chooseMinigameRequestMsg
from client.libs.network.Protocol import migameStringToCode
from client.libs.network.ProtocolDatatypes import Int, Byte
from client.libs.gui.gamegui.GameGUI import GameGUI
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.DuplicateGuiElementsMixin import DuplicateGuiElementsMixin
from client.libs.gui.MsgBoxMixin import MsgBoxMixin
from client.libs.gui.dialogs.AgreementDialog import AgreementDialog
from client.libs.gui.dialogs.RepositionsDressingRoomMixin import RepositionsDressingRoomMixin
from client.libs.MiniGames import MiniGames
import direct.gui.DirectGuiGlobals as DGG

class DuelDialog(AgreementDialog, SoundSource, DuplicateGuiElementsMixin, RepositionsDressingRoomMixin):

    def __init__(self, ownPlayer, otherPlayer, messageDispatcher, answerDispatcher, cancelCallback=None):
        AgreementDialog.__init__(self, ownPlayer, otherPlayer, cancelCallback)
        Configurable.__init__(self, 'data/config/dialogs/duelDialog.ini')
        self.initialize()
        nodes = self.readNodes('data/config/dialogs/duelDialog_Layout.ini')
        nodes = self.modifyNodes(nodes)
        nodes = buildChildLists(nodes)
        self.buildGuiElementsFromChildList(nodes, self.getConstants())
        self.initDialogEntries()
        MsgBoxMixin.__init__(self)
        self.lastSuccessFullSelectedMinigame = None
        gui = GameGUI.getSingleton()
        if gui:
            gui.selectCharacter(self.otherPlayer)
        self.dockDressingRoom()
        return

    def destroy(self):
        self.removeAllSounds()
        AgreementDialog.destroy(self)
        self.undockDressingRoom()
        return

    def modifyNodes(self, nodes):
        (templateIdxStart, templateNodes) = self.extractTemplate(nodes, 'miniGameGroup')
        if templateIdxStart >= 0:
            minigames = MiniGames.getSingleton()
            insertIndex = templateIdxStart
            for minigameType in minigames.getMinigamesOrder():
                for (idx, templateNode) in enumerate(templateNodes):
                    node = ParserNode(templateNode)
                    nodeName = node.args.get('name', None)
                    if nodeName and nodeName == 'game':
                        iconIniFileName = dirname(node.args['geom'][0]) + '/Icon' + minigames.getMinigameName(minigameType) + '.ini'
                        node.args['geom'] = tuple([iconIniFileName] + list(node.args['geom'][1:]))
                        node.args['extraArg'] = minigameType
                    if node.parent:
                        if node.parent in templateNodes:
                            parentIndex = templateNodes.index(node.parent)
                            node.parent = nodes[insertIndex + parentIndex - idx]
                    nodes.insert(insertIndex, node)
                    insertIndex = insertIndex + 1

        else:
            logging.warning("DuelDialog modifyNodes 'miniGameGroup' not found in layout ini file")
        return nodes

    def initDialogEntries(self):
        AgreementDialog.initDialogEntries(self)
        outerFrameElement = self.getElementByName('outerFrame')
        firstLineElement = self.getElementByName('firstLine')
        beforeFirstLineElement = self.getElementByName('beforeFirstLine')
        if outerFrameElement and firstLineElement and beforeFirstLineElement:
            outerFrameDimensions = outerFrameElement.getDimensions()
            firstLineElement.setMinimalDimensions(Vec3(outerFrameDimensions[0], 0, 0))
            beforeFirstLineElement.update()
        gameSelectionGroupElement = self.getElementByName('gameSelectionGroup')
        skillLevelGroupElement = self.getElementByName('skillLevelGroup')
        chooseGameGroupElement = self.getElementByName('chooseGameGroup')
        if gameSelectionGroupElement and skillLevelGroupElement and chooseGameGroupElement:
            gameSelectionGroupDimensions = gameSelectionGroupElement.getDimensions()
            skillLevelGroupElement.setMinimalDimensions(Vec3(gameSelectionGroupDimensions[0], 0, 0))
            chooseGameGroupElement.update()
        buttonMainGroup = self.getElementByName('gameSelectionGroup')
        minigames = MiniGames.getSingleton()
        if buttonMainGroup:
            for buttonGroup in buttonMainGroup.elements:
                minigameType = 0
                for idx in range(len(buttonGroup.elements)):
                    if buttonGroup.elements[idx].getElementName() == 'game':
                        if buttonGroup.elements[idx]['state'] == DGG.NORMAL:
                            buttonGroup.elements[idx].guiItem.setState(1)
                        else:
                            buttonGroup.elements[idx].guiItem.setState(0)
                        minigameType = buttonGroup.elements[idx].extraArg

                for idx in range(len(buttonGroup.elements)):
                    if buttonGroup.elements[idx].getElementName() == 'gameText':
                        buttonGroup.elements[idx].textID = firstCharacterToLowercase(minigames.getMinigameName(minigameType) + 'Name')
                        buttonGroup.elements[idx].updateTextParams()
                        buttonGroup.elements[idx].hide()

                buttonGroup.selectedGame = False

        self.changeChoosingGameState(False)
        return

    def destroy(self):
        self.removeAllSounds()
        AgreementDialog.destroy(self)
        MsgBoxMixin.destroy(self)
        return

    def getSkillLevel(self):
        return min(self.ownPlayer.getSkillLevel(), self.otherPlayer.getSkillLevel())

    def getConstants(self):
        generalConstants = AgreementDialog.getConstants(self)
        ownDuelScore = self.__getDuelScoreOfPlayer(self.ownPlayer)
        otherDuelScore = self.__getDuelScoreOfPlayer(self.otherPlayer)
        ownConstants = {'yourTextParams': {'duelScore': ownDuelScore, 'rankTitle': (self.ownPlayer.getDuellistRankName())}, 'otherTextParams': {'duelScore': otherDuelScore, 'rankTitle': (self.otherPlayer.getDuellistRankName())}, 'skillLevelParams': {'skillLevel': (self.getSkillLevel())}}
        generalConstants.update(ownConstants)
        generalConstants.update(migameStringToCode)
        return generalConstants

    def __getDuelScoreOfPlayer(self, player):
        if player.getDuellistProgress():
            return player.getDuellistProgress().current
        else:
            return 0
        return

    def changeSelectedGame(self, chosenGameIdx):
        buttonMainGroup = self.getElementByName('gameSelectionGroup')
        if buttonMainGroup:
            for buttonGroup in buttonMainGroup.elements:
                idx = self.getMiniGameButtonIdx(buttonGroup, 'game')
                idx2 = self.getMiniGameButtonIdx(buttonGroup, 'gameText')
                if idx is not None:
                    button = buttonGroup.elements[idx]
                    if button.extraArg == chosenGameIdx:
                        buttonGroup.selectedGame = True
                        if button.guiItem.getState() != 3:
                            button.guiItem.setState(2)
                        if idx2 is not None:
                            button = buttonGroup.elements[idx2].show()
                    else:
                        buttonGroup.selectedGame = False
                        if button.guiItem.getState() != 3:
                            button.guiItem.setState(1)
                        if idx2 is not None:
                            button = buttonGroup.elements[idx2].hide()

        return

    def getSelectedMinigame(self):
        ret = -1
        buttonGroup = self.getElementByName('gameSelectionGroup')
        if buttonGroup:
            idx = 0
            while idx < len(buttonGroup.elements) and ret == -1:
                if buttonGroup.elements[idx].selectedGame:
                    idx2 = self.getMiniGameButtonIdx(buttonGroup.elements[idx], 'game')
                    if idx2 is not None:
                        ret = buttonGroup.elements[idx].elements[idx2].extraArg
                idx = idx + 1

        return ret

    def getMiniGameButtonIdx(self, buttonGroup, elementName):
        ret = None
        idxInner = 0
        while idxInner < len(buttonGroup.elements) and ret == None:
            if buttonGroup.elements[idxInner].getElementName() == elementName:
                ret = idxInner
            idxInner = idxInner + 1

        return ret

    def getMinigameButtonGroup(self, index):
        ret = None
        buttonGroup = self.getElementByName('gameSelectionGroup')
        if buttonGroup:
            idx = 0
            while idx < len(buttonGroup.elements) and ret == None:
                idxInner = 0
                while idxInner < len(buttonGroup.elements[idx].elements) and ret == None:
                    if buttonGroup.elements[idx].elements[idxInner].getElementName() == 'game' and buttonGroup.elements[idx].elements[idxInner].extraArg == index:
                        ret = buttonGroup.elements[idx]
                    idxInner = idxInner + 1

                idx = idx + 1

        return ret

    def chooseMinigameMsgHandler(self, chosenGameIdx):
        self.lastSuccessFullSelectedMinigame = chosenGameIdx
        self.changeSelectedGame(chosenGameIdx)
        return

    def chooseMinigameAckMsgHandler(self, chosenGameIdx):
        self.lastSuccessFullSelectedMinigame = chosenGameIdx
        return

    def chooseMinigameRejectMsgHandler(self):
        self.changeSelectedGame(self.lastSuccessFullSelectedMinigame)
        return

    def gamePressHandler(self, chosenGameIdx, mouseWatcher):
        buttonGroupElement = self.getMinigameButtonGroup(chosenGameIdx)
        if buttonGroupElement:
            idx = self.getMiniGameButtonIdx(buttonGroupElement, 'game')
            if idx is not None:
                if buttonGroupElement.elements[idx]['state'] == DGG.NORMAL:
                    self.changeSelectedGame(chosenGameIdx)
        MessageOut(chooseMinigameRequestMsg, Byte(chosenGameIdx))
        return

    def gameWithinHandler(self, chosenGameIdx, mouseWatcher):
        buttonGroupElement = self.getMinigameButtonGroup(chosenGameIdx)
        if buttonGroupElement:
            idx = self.getMiniGameButtonIdx(buttonGroupElement, 'game')
            if idx is not None:
                if buttonGroupElement.elements[idx]['state'] == DGG.NORMAL:
                    buttonGroupElement.elements[idx].guiItem.setState(3)
        return

    def gameWithoutHandler(self, chosenGameIdx, mouseWatcher):
        buttonGroupElement = self.getMinigameButtonGroup(chosenGameIdx)
        if buttonGroupElement:
            idx = self.getMiniGameButtonIdx(buttonGroupElement, 'game')
            if idx is not None:
                if buttonGroupElement.elements[idx]['state'] == DGG.NORMAL:
                    if buttonGroupElement.selectedGame:
                        buttonGroupElement.elements[idx].guiItem.setState(2)
                    else:
                        buttonGroupElement.elements[idx].guiItem.setState(1)
        return

    def bothReadyStateHandler(self):
        AgreementDialog.bothReadyStateHandler(self)
        self.playSound('startDuel')
        return

    def offerReadyStateHandler(self, ownReady, otherReady):
        AgreementDialog.offerReadyStateHandler(self, ownReady, otherReady)
        self.changeChoosingGameState(ownReady or otherReady)
        return

    def changeChoosingGameState(self, isReady):
        self.changeChoosingWindowState(isReady, 'chooseGameWindow')
        return


# return  # was bare module-level return

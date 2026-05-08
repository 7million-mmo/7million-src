# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\FriendsList.pyo
# Compiled at: 2009-12-01 03:22:27
import logging
from math import ceil
from panda3d.core import Vec3, Vec4, NodePath
import direct.gui.DirectGuiGlobals as DGG
from proto.framework.pcast import cast
from proto.framework.IndentedFileParser import parse, buildChildLists, ParserNode
from proto.framework.Configurable import Configurable
from proto.framework.TextCatalog import TextCatalog
from proto.framework.IndentedFileParser import parse, buildChildLists, copyNodeList, ParserNode
from client.libs.network.Message import MessageOut
from client.libs.network.Protocol import factionIDToString, addToFriendsListMsg, removeFromFriendsListMsg, invitePlayerToGroupMsg
from client.libs.network.ProtocolDatatypes import String, ObjectID
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.CreateScrollableListMixin import CreateScrollableListMixin
from client.libs.gui.DuplicateGuiElementsMixin import DuplicateGuiElementsMixin
from client.libs.gui.gamegui.DialogFactory import DialogFactory
from client.libs.gui.gamegui.GameGUI import GameGUI
from client.libs.gui.dialogs.AddFriendDialog import AddFriendDialog
import client.libs.globalObjects as globalObjects

class FriendsList(GuiBuilder, Configurable, CreateScrollableListMixin, DuplicateGuiElementsMixin):

    def __init__(self, configPath):
        GuiBuilder.__init__(self)
        self.windowLayout = None
        self.gamegui = GameGUI.getSingleton()
        self.friendsList = {}
        self.friendLabels = {}
        self.templateNodes = None
        self.selectedFriend = None
        self.defaultColorMO = Vec4(1, 1, 1, 1)
        self.selectionColor = Vec4(1, 1, 1, 1)
        self.selectionColorMO = Vec4(1, 1, 1, 1)
        self.disabledColor = Vec4(1, 1, 1, 1)
        self.disabledColorMO = Vec4(1, 1, 1, 1)
        self.disabledSelectionColor = Vec4(1, 1, 1, 1)
        self.disabledSelectionColorMO = Vec4(1, 1, 1, 1)
        Configurable.__init__(self, configPath)
        self.initialize()
        nodes = self.readNodes(self.windowLayout)
        nodes = self.modifyNodes(nodes)
        nodes = buildChildLists(nodes)
        self.buildGuiElementsFromChildList(nodes, self.getConstants())
        self.stash()
        self.addFriendDialog = AddFriendDialog(self.addFriendCallback)
        self.toggleButtons()
        return

    def destroy(self):
        if self.addFriendDialog:
            self.addFriendDialog.destroy()
            self.addFriendDialog = None
        self.templateNodes = None
        self.friendsList = {}
        self.friendLabels = {}
        GuiBuilder.destroy(self)
        return

    def getExcludeElements(self):
        excludes = []
        return excludes

    def getConstants(self):
        return {}

    def modifyNodes(self, nodes):
        nodes = DuplicateGuiElementsMixin.modifyNodes(self, nodes)
        (templateIdxStart, self.templateNodes) = self.extractTemplate(nodes, 'templateGroup')
        if self.templateNodes:
            self.templateNodes[0].parent = None
        return nodes

    def createScrollElements(self, scrolledFrameSize):
        friendElements = []
        self.friendLabels = {}
        if self.friendsList:
            for friend in list(self.friendsList.values()):
                faction = factionIDToString.get(friend.faction, '')
                if friend.isLoggedOn:
                    sectorName = '??'
                    if globalObjects.sectorRegistry:
                        sector = globalObjects.sectorRegistry.sectors.get(friend.sectorID, None)
                        if sector is not None:
                            sectorName = sector.getName()
                else:
                    sectorName = TextCatalog.getClienttext('friendsListOffline')
                constants = {}
                constants['$friendText'] = friend.name.title()
                constants['$friendInfoText'] = TextCatalog.getClienttext('friendsListDescription', faction=TextCatalog.getClienttext('characterWindowFaction%s' % faction), level=friend.skilllevel, sector=sectorName)
                constants['$objectID'] = [friend.objectID]
                guiBuilder = GuiBuilder()
                copyNodes = copyNodeList(self.templateNodes)
                for node in copyNodes:
                    nodeName = node.args.get('name', None)
                    if nodeName:
                        if nodeName == 'friendLabel':
                            node.args['command'] = self.friendLabelClickHandler
                            if friend.isLoggedOn:
                                node.args['text_fgMO'] = self.defaultColorMO
                            else:
                                node.args['text_fg'] = self.disabledColor
                                node.args['text_fgMO'] = self.disabledColorMO
                        if nodeName == 'friendInfoLabel':
                            if not friend.isLoggedOn:
                                node.args['text_fg'] = self.disabledColor

                guiBuilder.buildGuiElementsFromChildList(copyNodes, constants)
                guiBuilder.setupTooltips(self.getRootElements()[0])
                friendElements.extend(guiBuilder.getRootElements())
                elem = guiBuilder.getElementsByNames(['friendLabel'])
                if elem:
                    self.friendLabels[friend.objectID] = elem[0]

        return friendElements

    def update(self, friendsList):
        self.friendsList = friendsList
        CreateScrollableListMixin.createScrollableList(self, 'friendsListScrolledWindow', 'friendsGroup')
        if self.selectedFriend:
            self.selectFriend(self.selectedFriend)
        self.toggleButtons()
        return

    def selectFriend(self, objectID):
        buttonElement = self.friendLabels.get(objectID, None)
        if buttonElement is not None:
            buttonElement.text_OldfgNoMO = buttonElement.text_fgNoMO
            buttonElement.text_OldfgMO = buttonElement.text_fgMO
            if self.isPlayerOnline(objectID):
                selectionColor = self.selectionColor
                selectionColorMO = self.selectionColorMO
            else:
                selectionColor = self.disabledSelectionColor
                selectionColorMO = self.disabledSelectionColorMO
            buttonElement.text_fgNoMO = self.selectionColor
            buttonElement['text_fg'] = self.selectionColor
            buttonElement.text_fgMO = self.selectionColorMO
        return

    def deselectFriend(self, objectID):
        buttonElement = self.friendLabels.get(objectID, None)
        if buttonElement is not None:
            buttonElement.text_fgNoMO = buttonElement.text_OldfgNoMO
            buttonElement.text_fgMO = buttonElement.text_OldfgMO
            buttonElement['text_fg'] = buttonElement.text_fgNoMO
        return

    def toggleButtons(self):
        (playerSelected, onlinePlayerSelected) = self.isOnlinePlayerSelected()
        self.enableElement('removeFriend', playerSelected)
        self.enableElement('inviteFriend', onlinePlayerSelected)
        self.enableElement('whisperFriend', onlinePlayerSelected)
        return

    def enableElement(self, elementName, enable):
        elem = self.getElementByName(elementName)
        if elem:
            if enable:
                elem.enable()
            else:
                elem.disable()
        return

    def isOnlinePlayerSelected(self):
        onlinePlayerSelected = False
        playerSelected = self.selectedFriend is not None
        friend = self.getSelectedFriendStruct()
        if friend is not None:
            onlinePlayerSelected = friend.isLoggedOn
        return (
         playerSelected, onlinePlayerSelected)

    def getSelectedFriendStruct(self):
        return self.getFriendStruct(self.selectedFriend)

    def getFriendStruct(self, objectID):
        return self.friendsList.get(objectID, None)

    def isPlayerOnline(self, objectID):
        friend = self.getFriendStruct(objectID)
        if friend is not None:
            return friend.isLoggedOn
        else:
            return False
        return

    def closeButtonClickHandler(self):
        self.stash()
        return

    def addFriendClickHandler(self):
        playerName = None
        if self.gamegui is not None:
            player = self.gamegui.getOtherSelectedPlayer()
            if player is not None:
                playerName = player.getName()
        if playerName is None:
            self.addFriendDialog.unstash()
        else:
            self.addFriendCallback(playerName)
        return

    def addFriendCallback(self, playerName):
        if playerName:
            MessageOut(addToFriendsListMsg, String(playerName.lower()))
        return

    def removeFriendClickHandler(self):
        if self.selectedFriend is not None:
            MessageOut(removeFromFriendsListMsg, ObjectID(self.selectedFriend))
        return

    def inviteFriendClickHandler(self):
        if self.selectedFriend is not None:
            MessageOut(invitePlayerToGroupMsg, self.selectedFriend)
        return

    def whisperFriendClickHandler(self):
        whisperFriend = self.getSelectedFriendStruct()
        if whisperFriend is not None:
            messenger.send('start-whisper', [whisperFriend])
        return

    def friendLabelClickHandler(self, objectID):
        self.deselectFriend(self.selectedFriend)
        self.selectedFriend = objectID
        self.selectFriend(self.selectedFriend)
        self.toggleButtons()
        return

    def setWindowLayout(self, configPath):
        self.windowLayout = configPath
        return

    def setDefaultColorMO(self, data):
        self.defaultColorMO = data
        return

    def setSelectionColor(self, data):
        self.selectionColor = data
        return

    def setSelectionColorMO(self, data):
        self.selectionColorMO = data
        return

    def setDisabledColor(self, data):
        self.disabledColor = data
        return

    def setDisabledColorMO(self, data):
        self.disabledColorMO = data
        return

    def setDisabledSelectionColor(self, data):
        self.disabledSelectionColor = data
        return

    def setDisabledSelectionColorMO(self, data):
        self.disabledSelectionColorMO = data
        return


# return  # was bare module-level return

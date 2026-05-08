# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\PeopleWindow.pyo
# Compiled at: 2009-12-01 03:22:27
import logging
from panda3d.core import Vec3, Vec4, TextNode
from proto.engine.Font import Font
from proto.gui.Label import Label
from proto.gui.Frame import Frame
from proto.framework.Configurable import Configurable
from proto.framework.TextCatalog import TextCatalog
from proto.framework.Service import Service, Command, handle
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.CreateScrollableListMixin import CreateScrollableListMixin
from client.libs.gui.MsgBoxMixin import MsgBoxMixin
from client.libs.network.Message import MessageOut
from client.libs.network.Protocol import invitePlayerToGroupMsg, invitePlayerToGangMsg, leaveGangMsg, kickPlayerFromGangMsg
from client.libs.PlayerGang import PlayerGang
from client.libs.PlayerCharacterRegistry import getPlayer, getOwnPlayer, getOwnPlayerID
import direct.gui.DirectGuiGlobals as DGG

class PeopleWindow(GuiBuilder, CreateScrollableListMixin, MsgBoxMixin, Configurable, Service):

    def __init__(self, configPath, layoutFile):
        GuiBuilder.__init__(self)
        self.setTextColor(Vec4(1, 1, 1, 1))
        self.setTextMOColor(Vec4(1, 1, 1, 1))
        self.setTextSelectedColor(Vec4(1, 1, 1, 1))
        self.setTextScale(0)
        self.setSmallTextScale(0)
        self.setTextFont(None)
        self.setNamePos(Vec3(0, 0, 0))
        self.setLevelPos(Vec3(0, 0, 0))
        self.setRankPos(Vec3(0, 0, 0))
        CreateScrollableListMixin.__init__(self)
        Configurable.__init__(self, configPath)
        MsgBoxMixin.__init__(self)
        self.initialize()
        self.gangMemberList = []
        self.ownRank = None
        self.gangMemberSelection = {}
        self.selectedGangMember = None
        self.selectedPlayerCharacter = None
        self.askedFirstTime = True
        self.buildGuiElements(layoutFile)
        self.stash()
        Service.__init__(self, 'PeopleWindow')
        self.addCommand(Command('gamegui-gangChanged', self.updateGangMemberList, False))
        self.activate()
        self.enableElement('addMember', False)
        self.enableElement('removeMember', False)
        self.enableElement('inviteMember', False)
        self.enableElement('talkToMember', False)
        return

    def destroy(self):
        GuiBuilder.destroy(self)
        Service.destroy(self)
        MsgBoxMixin.destroy(self)
        return

    def closeButtonClickHandler(self):
        self.stash()
        return

    @handle('gamegui-gangChanged')
    def updateGangMemberList(self, gangName, memberList):
        self.gangMemberList = []
        self.ownRank = None
        for (objectID, rank) in memberList:
            player = getPlayer(objectID)
            self.gangMemberList.append((player, rank))
            if player == getOwnPlayer():
                self.ownRank = rank

        self.updateGangTitle(gangName)
        CreateScrollableListMixin.createScrollableList(self, 'gangMemberScrollWindow', 'gangMemberVGroup')
        return

    def updateGangTitle(self, gangName):
        gangCaptionLabel = self.getElementByName('gangCaptionLabel')
        if gangCaptionLabel:
            if self.gangMemberList:
                gangCaptionLabel.trimText(TextCatalog.getClienttext('peopleWindowGangCaption', rank=self._getRankName(self.ownRank), gangName=gangName, decodeStringEscape=True))
            else:
                gangCaptionLabel.trimText(TextCatalog.getClienttext('peopleWindowNoGangCaption'))
        return

    def createScrollElements(self, scrolledFrameSize):
        elements = []
        self.gangMemberSelection = {}
        self.selectedGangMember = None
        self.enableElement('addMember', False)
        self.enableElement('removeMember', False)
        self.enableElement('inviteMember', False)
        self.enableElement('talkToMember', False)
        checkbox = self.getElementByName('showOfflineMembers')
        if checkbox and checkbox.isChecked() == 0:
            showAll = False
        else:
            showAll = True
        for (player, rank) in self.gangMemberList:
            if player and (showAll or player.isRendered()):
                objectID = player.getObjectID()
                frame = Frame(name='gangMemberSelection', colorFill=Vec4(0, 0, 0, 0), frameSize=(0, scrolledFrameSize[1], self.scrolledElementHeight, 0), holder=self, relief=None, extraArg=objectID)
                self.gangMemberSelection[objectID] = frame
                elements.append(frame)
                nameLabel = Label(relief=None, text=player.getName(), text_font=self.textFont, text_scale=self.textScale, text_fg=self.textColor, text_align=TextNode.ALeft, pos=self.namePos)
                nameLabel.reparentTo(frame)
                levelLabel = Label(relief=None, text=TextCatalog.getClienttext('peopleWindowLevel', level=player.getSkillLevel()), text_font=self.textFont, text_scale=self.smallTextScale, text_fg=self.textColor, text_align=TextNode.ALeft, pos=self.levelPos)
                levelLabel.reparentTo(frame)
                rankLabel = Label(relief=None, text=self._getRankName(rank), text_font=self.textFont, text_scale=self.textScale, text_fg=self.textColor, text_align=TextNode.ALeft, pos=self.rankPos)
                rankLabel.reparentTo(frame)

        self.playerCharacterSelected(self.selectedPlayerCharacter)
        return elements

    def closeMsgBox(self, buttonId):
        MsgBoxMixin.closeMsgBox(self, buttonId)
        if self.askedFirstTime:
            if buttonId == 1:
                self.askedFirstTime = False
                dlgText = TextCatalog.getClienttext('peopleWindowAbandonGangReally', decodeStringEscape=True)
                self.msgBoxYesNo(dlgText, 'no', 'yes')
        elif buttonId == 1:
            MessageOut(leaveGangMsg)
        return

    def _getRankName(self, rank):
        return TextCatalog.getClienttext('peopleWindowGangRank%s' % rank)

    def _areGangOperationsAllowed(self):
        return self.ownRank is not None and self.ownRank >= PlayerGang.OFFICER

    def _isOwnPlayerSelected(self):
        return self.selectedGangMember == getOwnPlayerID()

    def _isRemovingPlayerAllowed(self):
        if self._isOwnPlayerSelected():
            if self.ownRank != PlayerGang.LEADER:
                return True
            else:
                return len(self.gangMemberList) == 1
        else:
            return self._areGangOperationsAllowed()
        return

    def _leaveGang(self):
        if self.ownRank == PlayerGang.LEADER:
            self.askedFirstTime = True
            dlgText = TextCatalog.getClienttext('peopleWindowAbandonGang', decodeStringEscape=True)
            self.msgBoxYesNo(dlgText, 'no', 'yes')
        else:
            MessageOut(leaveGangMsg)
        return

    def gangMemberSelectionWithinHandler(self, objectID, mouseWatcher):
        if objectID != self.selectedGangMember:
            self._setFrameColor(objectID, self.textMOColor)
        return

    def gangMemberSelectionWithoutHandler(self, objectID, mouseWatcher):
        if objectID != self.selectedGangMember:
            self._clearFrame(objectID)
        return

    def _clearFrame(self, objectID):
        self._setFrameColor(objectID, Vec4(1, 1, 1, 1))
        return

    def _setFrameColor(self, objectID, color):
        frame = self.gangMemberSelection.get(objectID, None)
        if frame:
            frame.setColor(color)
        return

    def playerCharacterSelected(self, objectID):
        self.selectedPlayerCharacter = objectID
        if objectID:
            self.gangMemberSelectionReleaseHandler(objectID, None)
            self.enableElement('addMember', self.selectedPlayerCharacter != self.selectedGangMember and self._areGangOperationsAllowed())
        else:
            self.enableElement('addMember', False)
        return

    def gangMemberSelectionReleaseHandler(self, objectID, mouseWatcher):
        self._clearFrame(self.selectedGangMember)
        if objectID in self.gangMemberSelection:
            self.selectedGangMember = objectID
            self._setFrameColor(objectID, self.textSelectedColor)
            self.enableElement('removeMember', self._isRemovingPlayerAllowed())
            self.enableElement('inviteMember', not self._isOwnPlayerSelected())
            self.enableElement('talkToMember', not self._isOwnPlayerSelected())
        else:
            self.enableElement('removeMember', False)
            self.enableElement('inviteMember', False)
            self.enableElement('talkToMember', False)
        return

    def showOfflineMembersChangedHandler(self, value):
        CreateScrollableListMixin.createScrollableList(self, 'gangMemberScrollWindow', 'gangMemberVGroup')
        return

    def addMemberClickHandler(self):
        if self.selectedPlayerCharacter:
            MessageOut(invitePlayerToGangMsg, self.selectedPlayerCharacter)
        return

    def removeMemberClickHandler(self):
        if self.selectedGangMember:
            if self._isOwnPlayerSelected():
                self._leaveGang()
            else:
                MessageOut(kickPlayerFromGangMsg, self.selectedGangMember)
        return

    def inviteMemberClickHandler(self):
        if self.selectedGangMember:
            MessageOut(invitePlayerToGroupMsg, self.selectedGangMember)
        return

    def talkToMemberClickHandler(self):
        player = getPlayer(self.selectedGangMember)
        if player:
            messenger.send('start-chat', [player])
        return

    def setTextColor(self, data):
        self.textColor = data
        return

    def setTextMOColor(self, data):
        self.textMOColor = data
        return

    def setTextSelectedColor(self, data):
        self.textSelectedColor = data
        return

    def setTextScale(self, data):
        self.textScale = (data, -data)
        return

    def setSmallTextScale(self, data):
        self.smallTextScale = (data, -data)
        return

    def setTextFont(self, data):
        self.textFont = Font(data).getTextFont()
        return

    def setNamePos(self, data):
        self.namePos = data
        return

    def setLevelPos(self, data):
        self.levelPos = data
        return

    def setRankPos(self, data):
        self.rankPos = data
        return


# return  # was bare module-level return

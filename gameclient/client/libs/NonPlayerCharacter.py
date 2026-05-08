# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\NonPlayerCharacter.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.TextCatalog import TextCatalog
from client.libs.network.Protocol import executeObjectActionMsg
from client.libs.network.Protocol import AC_ActivateNPC, NC_TrainerValue, NC_VendorValue, NC_OffersQuestValue, NC_QuestCanBeReturnedValue, NC_OffersRepeatableQuestValue, NC_RepeatableQuestCanBeReturnedValue, NC_Guard
from client.libs.PlayerCharacter import PlayerCharacter
from client.libs.PlayerCharacterRegistry import getOwnPlayer
from client.libs.network.ProtocolDatatypes import Short
from client.libs.network.Message import MessageOut
from client.libs.gui.gamegui.FactionReputationColors import getReputationColor, FactionReputationColors

class NonPlayerCharacter(PlayerCharacter):

    def __init__(self, objectID):
        PlayerCharacter.__init__(self, objectID)
        self.normalH = None
        self.facingH = None
        return

    def setCategoryBits(self, bits):
        PlayerCharacter.setCategoryBits(self, bits)
        if self.categoryBits & (NC_OffersQuestValue | NC_QuestCanBeReturnedValue | NC_OffersRepeatableQuestValue | NC_RepeatableQuestCanBeReturnedValue):
            self.setCursorOnMouseOver('talk')
            self.setCursorOnMouseOverDisabled('talk_disabled')
        elif self.categoryBits & NC_VendorValue:
            self.setCursorOnMouseOver('vendor')
            self.setCursorOnMouseOverDisabled('vendor_disabled')
        elif self.categoryBits & NC_TrainerValue:
            self.setCursorOnMouseOver('trainer')
            self.setCursorOnMouseOverDisabled('trainer_disabled')
        elif self.categoryBits & NC_Guard:
            self.setCursorOnMouseOver('guard')
            self.setCursorOnMouseOverDisabled('guard_disabled')
        else:
            self.setCursorOnMouseOver('talk')
            self.setCursorOnMouseOverDisabled('talk_disabled')
        return

    def avatarCreated(self):
        PlayerCharacter.avatarCreated(self)
        avatar = self.getAvatar()
        if avatar:
            logging.info('flattening NPC character..')
            avatar.asyncFlattenStrong()
        self.hideName()
        return

    def getCharacterClass(self):
        return 'npc'

    def onMouseEnter(self):
        PlayerCharacter.onMouseEnter(self)
        messenger.send('registerFeedbackElement', [self])
        return

    def onMouseLeave(self):
        PlayerCharacter.onMouseLeave(self)
        messenger.send('unregisterFeedbackElement', [self])
        return

    def onMouseUnselect(self):
        PlayerCharacter.onMouseUnselect(self)
        return

    def onMouseSelect(self):
        PlayerCharacter.onMouseSelect(self)
        return

    def onObjectAction(self):
        from client.libs.DialogManager import DialogManager
        dialogManager = DialogManager.getSingleton()
        if dialogManager and dialogManager.isOpenDialogRequestAllowedForObject(self.getObjectID()):
            PlayerCharacter.onObjectAction(self)
            MessageOut(executeObjectActionMsg, self.getObjectID(), Short(AC_ActivateNPC))
        return

    def onObjectActionAcknowledged(self, *args):
        self.normalH = self.getH()
        self.facePlayerCharacter(getOwnPlayer())
        return

    def facePlayerCharacter(self, ownPlayerCharacter):
        if ownPlayerCharacter:
            self.lookAt(ownPlayerCharacter)
            self.facingH = int(self.getH() + 180)
            self.setHpr(self.getH() + 180, 0, 0)
            avatar = self.getAvatar()
            if avatar:
                avatar.playEmote('talk')
        return

    def faceNobody(self):
        if not self.isMoving():
            if self.normalH is not None:
                if self.facingH == int(self.getH()):
                    self.setH(self.normalH)
                self.normalH = None
        return

    def getDebugInfo(self):
        return 'NPC\nName: %s\nObjectID: %s' % (self.getName(), self.getObjectID())

    def getTooltipBorderColor(self):
        if self.categoryBits & NC_Guard:
            return getReputationColor(FactionReputationColors.reputationLevelUnfriendly)
        else:
            return FactionReputationColors.defaultColor
        return

    def getTooltipText(self):
        text = PlayerCharacter.getTooltipText(self)
        if hasattr(TextCatalog, 'getFeedbacksystem'):
            text = text + '\n\n' + TextCatalog.getFeedbacksystem('feedBackLabelText', decodeStringEscape=True)
        return text


# return  # was bare module-level return

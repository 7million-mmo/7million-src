# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\PlayerCharacter.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.TextCatalog import TextCatalog
from client.libs.network.Protocol import factionIDToString
from client.libs.CharacterMovementMessageHandler import CharacterMovementMessageHandler
from client.libs.PlayerCharacterBase import PlayerCharacterBase
from client.libs.gui.gamegui.FactionReputationColors import getOwnReputationColorPropertyForNPC
import client.libs.globalObjects as globalObjects

class PlayerCharacter(PlayerCharacterBase, CharacterMovementMessageHandler):

    def __init__(self, objectID):
        PlayerCharacterBase.__init__(self, objectID)
        CharacterMovementMessageHandler.__init__(self)
        self.__initCharacterMovementMessageHandler()
        return

    def __initCharacterMovementMessageHandler(self):
        a = self.getAvatar()
        if a:
            self.setMovementController(a.controller)
        else:
            logging.warning('Could not initialize the CharacterMovementMessageHandler, because the avatar is still None')
        return

    def getCharacterClass(self):
        return 'pc'

    def avatarCreated(self):
        self.__initCharacterMovementMessageHandler()
        movementState = self.getMovementControllerState()
        PlayerCharacterBase.avatarCreated(self)
        self.setMovementControllerState(movementState)
        if self.getCharacterClass() == 'pc':
            self.updateAnimationSwitcher()
        return

    def getTooltipText(self):
        propertyName = getOwnReputationColorPropertyForNPC(self)
        name = self.getName()
        if propertyName:
            name = '\x01%s\x01%s\x02' % (propertyName, name)
        text = name
        title = self.getTitle()
        if title:
            text = text + '\n' + title
        text = text + '\n' + TextCatalog.getClienttext('tooltipFactionLevel', faction=TextCatalog.getClienttext('tooltipFactionName%s' % factionIDToString.get(self.getFaction(), '')), level=self.getSkillLevel())
        return text

    def updateMovement(self, objectID, movementspeed, rotationspeed, positionX, positionY, heading):
        if self.collision:
            if movementspeed == 0:
                self.collision.disable()
            else:
                self.collision.enable()
        CharacterMovementMessageHandler.updateMovement(self, objectID, movementspeed, rotationspeed, positionX, positionY, heading)
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\PlayerCharacterRegistry.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.Singleton import Singleton
from client.libs.ObjectDictionary import ObjectDictionary

class PlayerCharacterRegistry(ObjectDictionary, Singleton):

    def __init__(self, ownPlayer):
        ObjectDictionary.__init__(self)
        Singleton.__init__(self)
        self.ownPlayer = ownPlayer
        self.addObject(self.ownPlayer)
        return

    def destroy(self):
        self.ownPlayer = None
        self.clear()
        return

    def getOwnPlayer(self):
        return self.ownPlayer

    def getOwnPlayerID(self):
        if self.ownPlayer is not None:
            return self.ownPlayer.getObjectID()
        return

    def getPlayerName(self, objectID):
        name = u''
        player = self.get(objectID, None)
        if player is not None:
            name = player.getName()
        else:
            logging.warning('Name lookup for player with unknown ID: %s', objectID)
        return name


def __getPlayerAttrib(default, getter, *args):
    pcr = PlayerCharacterRegistry.getSingleton()
    if pcr is not None:
        return getter(pcr, *args)
    else:
        logging.warning('The Player Character Registry is not instantiated, returning default value for getter %s', getter)
    return default


def getPlayerName(objectID):
    return __getPlayerAttrib(u'', PlayerCharacterRegistry.getPlayerName, objectID)


def getPlayer(objectID):
    return __getPlayerAttrib(None, PlayerCharacterRegistry.get, objectID, None)


def getOwnPlayer():
    return __getPlayerAttrib(None, PlayerCharacterRegistry.getOwnPlayer)


def getOwnPlayerID():
    return __getPlayerAttrib(None, PlayerCharacterRegistry.getOwnPlayerID)


def stopOwnPlayer():
    player = getOwnPlayer()
    if player:
        avatar = player.getAvatar()
        if avatar:
            avatar.controller.doMovementLogic(player, False, False, False, False, False, False, False)
    return player


def deactivateOwnPlayer():
    player = getOwnPlayer()
    if player:
        player.deactivate()
    return player


def stashOwnPlayer():
    player = getOwnPlayer()
    if player:
        player.stash()
    return player


# return  # was bare module-level return

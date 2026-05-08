# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\FriendsListMessageHandler.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.Service import Service, Command
from client.libs.network.Protocol import friendsListMsg
from client.libs.network.Handler import Handler
from client.libs.gui.dialogs.FriendsList import FriendsList
from client.libs.network.ProtocolDatatypes import ObjectID, String, StableID, Byte, Boolean
from client.libs.TextOutputDispatcher import TextOutputDispatcher

class FriendData:

    def __init__(self, objectID, name, faction, skilllevel, sectorID, isLoggedOn):
        self.objectID = objectID
        self.name = name.value
        self.faction = faction
        self.skilllevel = skilllevel
        self.sectorID = sectorID
        self.isLoggedOn = isLoggedOn
        return

    def getObjectID(self):
        return self.objectID

    def getName(self):
        return self.name.title()


class FriendsListMessageHandler(Service):

    def __init__(self, dialogManager, messageDispatcher, localSettings):
        self.dialogManager = dialogManager
        self.friendsList = FriendsList('data/config/dialogs/friendsList.ini')
        self.friendsStructs = {}
        self.initiated = False
        self.localSettings = localSettings
        if messageDispatcher:
            messageDispatcher.registerHandler(friendsListMsg, Handler(self.updateFriendsList))
        Service.__init__(self)
        self.addCommand(Command('toggleFriendsList', self.toggleDialog))
        self.activate()
        return

    def destroy(self):
        self.dialogManager = None
        self.friendsList.destroy()
        self.friendsList = None
        self.friendsStructs = {}
        self.initiated = False
        self.localSettings = None
        Service.destroy(self)
        return

    def closeDialog(self):
        if self.friendsList is not None:
            self.friendsList.closeButtonClickHandler()
        return

    def toggleDialog(self):
        if self.friendsList is not None:
            if self.friendsList.isStashed():
                if self.dialogManager:
                    self.dialogManager.closeAllDialogs(includingServerMessages=False)
                self.friendsList.unstash()
            else:
                self.friendsList.stash()
        return

    def isOpenDialogRequestAllowedForObject(self, objectID):
        ret = True
        if self.friendsList is not None:
            ret = self.friendsList.isStashed()
        return ret

    def updateFriendsList(self, referencedSerial, friendsList):
        parsedFriendsList = {}
        for (objectID, name, faction, skilllevel, sectorID, isLoggedOn) in friendsList:
            parsedFriendsList[objectID] = FriendData(objectID, name, faction, skilllevel, sectorID, isLoggedOn)

        if self.friendsList is not None:
            self.friendsList.update(parsedFriendsList)
        currentNames = set([friend.name for friend in list(parsedFriendsList.values())])
        if self.initiated:
            oldNames = set([friend.name for friend in list(self.friendsStructs.values())])
            addedNames = currentNames - oldNames
            removedNames = oldNames - currentNames
            for name in addedNames:
                TextOutputDispatcher.writeClienttext('friendAdded', name=name.title())

            for name in removedNames:
                TextOutputDispatcher.writeClienttext('friendRemoved', name=name.title())

            showFriendStatus = True
            if self.localSettings:
                showFriendStatus = self.localSettings.get('notifyFriendsStatus', True)
            if showFriendStatus:
                for newFriend in list(parsedFriendsList.values()):
                    oldFriend = self.friendsStructs.get(newFriend.objectID, None)
                    if oldFriend is not None:
                        if newFriend.isLoggedOn and not oldFriend.isLoggedOn:
                            TextOutputDispatcher.writeClienttext('friendOnline', name=newFriend.name.title())
                        if not newFriend.isLoggedOn and oldFriend.isLoggedOn:
                            TextOutputDispatcher.writeClienttext('friendOffline', name=newFriend.name.title())

        self.friendsStructs = parsedFriendsList
        self.initiated = True
        return


# return  # was bare module-level return

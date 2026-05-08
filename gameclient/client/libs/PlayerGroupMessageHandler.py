# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\PlayerGroupMessageHandler.pyo
# Compiled at: 2009-12-01 03:22:38
from client.libs.TextOutputDispatcher import TextOutputDispatcher
from client.libs.network.Protocol import invitePlayerToGroupMsg, leaveGroupMsg, groupDescriptionMsg, kickPlayerFromGroupMsg
from client.libs.PlayerCharacterRegistry import getPlayerName, getOwnPlayerID
from client.libs.PlayerGroup import PlayerGroup
from client.libs.TeamMessageHandler import TeamMessageHandler

class PlayerGroupMessageHandler(TeamMessageHandler):

    def __init__(self, messageDispatcher, answerDispatcher):
        TeamMessageHandler.__init__(self, messageDispatcher, answerDispatcher, PlayerGroup.getSingleton(), groupDescriptionMsg, invitePlayerToGroupMsg, leaveGroupMsg, kickPlayerFromGroupMsg)
        return

    def teamDescriptionHandler(self, referencedSerial, members):
        self._teamDescription(members)
        return

    def teamChanged(self):
        messenger.send('gamegui-createGroupUnitFrames')
        return

    def youStartedTeam(self):
        TextOutputDispatcher.writeClienttext('chatGroupStarted', npc_name=getPlayerName(getOwnPlayerID()))
        messenger.send('join-group')
        return

    def startedTeam(self, leaderName):
        TextOutputDispatcher.writeClienttext('chatGroupStarted', npc_name=leaderName)
        return

    def youJoinedTeam(self):
        TextOutputDispatcher.writeClienttext('chatYouHaveEnteredGroup')
        messenger.send('join-group')
        return

    def joinedTeam(self, joineeName):
        TextOutputDispatcher.writeClienttext('chatEnteredGroup', npc_name=joineeName)
        return

    def youLeftTeam(self):
        TextOutputDispatcher.writeClienttext('chatYouHaveLeftGroup')
        messenger.send('left-group')
        return

    def leftTeam(self, leaveeName):
        TextOutputDispatcher.writeClienttext('chatHasLeftGroup', npc_name=leaveeName)
        return

    def youKicked(self, kickedPlayerName):
        TextOutputDispatcher.writeClienttext('chatYouKickedSomeBodyFromGroup', name=kickedPlayerName)
        return

    def youDisbandedTeam(self):
        TextOutputDispatcher.writeClienttext('chatYouDisbandedGroup')
        messenger.send('left-group')
        return

    def disbandedTeam(self, leaderName):
        TextOutputDispatcher.writeClienttext('chatTheGroupWasDisbanded')
        return


# return  # was bare module-level return

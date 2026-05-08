# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\PlayerGangMessageHandler.pyo
# Compiled at: 2009-12-01 03:22:38
from client.libs.network.Protocol import gangInitiateCreationMsg, invitePlayerToGangMsg, leaveGangMsg, gangDescriptionMsg, kickPlayerFromGangMsg
from client.libs.network.Handler import Handler
from client.libs.gui.dialogs.CreateGangDialog import CreateGangDialog
from client.libs.TeamMessageHandler import TeamMessageHandler
from client.libs.PlayerGang import PlayerGang
from client.libs.TextOutputDispatcher import TextOutputDispatcher

class PlayerGangMessageHandler(TeamMessageHandler):

    def __init__(self, messageDispatcher, answerDispatcher):
        TeamMessageHandler.__init__(self, messageDispatcher, answerDispatcher, PlayerGang.getSingleton(), gangDescriptionMsg, invitePlayerToGangMsg, leaveGangMsg, kickPlayerFromGangMsg)
        self.createGangDialog = None
        self.answerDispatcher = answerDispatcher
        messageDispatcher.registerHandler(gangInitiateCreationMsg, Handler(self.gangInitiateCreationHandler))
        return

    def destroy(self):
        self.closeCreateDialog()
        self.answerDispatcher = None
        TeamMessageHandler.destroy(self)
        return

    def gangInitiateCreationHandler(self):
        self.createGangDialog = CreateGangDialog(self.answerDispatcher, self.gangCreateDialogClose)
        return

    def closeCreateDialog(self):
        if self.createGangDialog:
            self.createGangDialog.cancelClickHandler()
        return

    def gangCreateDialogClose(self, success):
        self.createGangDialog = None
        return

    def teamDescriptionHandler(self, referencedSerial, name, members):
        self._teamDescription(members)
        self.playerTeam.setName(name.value)
        return

    def teamChanged(self):
        messenger.send('gamegui-gangChanged', [self.playerTeam.getName(), self.playerTeam.getMembersInfo()])
        return

    def youStartedTeam(self):
        TextOutputDispatcher.writeClienttext('chatGangStarted', npc_name=getPlayerName(getOwnPlayerID()))
        messenger.send('join-gang')
        return

    def startedTeam(self, leaderName):
        TextOutputDispatcher.writeClienttext('chatGangStarted', npc_name=leaderName)
        return

    def youJoinedTeam(self):
        TextOutputDispatcher.writeClienttext('chatYouHaveEnteredGang')
        messenger.send('join-gang')
        return

    def joinedTeam(self, joineeName):
        TextOutputDispatcher.writeClienttext('chatEnteredGang', npc_name=joineeName)
        return

    def youLeftTeam(self):
        TextOutputDispatcher.writeClienttext('chatYouHaveLeftGang')
        messenger.send('left-gang')
        return

    def leftTeam(self, leaveeName):
        TextOutputDispatcher.writeClienttext('chatHasLeftGang', npc_name=leaveeName)
        return

    def youKicked(self, kickedPlayerName):
        TextOutputDispatcher.writeClienttext('chatYouKickedSomebodyFromGang', name=kickedPlayerName)
        return

    def youDisbandedTeam(self):
        TextOutputDispatcher.writeClienttext('chatYouDisbandedGang')
        messenger.send('left-gang')
        return

    def disbandedTeam(self, leaderName):
        TextOutputDispatcher.writeClienttext('chatTheGangWasDisbanded')
        return


# return  # was bare module-level return

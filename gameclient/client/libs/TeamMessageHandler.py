# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\TeamMessageHandler.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from client.libs.network.Handler import Handler
from client.libs.network.Protocol import rejectedMsg
from client.libs.PlayerCharacterFactory import PlayerCharacterFactory
from client.libs.PlayerCharacterRegistry import getPlayerName, getOwnPlayerID
from client.libs.TextOutputDispatcher import TextOutputDispatcher
from proto.framework.Service import Service, Command, handle

class TeamMessageHandler(Service):
    TEAMMESSAGE_STARTEDTEAM = 1
    TEAMMESSAGE_YOUKICKED = 2
    TEAMMESSAGE_JOINEDTEAM = 3
    TEAMMESSAGE_LEFTTEAM = 4

    def __init__(self, messageDispatcher, answerDispatcher, playerTeam, descriptionMsg, inviteMsg, leaveMsg, kickMsg):
        if playerTeam:
            self.playerTeam = playerTeam
            self.descriptionMsg = descriptionMsg
            self.kickMsg = kickMsg
            messageDispatcher.registerHandler(descriptionMsg, Handler(self.teamDescriptionHandler))
            answerDispatcher.registerAnswerHandler(inviteMsg, Handler(self.invitePlayerToTeamHandler))
            answerDispatcher.registerAnswerHandler(leaveMsg, Handler(self.leaveTeamHandler))
            answerDispatcher.registerAnswerHandler(kickMsg, Handler(self.leaveTeamHandler))
        else:
            logging.warning('TeamMessageHandler: passed in group/gang is not existing, installing no message handlers')
            self.playerTeam = None
        Service.__init__(self)
        self.delayedMessages = []
        self.activate()
        return

    def destroy(self):
        self.delayedMessages = []
        Service.destroy(self)
        return

    def _teamDescription(self, members):
        if self.playerTeam:
            members = [member for (member,) in members]
            ownPlayerID = getOwnPlayerID()
            if ownPlayerID is not None and ownPlayerID not in members:
                members = []
            oldteam = self.playerTeam.members()
            pcf = PlayerCharacterFactory.getSingleton()
            if pcf:
                addPlayer = False
                removePlayer = False
                for oldmember in oldteam:
                    pcf.destroyGroupPlayerCharacter(oldmember)
                    if oldmember not in members:
                        removePlayer = True

                for member in members:
                    pcf.addGroupPlayerCharacter(member)
                    if member not in oldteam:
                        addPlayer = True

                if removePlayer:
                    pcf.leaveGroupHandler()
                if addPlayer:
                    pcf.joinGroupHandler()
            self.playerTeam.empty()
            if len(members) > 0:
                leader = members[0]
                self.playerTeam.joinAsLeader(leader)
                for member in members[1:]:
                    self.playerTeam.join(member)

                self.__outputDeltaMessages(self.playerTeam.members(), oldteam)
            else:
                self.__outputDeltaMessages([], oldteam)
            self.teamChanged()
        return

    def __outputDeltaMessages(self, current, old):
        ownPlayerID = getOwnPlayerID()
        if current:
            currentLeader = None
            if current:
                currentLeader = current[0]
            oldLeader = None
            if old:
                oldLeader = old[0]
            current = set(current)
            old = set(old)
            joined = current - old
            left = old - current
            if currentLeader in joined:
                joined -= set([currentLeader])
                if currentLeader == ownPlayerID:
                    self.youStartedTeam()
                else:
                    self.__doCallWhenNameIsAvailable(TeamMessageHandler.TEAMMESSAGE_STARTEDTEAM, currentLeader)
            if ownPlayerID in joined:
                joined -= set([ownPlayerID])
                self.youJoinedTeam()
            for joinee in joined:
                self.__doCallWhenNameIsAvailable(TeamMessageHandler.TEAMMESSAGE_JOINEDTEAM, joinee)

            if ownPlayerID in left:
                left -= set([ownPlayerID])
                self.youLeftTeam()
            for leavee in left:
                self.__doCallWhenNameIsAvailable(TeamMessageHandler.TEAMMESSAGE_LEFTTEAM, leavee)

        elif old:
            if ownPlayerID == old[0]:
                self.youDisbandedTeam()
            else:
                self.disbandedTeam(getPlayerName(ownPlayerID))
        return

    def invitePlayerToTeamHandler(self, question, answer):
        if answer.getID() == rejectedMsg:
            TextOutputDispatcher.writeScript(answer.getData()[1], npc_name=answer.getData()[2].value)
        elif answer.getID() == self.descriptionMsg:
            self.teamDescriptionHandler(*answer.getData())
        else:
            logging.error('got an answer with an unexpected id: %s', answer.getID())
        return

    def leaveTeamHandler(self, question, answer):
        if answer.getID() == rejectedMsg:
            TextOutputDispatcher.writeScript(answer.getData()[1])
        elif answer.getID() == self.descriptionMsg:
            if question.getID() == self.kickMsg:
                self.__doCallWhenNameIsAvailable(TeamMessageHandler.TEAMMESSAGE_YOUKICKED, question.getData()[0])
            self.teamDescriptionHandler(*answer.getData())
        else:
            logging.error('got an answer with an unexpected id: %s', answer.getID())
        return

    def __doCallWhenNameIsAvailable(self, id, objectID):
        playerName = getPlayerName(objectID)
        if playerName:
            self.__doCall(id, objectID)
        else:
            self.delayedMessages.append((id, objectID))
        return

    def __doCall(self, id, objectID):
        playerName = getPlayerName(objectID)
        if not playerName:
            logging.error('TeamMessageHandler: empty playername! (for id %d)', objectID)
        if id == TeamMessageHandler.TEAMMESSAGE_YOUKICKED:
            self.youKicked(playerName)
        elif id == TeamMessageHandler.TEAMMESSAGE_STARTEDTEAM:
            self.startedTeam(playerName)
        elif id == TeamMessageHandler.TEAMMESSAGE_JOINEDTEAM:
            self.joinedTeam(playerName)
        elif id == TeamMessageHandler.TEAMMESSAGE_LEFTTEAM:
            self.leftTeam(playerName)
        return

    @handle('playerStatsChanged')
    def handleCharacterUpdate(self, character):
        i = 0
        while i < len(self.delayedMessages):
            if self.delayedMessages[i][1] == character.getObjectID():
                self.__doCall(*self.delayedMessages[i])
                del self.delayedMessages[i]
            else:
                i += 1

        return


# return  # was bare module-level return

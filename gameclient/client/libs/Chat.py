# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\Chat.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from direct.gui.DirectGui import *
from proto.framework.Configurable import Configurable
from proto.framework.Service import Service, Command, handle
from proto.framework.Singleton import Singleton
from proto.framework.TextCatalog import TextCatalog
from proto.framework.utilities import utf8Lower, utf8Capitalize
from proto.engine.Font import Font
from proto.engine.SoundSource import SoundSource
from proto.framework.utilities import utf8Capitalize, toUnicode
from client.libs.network.ProtocolDatatypes import String, Byte
from client.libs.network.Protocol import globalChatMsg, rejectedMsg, systemChatMsg, whisperChatMsg, groupChatMsg, gangChatMsg, addedToFriendsListMsg
from client.libs.network.Protocol import chatNotificationMsg, groupChatNotificationMsg, whisperChatNotifiactionMsg, gangChatNotificationMsg
from client.libs.network.Protocol import CT_Say, CT_Yell, CS_ServerWarning
from client.libs.network.NetworkConnection import NC_CHATSERVER
from client.libs.network.Message import MessageOut, MessageOutUsingConnection
from client.libs.network.Handler import Handler
from client.libs.network.MessageDispatcher import MessageDispatcher
from client.libs.EmoteSystem import EmoteSystem
from client.libs.PlayerCharacterBase import PlayerCharacterBase
from client.libs.gui.gamegui.GameGUI import GameGUI
from client.libs.TextOutputDispatcher import TextOutputDispatcher
from client.libs.Money import Money
from client.libs.gui.dialogs.ChatDialog import ChatDialog
from client.libs.gui.gamegui.TutorialChat import TutorialChat
from client.libs.PlayerCharacterRegistry import getPlayer, getOwnPlayer, getOwnPlayerID
from client.libs.TutorialLogic import isTutorialEnabled
from client.libs.debugUtilities import appEvent
import client.libs.globalObjects as globalObjects

class Chat(Configurable, Singleton, Service, SoundSource):

    @staticmethod
    def writeSystem(txt):
        Chat.writeSayChannelInformation(txt)
        return

    @staticmethod
    def writeSayChannelInformation(txt):
        chat = Chat.getSingleton()
        if chat:
            if chat.chatDialog:
                chat.chatDialog.outputMessage(ChatDialog.CHANNEL_CHAT, ChatDialog.MSG_TYPE_SAY_INFORMATION, txt, False, False)
        return

    @staticmethod
    def writeSayChannelWarning(txt):
        chat = Chat.getSingleton()
        if chat:
            if chat.chatDialog:
                chat.chatDialog.outputMessage(ChatDialog.CHANNEL_CHAT, ChatDialog.MSG_TYPE_SAY_WARNING, txt, False, False)
        return

    @staticmethod
    def writeSayChannelTutorial(txt):
        chat = Chat.getSingleton()
        if chat:
            if chat.chatDialog:
                chat.chatDialog.outputMessage(ChatDialog.CHANNEL_CHAT, ChatDialog.MSG_TYPE_SAY_TUTORIAL, txt, False, False)
        return

    @staticmethod
    def writeWhisperChannel(txt):
        chat = Chat.getSingleton()
        if chat:
            if chat.chatDialog:
                chat.chatDialog.outputMessage(ChatDialog.CHANNEL_CHAT, ChatDialog.MSG_TYPE_WHISPER, txt, False, False)
        return

    def __init__(self, configPath):
        self.chatDialog = None
        self.__chatDialogConfigPath = 'data/config/dialogs/chatDialog.ini'
        self.__maxMessageLength = 120
        Configurable.__init__(self, configPath)
        self.initialize()
        Singleton.__init__(self)
        self.ownCharacter = None
        self.ownName = u''
        self.chatDialog = ChatDialog(self.__chatDialogConfigPath, self.__maxMessageLength, self)
        self.tutorialChat = TutorialChat('data/config/dialogs/tutorialChat.ini')
        Service.__init__(self, 'Chat')
        self.updateTutorialVisibility(isTutorialEnabled())
        self.activate()
        return

    def destroy(self):
        Service.destroy(self)
        self.chatDialog.destroy()
        self.tutorialChat.destroy()
        self.ownCharacter = None
        self.chatDialog = None
        self.tutorialChat = None
        return

    @handle('updateTutorialStatus')
    def updateTutorialVisibility(self, isTutorialEnabled):
        if isTutorialEnabled:
            self.tutorialChat.unstash()
            self.chatDialog.stash()
            if self.hasCommand('focus off'):
                self.removeCommand('focus off')
            if self.hasCommand('focus on'):
                self.removeCommand('focus on')
        else:
            self.tutorialChat.stash()
            self.chatDialog.unstash()
            if not self.hasCommand('focus off'):
                self.addCommand(Command('focus off', self.setFocus, False))
            if not self.hasCommand('focus on'):
                self.addCommand(Command('focus on', self.setFocus, True))
        return

    @handle('left-group')
    def playerLeftGroup(self):
        if self.chatDialog:
            self.chatDialog.enableGroupChat(False)
        return

    @handle('join-group')
    def playerJoinGroup(self):
        if self.chatDialog:
            self.chatDialog.enableGroupChat(True)
        return

    @handle('left-gang')
    def playerLeftGang(self):
        if self.chatDialog:
            self.chatDialog.enableGangChat(False)
        return

    @handle('join-gang')
    def playerJoinGang(self):
        if self.chatDialog:
            self.chatDialog.enableGangChat(True)
        return

    @handle('start-chat')
    def startChat(self, playerCharacter):
        if playerCharacter:
            self.chatDialog.addPlayerToWhisperList(playerCharacter.getObjectID(), playerCharacter.getName())
        self.chatDialog.setFocus(ChatDialog.CHANNEL_CHAT)
        return

    @handle('start-whisper')
    def startWhisper(self, playerCharacter):
        self.chatDialog.chatDropDownOptionSelectHandler(2, None)
        if self.chatDialog.chatDropDown:
            self.chatDialog.chatDropDown.optionButtonClickHandler(2)
        self.startChat(playerCharacter)
        return

    @handle('startLoading')
    def hideTooltips(self):
        self.chatDialog.hideTooltips()
        return

    def setFocus(self, focus):
        if focus:
            self.chatDialog.setFocus(self.chatDialog.getActiveChannelIndex())
        else:
            self.chatDialog.removeFocus()
        return

    def setup(self, messageDispatcher, ownName=u'', ownCharacter=None):
        messageDispatcher.registerHandler(chatNotificationMsg, Handler(self.chatNotification))
        messageDispatcher.registerHandler(systemChatMsg, Handler(self.systemChatNotification))
        messageDispatcher.registerHandler(groupChatNotificationMsg, Handler(self.groupChatNotificationHandler))
        messageDispatcher.registerHandler(gangChatNotificationMsg, Handler(self.gangChatNotificationHandler))
        messageDispatcher.registerHandler(whisperChatNotifiactionMsg, Handler(self.whisperChatNotifiactionHandler))
        messageDispatcher.registerHandler(addedToFriendsListMsg, Handler(self.addedToFriendsListHandler))
        m = MessageDispatcher()
        messageDispatcher.next = m
        m.registerHandler(rejectedMsg, Handler(self.rejectedNotification))
        self.ownName = ownName
        self.ownCharacter = ownCharacter
        return

    def rejectedNotification(self, serialReferenced, stringID, string):
        msg = TextCatalog.getScript(stringID)
        logging.debug('Server rejection: %s', msg)
        TextOutputDispatcher.writeScript(stringID)
        appEvent('reject: %s', msg)
        return

    def interpreteMessage(self, pc, toPc, message, chatType=None, whisperPartnerName=None):
        emoteSystem = EmoteSystem.getSingleton()
        if emoteSystem:
            (messageToPrint, shouldAppendName) = emoteSystem.playEmoteFromText(pc, toPc, message)
        else:
            logging.error('Chat.interpreteMessage emoteSystem not initialized yet')
            messageToPrint = message
            shouldAppendName = True
        if pc and messageToPrint:
            if chatType == CT_Say or chatType == CT_Yell:
                messenger.send('createChatBubble', [pc, messageToPrint, chatType])
            if shouldAppendName:
                if whisperPartnerName:
                    messageToPrint = self.addSenderAndConvertToUtf8(TextCatalog.getClienttext('chatDialogWhisperPrefix', name=toUnicode(whisperPartnerName), decodeStringEscape=True), messageToPrint)
                else:
                    messageToPrint = self.addSenderAndConvertToUtf8(toUnicode(pc.getName()), messageToPrint)
        return messageToPrint

    def addSenderAndConvertToUtf8(self, playerName, msgText):
        returnText = None
        if msgText:
            try:
                returnText = u'%s: %s' % (playerName, msgText)
            except UnicodeDecodeError:
                logging.warning('chat.addSenderAndConvertToUtf8: could not encode chat message to UTF-8. Offending string: %r', msgText)

        return returnText

    def chatNotification(self, objectID, chatType, chatString, toObjectID=None):
        if type(chatString) == String:
            pc = getPlayer(objectID)
            toPc = None
            if toObjectID:
                toPc = getPlayer(toObjectID)
            lines = chatString.value.split(u'\n')
            for currentLine in lines:
                messageToPrint = self.interpreteMessage(pc, toPc, currentLine, chatType)
                if pc and messageToPrint:
                    if isTutorialEnabled():
                        self.tutorialChat.display(pc, messageToPrint)
                    elif chatType == CT_Say:
                        if pc.getCharacterClass() == 'npc':
                            self.chatDialog.outputMessage(ChatDialog.CHANNEL_CHAT, ChatDialog.MSG_TYPE_SAY_NPC, messageToPrint, False, False)
                        else:
                            self.chatDialog.outputMessage(ChatDialog.CHANNEL_CHAT, ChatDialog.MSG_TYPE_SAY, messageToPrint, False, False)
                    elif chatType == CT_Yell:
                        self.chatDialog.outputMessage(ChatDialog.CHANNEL_CHAT, ChatDialog.MSG_TYPE_YELL, messageToPrint, False, False)

        return

    def systemChatNotification(self, source, stringID, stringParameters):
        self.playSound(str(stringID))
        if source < 0:
            if source == CS_ServerWarning:
                parameterDict = self.__prepareSystemChatParameters(stringParameters)
                TextOutputDispatcher.writeScript(stringID, **parameterDict)
        else:
            gameObject = getPlayer(source)
            if not gameObject:
                if globalObjects.sectorRegistry:
                    gameObject = globalObjects.sectorRegistry.getCurrentSectorObject(source)
            if gameObject:
                parameterDict = self.prepareStringParameters(stringParameters, gameObject)
                if isinstance(gameObject, PlayerCharacterBase) and gameObject.getCharacterClass() == 'npc':
                    msg = TextCatalog.getScript(stringID, decodeStringEscape=True, **parameterDict)
                    self.chatNotification(source, CT_Say, String(msg), getOwnPlayerID())
                else:
                    TextOutputDispatcher.writeScript(stringID, **parameterDict)
            else:
                logging.warning('Chat.systemChatNotification: message recieved with an unknown player objectID. ObjectID: %s', source)
        return

    def __prepareSystemChatParameters(self, stringParameters):
        retDict = self.parseListToDict(stringParameters)
        self.__prepareSystemChatTimeParameters(retDict)
        return retDict

    def __prepareSystemChatTimeParameters(self, retDict):
        for key in ['minutes', 'seconds']:
            if key in retDict:
                value = retDict[key]
                valueAsString = '%02d' % value
                retDict[key] = valueAsString

        return

    def __getPlayersName(self, objectID, playerName):
        pc = getPlayer(objectID)
        name = ''
        if pc:
            name = pc.getName()
        if not name:
            name = utf8Capitalize(playerName)
        return name

    def groupChatNotificationHandler(self, objectID, playerName, chatString):
        lines = chatString.value.split(u'\n')
        name = toUnicode(self.__getPlayersName(objectID, playerName.value))
        self.playSound('group')
        for currentLine in lines:
            messageToPrint = self.addSenderAndConvertToUtf8(name, currentLine)
            self.chatDialog.outputMessage(ChatDialog.CHANNEL_CHAT, ChatDialog.MSG_TYPE_GROUP, messageToPrint, False, False)

        return

    def gangChatNotificationHandler(self, objectID, playerName, chatString):
        lines = chatString.value.split(u'\n')
        name = toUnicode(self.__getPlayersName(objectID, playerName.value))
        self.playSound('gang')
        for currentLine in lines:
            messageToPrint = self.addSenderAndConvertToUtf8(name, currentLine)
            self.chatDialog.outputMessage(ChatDialog.CHANNEL_CHAT, ChatDialog.MSG_TYPE_GANG, messageToPrint, False, False)

        return

    def whisperChatNotifiactionHandler(self, objectID, playerName, chatString):
        lines = chatString.value.split(u'\n')
        name = toUnicode(self.__getPlayersName(objectID, playerName.value))
        self.chatDialog.addPlayerToWhisperList(objectID, name)
        self.playSound('whisper')
        for currentLine in lines:
            messageToPrint = self.addSenderAndConvertToUtf8(name, currentLine)
            self.chatDialog.outputMessage(ChatDialog.CHANNEL_CHAT, ChatDialog.MSG_TYPE_WHISPER, messageToPrint, False, False)

        return

    def addedToFriendsListHandler(self, playerName):
        self.writeSayChannelInformation(TextCatalog.getClienttext('addedToFriendsList', name=playerName.utf8Str.title()))
        return

    def prepareStringParameters(self, stringParameters, pc):
        tmpDict = self.parseListToDict(stringParameters)
        retDict = {}
        for (key, value) in list(tmpDict.items()):
            retDict[key] = TextCatalog.getItem(value)

        retDict['name'] = pc.getName()
        retDict['digits'] = tmpDict.get('digits', 0)
        retDict['minutes'] = tmpDict.get('minutes', 0)
        retDict['seconds'] = tmpDict.get('seconds', 0)
        (dollars, cents) = Money.calcDollarsCents(tmpDict.get('money', 0))
        retDict['money'] = TextCatalog.getClienttext('moneyDisplayText', dollars=dollars, cents=cents, coins=Money.getCoins(), decodeStringEscape=True)
        return retDict

    def parseListToDict(self, listValues):
        dict = {}
        for (key, value) in listValues:
            dict[key.utf8Str] = value

        return dict

    def sendGlobalChatMsg(self, chatType, chatString):
        messageToPrint = chatString
        if self.ownCharacter:
            toPc = None
            gui = GameGUI.getSingleton()
            if gui:
                toPc = gui.getOtherSelectedPlayer()
            messageToPrint = self.interpreteMessage(self.ownCharacter, toPc, chatString, chatType)
        if messageToPrint:
            MessageOut(globalChatMsg, Byte(chatType), String(chatString, self.__maxMessageLength))
        return messageToPrint

    def say(self, text):
        text = self.sendGlobalChatMsg(CT_Say, text)
        self.chatDialog.outputMessage(ChatDialog.CHANNEL_CHAT, ChatDialog.MSG_TYPE_SAY, text, True, False)
        return

    def sayNPC(self, text):
        text = self.sendGlobalChatMsg(CT_Say, text)
        self.chatDialog.outputMessage(ChatDialog.CHANNEL_CHAT, ChatDialog.MSG_TYPE_SAY_NPC, text, True, True)
        return

    def yell(self, text):
        text = self.sendGlobalChatMsg(CT_Yell, text)
        self.chatDialog.outputMessage(ChatDialog.CHANNEL_CHAT, ChatDialog.MSG_TYPE_YELL, text, True, False)
        return

    def groupTalk(self, chatString):
        MessageOutUsingConnection(NC_CHATSERVER, groupChatMsg, String(chatString, self.__maxMessageLength))
        messageToPrint = self.interpreteMessage(self.ownCharacter, None, chatString)
        if messageToPrint:
            self.chatDialog.outputMessage(ChatDialog.CHANNEL_CHAT, ChatDialog.MSG_TYPE_GROUP, messageToPrint, True, False)
        return

    def gangTalk(self, chatString):
        MessageOutUsingConnection(NC_CHATSERVER, gangChatMsg, String(chatString, self.__maxMessageLength))
        messageToPrint = self.interpreteMessage(self.ownCharacter, None, chatString)
        if messageToPrint:
            self.chatDialog.outputMessage(ChatDialog.CHANNEL_CHAT, ChatDialog.MSG_TYPE_GANG, messageToPrint, True, False)
        return

    def whisper(self, chatString, toPlayerID, toPlayerName):
        MessageOutUsingConnection(NC_CHATSERVER, whisperChatMsg, toPlayerID, String(utf8Lower(toPlayerName)), String(chatString, self.__maxMessageLength))
        messageToPrint = self.interpreteMessage(self.ownCharacter, None, chatString, None, toPlayerName)
        if messageToPrint:
            self.chatDialog.outputMessage(ChatDialog.CHANNEL_CHAT, ChatDialog.MSG_TYPE_WHISPER, messageToPrint, True, False)
        return

    def setChatDialogConfigPath(self, value):
        self.__chatDialogConfigPath = value
        return

    def setMaxMessageLength(self, value):
        self.__maxMessageLength = value
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\ChatDialog.pyo
# Compiled at: 2009-12-01 03:22:27
import logging
from panda3d.core import Vec4, Vec3
from direct.interval.FunctionInterval import Func
from direct.interval.MetaInterval import Sequence
from direct.interval.MetaInterval import Parallel
from proto.framework.TextCatalog import TextCatalog
from proto.framework.Configurable import Configurable
from proto.framework.utilities import utf8Capitalize, toUnicode
from proto.framework.ServiceManager import ServiceManager
from proto.engine.SoundSource import SoundSource
from client.libs.gui.gamegui.TooltipFactory import TooltipFactory
from client.libs.network.ProtocolDatatypes import ObjectID
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName
from client.libs.gui.GuiBuilder import GuiBuilder
import client.libs.globalObjects as globalObjects

class _elementUpdater:

    def __init__(self, holder, baseName, hasInput=True):
        self.mainWindow = holder.getElementByName(baseName + 'MainWindow')
        self.history = holder.getElementByName(baseName + 'History')
        self.scrollWindow = holder.getElementByName(baseName + 'ScrollWindow')
        self.scrollGroup = holder.getElementByName(baseName + 'ScrollGroup')
        self.tab = holder.getElementByName(baseName + 'Tab')
        if hasInput:
            self.inputField = holder.getElementByName(baseName + 'InputField')
            self.inputGroup = holder.getElementByName(baseName + 'InputGroup')
        else:
            self.inputField = None
            self.inputGroup = None
        if self.scrollWindow and self.inputGroup:
            root = self.scrollWindow.windowRoot
            root.update()
            if root and len(root.elements):
                hg = root.elements[-1]
                buttonHg = hg.elements[0]
                hg.elements.insert(0, self.inputGroup)
                hg.update()
                root.update()
            self.scrollWindow.update(scrollToBottom=True)
        self.flashInterval = None
        return

    def update(self, text, color=None, resetInput=True, activate=True):
        if self.history and self.scrollWindow and self.scrollGroup:
            if text:
                self.history.appendText(text, color)
            self.scrollGroup.update()
            self.scrollWindow.scrolledFrame.updateCanvasSize(self.history.getDimensions())
            self.scrollWindow.update(scrollToBottom=True)
            if self.inputField and resetInput:
                self.inputField.enterText('')
                if activate:
                    self.inputField['focus'] = True
        return

    def correctForFade(self, relativePos, scale):
        frame = self.getFadeintervalParent()
        frame.setPos(frame.getPos() + relativePos)
        frame.setScale(scale)
        return

    def getFadeintervalParent(self):
        return self.mainWindow.frame

    def setFocus(self, val):
        if self.inputField:
            self.inputField['focus'] = val
        return

    def destroy(self):
        if self.flashInterval:
            self.flashInterval.finish()
            self.flashInterval = None
        return

    def __finishFlashInterval(self):
        self.flashInterval = None
        return

    def playFlashInterval(self, intervalMaker):
        if self.flashInterval:
            self.flashInterval.finish()
            self.flashInterval = None
        self.flashInterval = Sequence(intervalMaker.interval(self.tab), Func(self.__finishFlashInterval))
        self.flashInterval.start()
        return

    def hideTooltip(self):
        if self.tab is not None:
            self.tab.hideTooltip()
        return


class ChatDialog(GuiBuilder, Configurable, SoundSource):
    CHANNEL_CHAT = 0
    MSG_TYPE_SYSTEM = 0
    MSG_TYPE_SYSTEM_GAME = 1
    MSG_TYPE_SYSTEM_IMPORTANT = 2
    MSG_TYPE_SYSTEM_CRITICAL = 3
    MSG_TYPE_SAY = 4
    MSG_TYPE_SAY_NPC = 5
    MSG_TYPE_YELL = 6
    MSG_TYPE_GROUP = 7
    MSG_TYPE_GANG = 8
    MSG_TYPE_WHISPER = 9
    MSG_TYPE_TRADE = 10
    MSG_TYPE_SAY_INFORMATION = 11
    MSG_TYPE_SAY_WARNING = 12
    MSG_TYPE_SAY_TUTORIAL = 13

    def __init__(self, configPath, maxMessageLength, holder):
        self.__dialogConfigPath = 'data/config/dialogs/chat_layout.ini'
        self.__chatMsgColors = {}
        self.__flashAnims = {}
        self.__defaultMsgColors = Vec4(0, 0, 0, 1)
        self.__firstTime = True
        GuiBuilder.__init__(self)
        self.__fadeOutAnimationIntervalMaker = None
        self.__fadeInAnimationIntervalMaker = None
        self.__fadeHeightCorrection = 150
        self.__chatWindowHeight = 150
        self.__chatWindowWidth = 300
        self.__systemChatWindowHeight = 180
        self.__startAsFadedIn = True
        self.__allowFadingOut = False
        self.__maxWhisperNames = 5
        Configurable.__init__(self, configPath)
        self.initialize()
        globalObjects.getLayout2D().setParameters(8, 50)
        constants = {}
        constants['$chatWindowSize'] = (self.__chatWindowWidth, self.__chatWindowHeight)
        constants['$spacerDimensions'] = Vec3(0, 0, self.__chatWindowHeight)
        constants['$chatSystemWindowSize'] = (self.__chatWindowWidth, self.__systemChatWindowHeight)
        constants['$maxMessageLength'] = maxMessageLength
        self.buildGuiElements(self.__dialogConfigPath, constants)
        self.chat = holder
        self.__chatChannelIndex = None
        self.__whisperIndex = None
        self.__whisperList = []
        self.chatDropDown = None
        self.whisperDropDown = None
        self.chatChannels = {}
        self.suppressNextFocusOn = False
        self.fadeInterval = None
        self.tabGroup = self.getElementByName('tabGroup')
        self.processTabClicks = False
        if self.tabGroup:
            for (channel, prefix, hasInput) in [(ChatDialog.CHANNEL_CHAT, 'chat', True)]:
                self.tabGroup.tabSelected(channel)
                self.chatChannels[channel] = _elementUpdater(self, prefix, hasInput)

            self.tabGroup.tabSelected(ChatDialog.CHANNEL_CHAT)
            if self.__fadeOutAnimationIntervalMaker:
                self.__fadeOutAnimationIntervalMaker.relativeEndPos = Vec3(0, 0, self.__fadeHeightCorrection)
            if self.__fadeInAnimationIntervalMaker:
                self.__fadeInAnimationIntervalMaker.relativeEndPos = Vec3(0, 0, -self.__fadeHeightCorrection)
            self.chatDropDown = self.getElementByName('chatDropDown')
            self.whisperDropDown = self.getElementByName('whisperDropDown')
        self.processTabClicks = True
        if self.__startAsFadedIn:
            self.isFadedIn = True
        else:
            for channel in self.getChannelList():
                if channel in list(self.chatChannels.keys()):
                    self.chatChannels[channel].correctForFade(self.__fadeOutAnimationIntervalMaker.relativeEndPos, self.__fadeOutAnimationIntervalMaker.endScale)
                    self.chatChannels[channel].mainWindow.hide()

            self.isFadedIn = False
            if self.tabGroup:
                self.tabGroup.getSelectedTab().setInactiveGeom()
        self.chatDropDownOptionSelectHandler(0, None)
        self.emoteDropDown = self.getElementByName('emoteDropDown')
        self.chatInputField = self.getElementByName('chatInputField')
        return

    def getChannelList(self):
        return [ChatDialog.CHANNEL_CHAT]

    def destroy(self):
        if self.fadeInterval:
            self.fadeInterval.finish()
        for channel in self.getChannelList():
            self.chatChannels[channel].destroy()

        GuiBuilder.destroy(self)
        self.removeAllSounds()
        self.chatInputField = None
        self.emoteDropDown = None
        self.whisperDropDown = None
        self.chatDropDown = None
        self.tabGroup = None
        return

    def enableGroupChat(self, enable):
        self.__enableChatDropDownIndex(enable, 3)
        return

    def enableGangChat(self, enable):
        self.__enableChatDropDownIndex(enable, 4)
        return

    def __enableChatDropDownIndex(self, enable, index):
        if self.chatDropDown:
            if index < len(self.chatDropDown.option_hg.elements) and enable:
                self.chatDropDown.option_hg.elements[index].enable()
            elif self.__chatChannelIndex == index:
                self.chatDropDown.optionButtonClickHandler(0)
            self.chatDropDown.option_hg.elements[index].disable()
        return

    def getActiveChannelIndex(self):
        ret = None
        if self.tabGroup:
            ret = self.tabGroup.getTabSelectedIndex()
        return ret

    def setFocus(self, channel):
        if not self.suppressNextFocusOn:
            if self.tabGroup:
                if channel in self.getChannelList():
                    activeChannel = self.getActiveChannelIndex()
                    if activeChannel != channel:
                        self.tabGroup.tabSelected(channel)
                if not self.isFadedIn:
                    self.doFade(True)
                channel = self.chatChannels.get(self.getActiveChannelIndex(), None)
                if channel:
                    channel.setFocus(True)
        self.suppressNextFocusOn = False
        return

    def doFade(self, fadeIn):
        if self.fadeInterval:
            self.fadeInterval.finish()
        self.isFadedIn = fadeIn
        intervals = []
        for channel in self.getChannelList():
            parent = self.chatChannels[channel].getFadeintervalParent()
            if fadeIn:
                intervals.append(self.__fadeInAnimationIntervalMaker.interval(parent))
            else:
                intervals.append(self.__fadeOutAnimationIntervalMaker.interval(parent))

        if fadeIn:
            self.tabGroup.getSelectedTab().setActiveGeom()
        self.fadeInterval = Sequence(Parallel(*intervals), Func(self.__finishFadeInterval))
        self.fadeInterval.start()
        if fadeIn:
            self.playSound('openChat')
        else:
            self.playSound('closeChat')
        return

    def __finishFadeInterval(self):
        if not self.isFadedIn:
            self.tabGroup.getSelectedTab().setInactiveGeom()
            for channel in self.getChannelList():
                self.chatChannels[channel].mainWindow.hide()

        self.fadeInterval = None
        return

    def outputMessage(self, channelType, msgType, text, resetInput=True, activate=True):
        channel = self.chatChannels.get(channelType, None)
        if channel and text:
            color = self.__chatMsgColors.get(msgType, self.__defaultMsgColors)
            channel.update(text, color, resetInput, activate)
            if activate:
                if self.__firstTime and channel == ChatDialog.CHANNEL_CHAT:
                    if not self.isFadedIn:
                        self.doFade(True)
                    self.__firstTime = False
                flashAnim = self.__flashAnims.get(msgType, None)
                if flashAnim:
                    channel.playFlashInterval(flashAnim)
        return

    def addPlayerToWhisperList(self, objectID, playerName):
        index = 0
        found = False
        isTyping = self.__chatChannelIndex == 2 and self.chatInputField.hasFocus()
        if self.__whisperIndex is not None:
            oldSelection = self.__whisperList[self.__whisperIndex]
        else:
            oldSelection = None
        playerName = utf8Capitalize(playerName)
        while index < len(self.__whisperList) and not found:
            found = self.__whisperList[index][0] == objectID and objectID != 0 or self.__whisperList[index][1] == playerName
            if not found:
                index = index + 1

        if found:
            del self.__whisperList[index]
        elif len(self.__whisperList) == self.__maxWhisperNames:
            self.__whisperList.pop(0)
        self.__whisperList.append((objectID, playerName))
        if isTyping and index != self.__whisperIndex and oldSelection is not None:
            self.__whisperList.append(oldSelection)
            if self.__whisperIndex == 0:
                self.__whisperList.pop(0)
            else:
                del self.__whisperList[self.__whisperIndex - 1]
        self.__whisperIndex = len(self.__whisperList) - 1
        if self.whisperDropDown:
            options = [id for (id, name) in self.__whisperList]
            supressSelection = self.whisperDropDown.hasFocus() or isTyping
            self.whisperDropDown.setOptions(options, False, len(options) - 1, supressSelection=supressSelection)
            self.whisperDropDown.hideOptions()
            if not supressSelection:
                self.whisperDropDown.setFocus(False)
        return

    def clearWhisperName(self):
        if self.whisperDropDown:
            self.whisperDropDown.setText('')
        self.__whisperIndex = None
        return

    def removeFocus(self):
        for channel in self.getChannelList():
            self.chatChannels[channel].setFocus(False)

        return

    def hideTooltips(self):
        if self.emoteDropDown:
            self.emoteDropDown.hideTooltip()
            for channel in self.getChannelList():
                self.chatChannels[channel].hideTooltip()

        return

    def chatInputFieldTextFocusInHandler(self):
        self.chatDropDown.hideOptions()
        self.whisperDropDown.hideOptions()
        return

    def chatInputFieldTextEnteredHandler(self, text):
        self.chatDropDown.hideOptions()
        self.whisperDropDown.hideOptions()
        if self.__chatChannelIndex is not None:
            if text:
                if not self.__hasChattedToSocialNetwork(text):
                    self.__chatToChannel(text)
            self.removeFocus()
            self.suppressNextFocusOn = True
        return

    def __hasChattedToSocialNetwork(self, text):
        if self.__hasSentSocialNetworkMessage(text, '/tweet ', 'announceTwitterMessage'):
            return True
        if self.__hasSentSocialNetworkMessage(text, '/wall ', 'announceFacebookMessage'):
            return True
        return False

    def __hasSentSocialNetworkMessage(self, text, delimiter, event):
        if text.startswith(delimiter):
            message = text.split(delimiter, 1)[1]
            messenger.send(event, [message])
            return True
        return False

    def __chatToChannel(self, text):
        func = {0: (self.chat.say), 1: (self.chat.yell), 
           2: (self.__whisper), 
           3: (self.chat.groupTalk), 
           4: (self.chat.gangTalk)}.get(self.__chatChannelIndex, None)
        if func:
            func(text)
        return

    def __startChooseWhisperName(self):
        if self.whisperDropDown:
            self.whisperDropDown.showOptions()
            self.whisperDropDown.setFocus(True)
        return

    def __whisper(self, text):
        if self.__whisperIndex is None:
            self.__startChooseWhisperName()
        else:
            self.chat.whisper(text, self.__whisperList[self.__whisperIndex][0], self.__whisperList[self.__whisperIndex][1])
            self.addPlayerToWhisperList(*self.__whisperList[self.__whisperIndex])
        return

    def chatDropDownOptionSelectHandler(self, optIndex, element):
        self.__chatChannelIndex = optIndex
        if optIndex != 2:
            if self.whisperDropDown:
                self.whisperDropDown.hideOptions()
            self.clearWhisperName()
        elif self.__whisperIndex is None:
            self.__startChooseWhisperName()
        else:
            channel = self.chatChannels.get(self.getActiveChannelIndex(), None)
            if channel:
                if self.whisperDropDown:
                    self.whisperDropDown.hideOptions()
                channel.setFocus(True)
        return

    def whisperDropDownOptionSelectHandler(self, optIndex, element):
        if optIndex is None:
            playerName = self.whisperDropDown.getSelectedText().strip()
            if len(playerName) > 0:
                self.addPlayerToWhisperList(ObjectID(0), playerName)
        else:
            self.__whisperIndex = optIndex
        if self.chatDropDown:
            self.chatDropDown.optionButtonClickHandler(2)
        return

    def whisperDropDownInputFocusOutHandler(self, text):
        text = text.strip()
        if type(text) == type(u''):
            text = utf8Capitalize(text)
        if len(text) > 0:
            self.addPlayerToWhisperList(ObjectID(0), text)
        return

    def tradeInputFieldTextEnteredHandler(self, text):
        self.chat.trade(text)
        return

    def tabGroupClickHandler(self, oldIndex, newIndex):
        return

    def emoteDropDownOptionSelectHandler(self, optIndex, element):
        msgText = element.textID
        emotePrefix = 'chatDialogEmote'
        if msgText.startswith(emotePrefix):
            emote = '/' + msgText[len(emotePrefix):].lower()
            self.chat.say(emote)
        return

    def friendsListClickHandler(self):
        sm = ServiceManager.getSingleton()
        if sm:
            sm.dispatch('toggleFriendsList')
        return

    def setDialogConfigPath(self, value):
        self.__dialogConfigPath = value
        return

    def setMaxWhisperNames(self, value):
        self.__maxWhisperNames = value
        return

    def setChatWindowHeight(self, value):
        self.__chatWindowHeight = value
        return

    def setFadeHeightCorrection(self, value):
        self.__fadeHeightCorrection = value
        return

    def setSystemChatWindowHeight(self, value):
        self.__systemChatWindowHeight = value
        return

    def setChatWindowWidth(self, value):
        self.__chatWindowWidth = value
        return

    def setStartAsFadedIn(self, value):
        self.__startAsFadedIn = value
        return

    def setAllowFadingOut(self, value):
        self.__allowFadingOut = value
        return

    def setDefaultColor(self, value):
        self.__defaultMsgColors = value
        return

    def setSystemColor(self, value):
        self.__chatMsgColors[ChatDialog.MSG_TYPE_SYSTEM] = value
        return

    def setSystemGameColor(self, value):
        self.__chatMsgColors[ChatDialog.MSG_TYPE_SYSTEM_GAME] = value
        return

    def setSystemImportantColor(self, value):
        self.__chatMsgColors[ChatDialog.MSG_TYPE_SYSTEM_IMPORTANT] = value
        return

    def setSystemCriticalColor(self, value):
        self.__chatMsgColors[ChatDialog.MSG_TYPE_SYSTEM_CRITICAL] = value
        return

    def setWhisperColor(self, value):
        self.__chatMsgColors[ChatDialog.MSG_TYPE_WHISPER] = value
        return

    def setGroupColor(self, value):
        self.__chatMsgColors[ChatDialog.MSG_TYPE_GROUP] = value
        return

    def setSayColor(self, value):
        self.__chatMsgColors[ChatDialog.MSG_TYPE_SAY] = value
        return

    def setYellColor(self, value):
        self.__chatMsgColors[ChatDialog.MSG_TYPE_YELL] = value
        return

    def setGangColor(self, value):
        self.__chatMsgColors[ChatDialog.MSG_TYPE_GANG] = value
        return

    def setTradeColor(self, value):
        self.__chatMsgColors[ChatDialog.MSG_TYPE_TRADE] = value
        return

    def setSayInformationColor(self, value):
        self.__chatMsgColors[ChatDialog.MSG_TYPE_SAY_INFORMATION] = value
        return

    def setSayWarningColor(self, value):
        self.__chatMsgColors[ChatDialog.MSG_TYPE_SAY_WARNING] = value
        return

    def setSayTutorialColor(self, value):
        self.__chatMsgColors[ChatDialog.MSG_TYPE_SAY_TUTORIAL] = value
        return

    def loadFadeOutAnimationIntervalData(self, data):
        self.__fadeOutAnimationIntervalMaker = SimpleInterval(buildIntervalName(self, 'fadeOut'), data)
        return

    def loadFadeInAnimationIntervalData(self, data):
        self.__fadeInAnimationIntervalMaker = SimpleInterval(buildIntervalName(self, 'fadeIn'), data)
        return

    def loadFlashWhisperAnimationIntervalData(self, data):
        self.__flashAnims[ChatDialog.MSG_TYPE_WHISPER] = SimpleInterval(buildIntervalName(self, 'flashWhisper'), data)
        return

    def loadFlashPlayerAnimationIntervalData(self, data):
        self.__flashAnims[ChatDialog.MSG_TYPE_SAY] = SimpleInterval(buildIntervalName(self, 'flashPlayer'), data)
        return

    def loadFlashNPCAnimationIntervalData(self, data):
        self.__flashAnims[ChatDialog.MSG_TYPE_SAY_NPC] = SimpleInterval(buildIntervalName(self, 'flashNPC'), data)
        return

    def loadFlashYellAnimationIntervalData(self, data):
        self.__flashAnims[ChatDialog.MSG_TYPE_YELL] = SimpleInterval(buildIntervalName(self, 'flashYell'), data)
        return

    def loadFlashGroupAnimationIntervalData(self, data):
        self.__flashAnims[ChatDialog.MSG_TYPE_GROUP] = SimpleInterval(buildIntervalName(self, 'flashGroup'), data)
        return

    def loadFlashGangAnimationIntervalData(self, data):
        self.__flashAnims[ChatDialog.MSG_TYPE_GANG] = SimpleInterval(buildIntervalName(self, 'flashGang'), data)
        return

    def loadFlashTradeAnimationIntervalData(self, data):
        self.__flashAnims[ChatDialog.MSG_TYPE_TRADE] = SimpleInterval(buildIntervalName(self, 'flashTrade'), data)
        return

    def loadFlashSystemAnimationIntervalData(self, data):
        self.__flashAnims[ChatDialog.MSG_TYPE_SYSTEM] = SimpleInterval(buildIntervalName(self, 'flashSystem'), data)
        return

    def loadFlashSystemGameAnimationIntervalData(self, data):
        self.__flashAnims[ChatDialog.MSG_TYPE_SYSTEM_GAME] = SimpleInterval(buildIntervalName(self, 'flashSystemGame'), data)
        return

    def loadFlashSystemImportantAnimationIntervalData(self, data):
        self.__flashAnims[ChatDialog.MSG_TYPE_SYSTEM_IMPORTANT] = SimpleInterval(buildIntervalName(self, 'flashSystemImportant'), data)
        return

    def loadFlashSystemCriticalAnimationIntervalData(self, data):
        self.__flashAnims[ChatDialog.MSG_TYPE_SYSTEM_CRITICAL] = SimpleInterval(buildIntervalName(self, 'flashSystemCritical'), data)
        return


# return  # was bare module-level return

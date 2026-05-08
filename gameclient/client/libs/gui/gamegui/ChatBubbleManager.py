# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\ChatBubbleManager.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from math import floor
from panda3d.core import Point2, Vec3, Vec4
from direct.interval.IntervalGlobal import Func, Sequence, Wait, Parallel
from proto.framework.Singleton import Singleton
from proto.framework.Service import Service, handle
from proto.framework.Runnable import Runnable
from proto.framework.Configurable import Configurable
from proto.engine.Font import Font
from client.libs.gui.gamegui.FrameTemplateHorizontalDecoration import FrameTemplateHorizontalDecoration
from client.libs.gui.gamegui.TooltipFactory import TooltipFactory
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName, finishAllPendingIntervals
import client.libs.globalObjects as globalObjects

class ChatBubbleManager(Runnable, Service, Singleton, Configurable):

    def __init__(self, configPath):
        Singleton.__init__(self)
        Service.__init__(self, 'ChatBubbleManager')
        self.ttFactory = globalObjects.getTooltipFactory()
        Service.activate(self)
        self.setTextFont(None)
        self.setTextScaling(1)
        self.setWordWrap(None)
        self.setColorBorder(None)
        self.setColorText(None)
        self.setOldBubbleAlpha(1.0)
        self.setMinimumWait(0)
        self.setWaitForeachWhitespace(0)
        self.setArrowOffset(0)
        self.loadColorBordersData({})
        self.loadColorTextsData({})
        self.loadColorFillsData({})
        self.loadFadeOutIntervalData({})
        self.__posOffsets = {}
        self.__chatBubbles = {}
        self.__waitSequences = {}
        Configurable.__init__(self, configPath)
        self.initialize()
        Runnable.__init__(self, priority=12)
        Runnable.deactivate(self)
        return

    def destroy(self):
        Runnable.deactivate(self)
        self.deleteAllChatBubbles()
        Service.destroy(self)
        return

    def deactivate(self):
        Runnable.deactivate(self)
        Service.deactivate(self)
        return

    def activate(self):
        Runnable.activate(self)
        Service.activate(self)
        return

    @handle('createChatBubble')
    def createChatBubble(self, pc, text, chatType):
        if pc is not None and pc.isRendered():
            avatar = pc.getAvatar()
            if avatar:
                offset = avatar.billboardPosition
            else:
                offset = Vec3(0, 0, 0)
            self.createBubble(pc, offset, text, None, [], chatType)
        return

    def createBubble(self, obj, posOffset, text, message=None, messageArgs=[], type='default'):
        for olderBubble in list(self.__chatBubbles.values()):
            olderBubble.setAlphaScale(self.oldBubbleAlpha)

        colorFill = self.colorFills.get(str(type), Vec4(0, 0, 0, 1))
        colorBorder = self.colorBorders.get(str(type), Vec4(1, 1, 1, 1))
        colorText = self.colorTexts.get(str(type), Vec4(1, 1, 1, 1))
        chatBubble = self.ttFactory.createTextElement(text, colorFill, colorBorder, self.templateBorder, self.templateFill, colorText, self.textScaling, self.textFont, guiBin='gui-behind', label_text_wordwrap=self.wordWrap, frameTemplate_decorationOffset=self.arrowOffset)
        chatBubble.reparentTo(globalObjects.getTopLeft4by3())
        self.__deleteChatBubbleOfObj(obj)
        self.__chatBubbles[obj] = chatBubble
        self.__posOffsets[obj] = posOffset
        self.__updateChatBubblePos(obj, chatBubble)
        seq = Sequence(Wait(self.__calcWaitTime(text)), name=buildIntervalName(self, 'seq'))
        seq.append(Func(self.__startFadingOutBubble, chatBubble, message, messageArgs))
        seq.start()
        self.__waitSequences[obj] = seq
        if not Runnable.isActivated(self):
            Runnable.activate(self)
        return

    def immediatelyFadeOutBubble(self, obj):
        interval = self.__waitSequences.get(obj, None)
        if interval:
            interval.finish()
        return

    def __startFadingOutBubble(self, chatBubble, message, messageArgs):
        if chatBubble is not None and not chatBubble.isEmpty():
            fadeOutSeq = Sequence(self.fadeOutInterval.interval(chatBubble), Func(self.__deleteChatBubble, chatBubble), name=buildIntervalName(self, 'fadeOutSeq'))
            if message:
                fadeOutSeq.append(Func(messenger.send, message, messageArgs))
            fadeOutSeq.start()
        return

    def __calcWaitTime(self, text):
        return self.minimumWait + text.count(' ') * self.waitForeachWhitespace

    def tick(self, dt):
        destroyedObjects = []
        for (obj, chatBubble) in self.__chatBubbles.items():
            if obj.isEmpty():
                destroyedObjects.append(obj)
            else:
                self.__updateChatBubblePos(obj, chatBubble)

        for obj in destroyedObjects:
            self.__deleteChatBubbleOfObj(obj)

        return

    def __updateChatBubblePos(self, obj, chatBubble):
        if obj is not None:
            posOffset = self.__posOffsets.get(obj, Vec3(0, 0, 0))
            coord3d = base.cam.getRelativePoint(obj, posOffset)
            if coord3d[1] < 0:
                if not chatBubble.isStashed():
                    chatBubble.stash()
            elif chatBubble.isStashed():
                chatBubble.unstash()
            coord2d = Point2()
            base.camLens.project(coord3d, coord2d)
            objPos = globalObjects.getTopLeft4by3().getRelativePoint(render2d, Vec3(coord2d[0], 0, coord2d[1]))
            bubbleDim = chatBubble.getDimensions()
            objPos = Vec3(objPos[0] - bubbleDim[0] / 2.0, 0, objPos[2] - bubbleDim[2])
            chatBubble.setPos(self.ttFactory.calcTooltipPosition(None, chatBubble, TooltipFactory.Moving, objPos))
        return

    def __deleteChatBubble(self, chatBubbleToDelete):
        rememberWhatToDel = []
        for (obj, chatBubble) in self.__chatBubbles.items():
            if chatBubble == chatBubbleToDelete:
                rememberWhatToDel.append(obj)
                chatBubble.destroy()

        for obj in rememberWhatToDel:
            if obj in self.__chatBubbles:
                del self.__chatBubbles[obj]
            if obj in self.__posOffsets:
                del self.__posOffsets[obj]
            if obj in self.__waitSequences:
                del self.__waitSequences[obj]

        if not self.__chatBubbles and Runnable.isActivated(self):
            Runnable.deactivate(self)
        return

    def __deleteChatBubbleOfObj(self, objWhichBubbleToDelete):
        chatBubble = self.__chatBubbles.get(objWhichBubbleToDelete, None)
        if chatBubble:
            chatBubble.destroy()
            del self.__chatBubbles[objWhichBubbleToDelete]
            if objWhichBubbleToDelete in self.__posOffsets:
                del self.__posOffsets[objWhichBubbleToDelete]
            if objWhichBubbleToDelete in self.__waitSequences:
                del self.__waitSequences[objWhichBubbleToDelete]
        if not self.__chatBubbles and Runnable.isActivated(self):
            Runnable.deactivate(self)
        return

    def deleteAllChatBubbles(self):
        finishAllPendingIntervals(self)
        for (obj, chatBubble) in self.__chatBubbles.items():
            chatBubble.destroy()

        self.__chatBubbles = {}
        self.__posOffsets = {}
        self.__waitSequences = {}
        return

    @handle('startLoading')
    def handleStartLoading(self):
        self.deleteAllChatBubbles()
        return

    def setTemplateBorder(self, configPath):
        self.templateBorder = FrameTemplateHorizontalDecoration(configPath)
        return

    def setTemplateFill(self, configPath):
        self.templateFill = FrameTemplateHorizontalDecoration(configPath)
        return

    def setTextScaling(self, data):
        self.textScaling = data
        return

    def setTextFont(self, data):
        self.textFont = Font(data).getTextFont()
        return

    def setWordWrap(self, data):
        self.wordWrap = data
        return

    def setColorBorder(self, data):
        self.colorBorder = data
        return

    def setColorText(self, data):
        self.colorText = data
        return

    def setOldBubbleAlpha(self, data):
        self.oldBubbleAlpha = data
        return

    def setMinimumWait(self, minimumWait):
        self.minimumWait = minimumWait
        return

    def setWaitForeachWhitespace(self, waitForeachWhitespace):
        self.waitForeachWhitespace = waitForeachWhitespace
        return

    def setArrowOffset(self, data):
        self.arrowOffset = data
        return

    def loadColorBordersData(self, data):
        self.colorBorders = data
        return

    def loadColorTextsData(self, data):
        self.colorTexts = data
        return

    def loadColorFillsData(self, data):
        self.colorFills = data
        return

    def loadFadeOutIntervalData(self, data):
        self.fadeOutInterval = SimpleInterval(buildIntervalName(self, 'fadeOut'), data)
        return


# return  # was bare module-level return

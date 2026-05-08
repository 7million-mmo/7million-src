# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gameobjects\TutorialVisualization.pyo
# Compiled at: 2009-12-01 03:22:34
from panda3d.core import TransparencyAttrib, BitMask32, Vec4
from proto.framework.TextCatalog import TextCatalog
from proto.framework.pcast import cast
from proto.engine.AnimatedModel import AnimatedModel
from proto.engine.BlobShadow import BlobShadow
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName
from client.libs.gui.gamegui.ChatBubbleManager import ChatBubbleManager
from client.libs.gameobjects.GameObject import GameObject
from client.libs.PlayerCharacterFactory import PlayerCharacterFactory
from client.libs.TextOutputDispatcher import TextOutputDispatcher
from client.libs.Chat import Chat
import client.libs.globalObjects as globalObjects
from direct.interval.IntervalGlobal import Func, Sequence, Parallel

class TutorialVisualization(GameObject):

    def __init__(self, configPath):
        self.__geom = None
        self.tutorialObj = None
        self.wasCancelled = False
        self.__chatBubbleOffset = None
        self.__fadeInIntervalMakers = None
        self.__fadeOutIntervalMakers = None
        self.__noticeIntervalMakers = None
        self.__fadeInterval = None
        self.__noticeInterval = None
        GameObject.__init__(self, configPath)
        self.blobShadow = BlobShadow(render, 'data/textures/characters/charactershadow.png', scaleX=1.5, scaleY=1.5)
        self.blobShadow.hide()
        return

    def destroy(self):
        self.finishInterval()
        self.finishNoticeInterval()
        self.__geom = None
        self.tutorialObj = None
        self.wasCancelled = False
        self.__chatBubbleOffset = None
        self.__fadeInIntervalMakers = None
        self.__fadeOutIntervalMakers = None
        self.__noticeIntervalMakers = None
        self.__fadeInterval = None
        self.__noticeInterval = None
        if self.blobShadow is not None:
            self.blobShadow.removeNode()
        self.blobShadow = None
        return

    def activate(self, tutorialObj):
        self.wasCancelled = False
        self.tutorialObj = tutorialObj
        self.tutorialObj.setWasActivated(True)
        tutorialObjPos = tutorialObj.getPos()
        self.setPos(tutorialObjPos)
        tutorialObjPos.setZ(0.02)
        self.blobShadow.setPos(tutorialObjPos)
        self.doFadeIn()
        return

    def deactivate(self, tutorialObj=None):
        if tutorialObj == None:
            tutorialObj = self.tutorialObj
        if tutorialObj is not None:
            tutorialObj.setWasActivated(False)
        if tutorialObj == self.tutorialObj:
            self.doFadeOut()
        return

    def onMouseSelect(self):
        self.onMouseClick()
        return

    def onMouseClick(self):
        GameObject.onMouseClick(self)
        chatBubbleManager = ChatBubbleManager.getSingleton()
        if not self.tutorialObj.getWasClicked():
            self.tutorialObj.setWasClicked(True)
            text = TextCatalog.getTutorial(self.tutorialObj.getTextId(), decodeStringEscape=True)
            if chatBubbleManager:
                chatBubbleManager.createBubble(self.__geom, self.__chatBubbleOffset, text, 'tutorialSeen', [self.tutorialObj.getTextId()], 'tutorial')
            chat = Chat.getSingleton()
            if chat:
                chat.writeSayChannelTutorial('Tutorial: ' + text)
        elif chatBubbleManager:
            chatBubbleManager.immediatelyFadeOutBubble(self.__geom)
        self.wasCancelled = True
        return

    def __getCharacterNode(self):
        playerCharacterFactory = PlayerCharacterFactory.getSingleton()
        if playerCharacterFactory is not None:
            return playerCharacterFactory.getCharacterNode()
        return render

    def doFadeIn(self):
        self.finishInterval()
        if self.__geom:
            self.__geom.reparentTo(self)
            self.__geom.loop('idle')
            self.reparentTo(self.__getCharacterNode())
            self.setPickable(False)
            self.setCollideMask(BitMask32(0))
            self.setPickable(True)
            self.setCursorOnMouseOver('use')
            self.__geom.setTransparency(TransparencyAttrib.MAlpha)
            intervals = []
            self.blobShadow.show()
            if self.__fadeInIntervalMakers:
                for intervalMaker in self.__fadeInIntervalMakers:
                    intervals.append(Parallel(intervalMaker.interval(self.__geom), intervalMaker.interval(self.blobShadow)))

            intervals.append(Func(self.__fadeInFinish))
            self.__fadeInterval = Sequence(*intervals)
            self.__fadeInterval.start()
        return

    def doNotice(self):
        self.finishNoticeInterval()
        if self.__geom:
            intervals = []
            if self.__noticeIntervalMakers:
                for intervalMaker in self.__noticeIntervalMakers:
                    intervals.append(Sequence(intervalMaker.interval(self.__geom)))

            intervals.append(Func(self.__noticeFinish))
            self.__noticeInterval = Sequence(*intervals)
            self.__noticeInterval.start()
        return

    def doFadeOut(self):
        self.finishInterval()
        if self.__geom:
            chatBubbleManager = ChatBubbleManager.getSingleton()
            if chatBubbleManager:
                chatBubbleManager.immediatelyFadeOutBubble(self.__geom)
            self.__geom.setTransparency(TransparencyAttrib.MAlpha)
            intervals = []
            if self.__fadeOutIntervalMakers:
                for intervalMaker in self.__fadeOutIntervalMakers:
                    intervals.append(Parallel(intervalMaker.interval(self.__geom), intervalMaker.interval(self.blobShadow)))

            intervals.append(Func(self.__fadeOutFinish))
            self.__fadeInterval = Sequence(*intervals)
            self.__fadeInterval.start()
        return

    def __fadeInFinish(self):
        if self.tutorialObj.getAutoShow() == True:
            self.onMouseClick()
        elif self.__fadeInterval is not None:
            self.doNotice()
        self.__fadeInterval = None
        if self.__geom:
            self.__geom.setTransparency(TransparencyAttrib.MNone)
        return

    def __noticeFinish(self):
        self.__noticeInterval = None
        return

    def finishInterval(self):
        if self.__fadeInterval:
            interval = self.__fadeInterval
            self.__fadeInterval = None
            interval.finish()
        return

    def finishNoticeInterval(self):
        if self.__noticeInterval:
            interval = self.__noticeInterval
            self.__noticeInterval = None
            interval.finish()
        return

    def __fadeOutFinish(self):
        self.__fadeInterval = None
        if self.__geom:
            self.__geom.detachNode()
            self.__geom.stop()
            self.__geom.setTransparency(TransparencyAttrib.MNone)
            self.blobShadow.hide()
            self.finishNoticeInterval()
        return

    def setGeom(self, configPath):
        self.__geom = AnimatedModel(configPath, haveAnimInNode=False)
        self.__geom.setBillboardAxis()
        return

    def getGeom(self):
        return self.__geom

    def setChatBubbleOffset(self, offset):
        self.__chatBubbleOffset = offset
        return

    def getChatBubbleOffset(self):
        return self.__chatBubbleOffset

    def loadFadeInIntervalsData(self, data):
        self.__fadeInIntervalMakers = []
        for (key, value) in data.items():
            dataDict = cast(value)
            if dataDict:
                self.__fadeInIntervalMakers.append(SimpleInterval(buildIntervalName(self, 'fadeIn' + key), dataDict))

        return

    def loadFadeOutIntervalsData(self, data):
        self.__fadeOutIntervalMakers = []
        for (key, value) in data.items():
            dataDict = cast(value)
            if dataDict:
                self.__fadeOutIntervalMakers.append(SimpleInterval(buildIntervalName(self, 'fadeOut' + key), dataDict))

        return

    def loadNoticeIntervalsData(self, data):
        self.__noticeIntervalMakers = []
        for (key, value) in sorted(data.items()):
            dataDict = cast(value)
            if dataDict:
                self.__noticeIntervalMakers.append(SimpleInterval(buildIntervalName(self, 'notice' + key), dataDict))

        return


# return  # was bare module-level return

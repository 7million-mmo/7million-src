# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\codecracker\CodeCrackerCodes.pyo
# Compiled at: 2009-12-01 03:22:36
import glob, random
from direct.interval.IntervalGlobal import *
from panda3d.core import Vec2
from proto.framework.Configurable import Configurable
from proto.gui.Graphics2D import *
from proto.engine.TextureModel import TextureModel
from client.libs.network.Protocol import MT_Duel
from client.libs.minigames.core.MiniGameDisplay import MiniGameDisplay
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName, finishAllPendingIntervals
from client.libs.minigames.core.MiniGameCell import MiniGameCell

class CodeCrackerCodes(MiniGameDisplay):

    def __init__(self, configPath):
        self.digitTextures = []
        self.noneDigitTexture = ''
        self.digitPos = Vec2(0, 0)
        self.digits = []
        self.noneDigit = None
        self.digitWidth = 8
        self.digitPadding = 2
        self.digitAnimation = ''
        self.digitAnimationWidth = 8
        self.digitAnimationInterval = None
        self.numberOfDigitsToDisplay = 10
        self.arrowTexture = ''
        self.arrowPos = Vec2(0, 0)
        self.moreDigitsAnimationInterval = None
        self.unlockedEffectTexture = None
        self.unlockedEffectPos = Vec2(0, 0)
        self.unlockedEffectInterval = None
        self.descriptionTextIdDuel = None
        self.currentCode = None
        self.code = []
        MiniGameDisplay.__init__(self, configPath, frameType=MiniGameDisplay.CONTAINER_FRAME)
        self.digitContainer = emptyFrame(0, 0)
        self.digitContainer.stash()
        for i in range(10):
            self.digits.append(textureFrame(self.digitTextures[str(i)], parent=self.digitContainer))

        self.nonDigit = textureFrame(self.noneDigitTexture, parent=self.digitContainer)
        self.digitAnimation = textureFrame(self.digitAnimation, parent=self.digitContainer)
        self.arrowTexture = textureFrame(self.arrowTexture, pos=self.arrowPos, parent=self.frame)
        self.displayedDigits = []
        self.arrowTexture.stash()
        self.unlockedEffectTexture.stash()
        self.animNodePath = None
        return

    def destroy(self):
        finishAllPendingIntervals(self)
        MiniGameDisplay.destroy(self)
        return

    def setNumberOfDigitsToDisplay(self, numberOfDigitsToDisplay):
        self.numberOfDigitsToDisplay = numberOfDigitsToDisplay
        return

    def setNoneDigitTexture(self, data):
        self.noneDigitTexture = data
        return

    def setUnlockedEffectTexture(self, texture):
        unlockedEffectTexture = TextureModel(texture)
        if unlockedEffectTexture:
            sequenceNodes = unlockedEffectTexture.findAllMatches('**/+SequenceNode')
            if sequenceNodes:
                self.unlockedEffectTexture = sequenceNodes[0]
                self.unlockedEffectTexture.setClipPlaneOff(10)
        return

    def setUnlockedEffectPos(self, pos):
        self.unlockedEffectPos = pos
        return

    def setDigitPos(self, pos):
        self.digitPos = pos
        return

    def setArrowTexture(self, texture):
        self.arrowTexture = texture
        return

    def setArrowPos(self, pos):
        self.arrowPos = pos
        return

    def setDigitWidth(self, width):
        self.digitWidth = width
        return

    def setDigitAnimationWidth(self, width):
        self.digitAnimationWidth = width
        return

    def loadDigitsData(self, data):
        self.digitTextures = data
        return

    def setDigitPadding(self, data):
        self.digitPadding = data
        return

    def setDigitAnimation(self, data):
        self.digitAnimation = data
        return

    def setDescriptionTextIdDuel(self, textId):
        self.descriptionTextIdDuel = textId
        return

    def loadDigitAnimationIntervalData(self, data):
        self.digitAnimationInterval = SimpleInterval(buildIntervalName(self, 'digitAnim'), data)
        return

    def loadMoreDigitsAnimationIntervalData(self, data):
        self.moreDigitsAnimationInterval = SimpleInterval(buildIntervalName(self, 'moreDigits'), data)
        return

    def clearDisplayedDigits(self):
        for digit in self.displayedDigits:
            digit.removeNode()

        self.displayedDigits = []
        return

    def displayDigit(self, digit, pos):
        placeHolder = self.frame.attachNewNode('digitPlaceholder')
        placeHolder.setPos(*v2t3(pos))
        self.displayedDigits.append(digit.instanceTo(placeHolder))
        return self.displayedDigits[-1]

    def createCode(self, codeLen):
        self.code = []
        for i in range(codeLen):
            self.code.append(random.randint(0, 9))

        return

    def reset(self):
        self.currentCode = None
        self.clearDisplayedDigits()
        return

    def __calcDisplayWindowWidth(self, elements):
        return self.digitWidth * elements + self.digitPadding * (elements - 1)

    def update(self):
        codeLen = len(self.code)
        if self.currentCode is None:
            self.currentCode = -1
        self.currentCode += 1
        self.currentCode = min(self.currentCode, codeLen)
        pos = [
         self.digitPos[0], self.digitPos[1]]
        if codeLen < self.numberOfDigitsToDisplay:
            totalWidth = self.__calcDisplayWindowWidth(self.numberOfDigitsToDisplay)
            currentWidth = self.__calcDisplayWindowWidth(codeLen)
            pos[0] += (totalWidth - currentWidth) / 2
        startAt = 0
        self.clearDisplayedDigits()
        if self.currentCode:
            for c in self.code[startAt:self.currentCode]:
                self.displayDigit(self.digits[c], pos)
                pos[0] += self.digitWidth + self.digitPadding

            effectPos = pos[:]
            effectPos[0] -= self.digitWidth + self.digitPadding
            self.unlockedEffectTexture.setPos(*v2t3(effectPos))
            self.unlockedEffectTexture.setBin('gui-popup', 0)
            self.unlockedEffectTexture.unstash()
            (self.animNodePath, duration) = MiniGameCell.prepareAnimState(self.unlockedEffectTexture, self.frame)
            Sequence(Wait(duration), Func(self.__hideUnlockedEffectTexture)).start()
        if startAt < codeLen - self.numberOfDigitsToDisplay:
            if self.arrowTexture.isStashed():
                self.arrowTexture.unstash()
                self.moreDigitsAnimationInterval.interval(self.arrowTexture).loop()
        elif not self.arrowTexture.isStashed():
            self.arrowTexture.stash()
        if self.currentCode < codeLen:
            obj = self.displayDigit(self.digitAnimation, pos)
            if self.digitAnimationInterval and obj:
                self.digitAnimationInterval.interval(obj).loop()
            pos[0] += self.digitAnimationWidth + self.digitPadding
        for c in self.code[self.currentCode + 1:startAt + self.numberOfDigitsToDisplay]:
            self.displayDigit(self.nonDigit, pos)
            pos[0] += self.digitWidth + self.digitPadding

        return

    def __hideUnlockedEffectTexture(self):
        if self.animNodePath:
            self.animNodePath.stash()
        return


# return  # was bare module-level return

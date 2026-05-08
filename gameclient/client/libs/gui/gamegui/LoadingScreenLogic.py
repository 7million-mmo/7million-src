# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\LoadingScreenLogic.pyo
# Compiled at: 2009-12-01 03:22:30
import logging, random
from panda3d.core import Vec3, Vec4, TransparencyAttrib
from direct.interval.IntervalGlobal import Wait, Sequence, Parallel, LerpColorScaleInterval, Func
from proto.framework.TextCatalog import TextCatalog
from proto.framework.Service import Service, Command, handle
from proto.framework.pcast import cast
from proto.framework.Configurable import Configurable
from proto.framework.Singleton import Singleton
from proto.framework.ProgressCounter import ProgressController
from proto.framework.utilities import doMethodAfterNFrames
from proto.engine.SoundManager import SoundManager
from proto.gui.GuiElement import GuiElement
from client.libs.gui.gamegui.DialogFactory import DialogFactory
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.PlayerCharacterRegistry import getOwnPlayer
from client.libs.gui.dialogs.StoryScreen import StoryScreen
from client.libs.TutorialLogic import isTutorialEnabled, wasTutorialEnabled
import client.libs.globalObjects as globalObjects

class LoadingScreenProgress(ProgressController):

    def __init__(self, section):
        self.section = section
        ProgressController.__init__(self)
        return

    def update(self, current, max):
        loadingScreen = LoadingScreenLogic.getSingleton()
        if loadingScreen is not None:
            loadingScreen.updateLoadingProgress(self.section, current, max)
        return


class LoadingScreenLogic(Service, Configurable, Singleton):

    def __init__(self, configPath):
        self.layoutFile = None
        self.loadingScreen = None
        self.backgroundStatesMapping = None
        self.sectionContribution = None
        self.fadeTime = 0
        self.forceFinishAfterFrames = 0
        self.fadeInterval = None
        self.currentLoadingFactionName = None
        self.progressWidget = None
        self.lastProgressVal = 0
        self.__storyScreen = None
        self.isStashed = False
        self.enableSound = False
        soundManager = SoundManager.getSingleton()
        if soundManager is not None and not soundManager.isSoundOff():
            self.enableSound = True
        Service.__init__(self, 'LoadingScreen')
        Singleton.__init__(self)
        Configurable.__init__(self, configPath)
        self.initialize()
        self.__loadLoadingScreen()
        return

    def destroy(self):
        self.__stopFading()
        self.__destroyStoryScreen()
        if self.loadingScreen is not None:
            self.loadingScreen.destroy()
            self.loadingScreen = None
        if self.progressWidget is not None:
            self.progressWidget = None
        Service.destroy(self)
        return

    def __destroyStoryScreen(self):
        if self.__storyScreen is not None:
            self.__storyScreen.destroy()
            self.__storyScreen = None
        return

    def __flipPages(self):
        base.graphicsEngine.renderFrame()
        base.graphicsEngine.renderFrame()
        return

    def __startFading(self):
        self.__stopFading()
        if self.fadeTime > 0 and self.loadingScreen is not None and len(self.loadingScreen.getRootElements()) > 0:
            invervals = []
            for element in self.loadingScreen.getRootElements():
                invervals.append(LerpColorScaleInterval(element, self.fadeTime, Vec4(1, 1, 1, 0)))

            self.fadeInterval = Sequence(Parallel(*invervals), Func(self.__fadingIntervalFinished))
            self.fadeInterval.start()
        else:
            self.__hideLoadingScreen()
        return

    def __fadingIntervalFinished(self):
        if self.fadeInterval is not None:
            self.fadeInterval = None
            self.__hideLoadingScreen()
        return

    def __stopFading(self):
        if self.fadeInterval is not None:
            interval = self.fadeInterval
            self.fadeInterval = None
            interval.finish()
        return

    def __loadLoadingScreen(self):
        if self.loadingScreen is None:
            self.loadingScreen = GuiBuilder()
            self.loadingScreen.buildGuiElements(self.layoutFile)
            self.progressWidget = self.loadingScreen.getElementByName('progress')
        self.__hideLoadingScreen()
        return

    def __showLoadingScreen(self):
        if self.loadingScreen is None:
            self.__loadLoadingScreen()
        if self.loadingScreen is not None:
            if self.backgroundStatesMapping is not None:
                bgState = self.backgroundStatesMapping.get(self.currentLoadingFactionName, 0)
                element = self.loadingScreen.getElementByName('background')
                if element:
                    element.guiItem.setState(bgState)
            for element in self.loadingScreen.getRootElements():
                element.setColorScale(Vec4(1, 1, 1, 1))
                element.setTransparency(TransparencyAttrib.MAlpha)
                element.setBin('gui-popup', 0)
                if element.isStashed():
                    element.unstash()

            self.isStashed = False
            self.__disableGameInput()
        return

    def __hideLoadingScreen(self):
        if self.loadingScreen is not None and not self.isStashed:
            for element in self.loadingScreen.getRootElements():
                if not element.isStashed():
                    element.stash()

            self.isStashed = True
            self.__destroyStoryScreen()
            if isTutorialEnabled() and globalObjects.sectorRegistry.getCurrentSector() is not None:
                self.__storyscreen = StoryScreen('data/config/dialogs/tutorialIntroScreen.ini', (lambda : None), self.__finishHideLoadingScreen)
                self.__disableGameInput()
            else:
                self.__finishHideLoadingScreen()
        return

    def __disableGameInput(self):
        player = getOwnPlayer()
        if player:
            player.deactivate()
            avatar = player.getAvatar()
            if avatar:
                avatar.controller.doMovementLogic(player, False, False, False, False, False, False, False)
        df = DialogFactory.getSingleton()
        if df:
            df.shadeWindow(withColor=Vec4(0, 0, 0, 1))
        GuiElement.setTooltipShowMask(0)
        return

    def __enableGameInput(self):
        player = getOwnPlayer()
        if player:
            player.activate()
        df = DialogFactory.getSingleton()
        if df:
            df.unShadeWindow()
        GuiElement.setTooltipShowMask(-1)
        return

    def __finishHideLoadingScreen(self):
        if isTutorialEnabled():
            self.__destroyStoryScreen()
        self.__enableGameInput()
        return

    def startLoading(self, factionName=None, showHint=None):
        if self.fadeInterval is None and self.isActivated():
            return
        self.__stopFading()
        self.__factionName = factionName
        self.__showHint = showHint
        self.usedSections = set()
        self.__finishStartLoading()
        return

    def __finishStartLoading(self):
        messenger.send('startLoading')
        if self.__factionName:
            self.currentLoadingFactionName = self.__factionName
            if self.sectionContribution is not None and self.__factionName not in list(self.sectionContribution.keys()):
                logging.warning('Warning startLoading with wrong faction %s %s', self.__factionName, str(list(self.sectionContribution.keys())))
                self.currentLoadingFactionName = None
        if self.currentLoadingFactionName is None and self.sectionContribution is not None:
            self.currentLoadingFactionName = list(self.sectionContribution.keys())[random.randint(0, len(self.sectionContribution) - 1)]
        self.__showLoadingScreen()
        if self.progressWidget:
            self.progressWidget.updateFloatProgress(0)
        self.lastProgressVal = 0
        self.showHint(self.__showHint)
        self.__flipPages()
        soundManager = SoundManager.getSingleton()
        if soundManager is not None and self.enableSound:
            soundManager.setSoundOff(True)
        if not self.isActivated():
            self.activate()
            if self.forceFinishAfterFrames > 0:
                doMethodAfterNFrames(self.forceFinishAfterFrames, self.finishLoading)
        return

    def showHint(self, hintID):
        hintElement = self.loadingScreen.getElementByName('hint')
        if hintElement is not None:
            textCatalog = TextCatalog.getSingleton()
            hintkeys = textCatalog.getIdKeys(textCatalog.getActiveLanguage(), 'hints')
            if hintID is not None and hintID not in hintkeys:
                logging.warning('Warning LoadingScreen hint %s not found in %s', str(hintID), str(hintkeys))
                hintID = None
            if hintID is None:
                if hintkeys is not None and len(hintkeys) > 0:
                    hintID = hintkeys[random.randint(0, len(hintkeys) - 1)]
            if hintID is not None:
                hintElement.textID = hintID
                hintElement.updateTextParams()
        return

    def __getContributionValues(self, currentSection):
        self.usedSections.add(currentSection)
        completeSum = 0
        startSum = 0
        endSum = 0
        contribution = self.sectionContribution.get(self.currentLoadingFactionName, None)
        if contribution:
            for i in range(len(contribution)):
                if i < currentSection and i in self.usedSections:
                    startSum += contribution[i][0]
                if i <= currentSection:
                    endSum += contribution[i][0]
                completeSum += contribution[i][0]

        return (
         contribution, completeSum, startSum, endSum)

    @handle('updateLoadingProgress')
    def updateLoadingProgress(self, currentSection, currentProgress, maxProgress=None):
        (contribution, completeSum, startSum, endSum) = self.__getContributionValues(currentSection)
        if completeSum > 0 and contribution is not None and currentSection < len(contribution):
            if maxProgress < contribution[currentSection][1]:
                maxProgress = contribution[currentSection][1]
            curVal = startSum + (endSum - startSum) * (float(currentProgress) / float(maxProgress))
            if curVal > endSum:
                curVal = endSum
            floatVal = curVal / completeSum
            if floatVal > self.lastProgressVal:
                self.progressWidget.updateFloatProgress(floatVal)
                self.lastProgressVal = floatVal
            self.__flipPages()
        return

    @handle('finishLoadingProgress')
    def finishLoading(self, doFade=True):
        self.deactivate()
        if self.progressWidget is not None:
            self.progressWidget.updateFloatProgress(1.0)
        if doFade:
            self.__startFading()
        else:
            self.__hideLoadingScreen()
        soundManager = SoundManager.getSingleton()
        if soundManager is not None and self.enableSound:
            soundManager.setSoundOff(False)
        return

    def setWindowLayout(self, layoutFile):
        self.layoutFile = layoutFile
        return

    def setFadeTime(self, time):
        self.fadeTime = time
        return

    def setForceFinishAfterFrames(self, forceFinishAfterFrames):
        self.forceFinishAfterFrames = forceFinishAfterFrames
        return

    def loadBackgroundStatesData(self, data):
        self.backgroundStatesMapping = data
        return

    def loadSectionContributionData(self, data):
        self.sectionContribution = {}
        for (key, value) in list(data.items()):
            self.sectionContribution[key] = cast(value)

        return


# return  # was bare module-level return

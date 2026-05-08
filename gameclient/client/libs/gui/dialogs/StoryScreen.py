# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\StoryScreen.pyo
# Compiled at: 2009-12-01 03:22:27
import logging
from proto.gui.OrderedGeom import OrderedGeom
from client.libs.gui.dialogs.SecondLoginScreen import StartScreen
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.TutorialLogic import isTutorialEnabled, wasTutorialEnabled
from client.libs.gui.gamegui.DialogFactory import DialogFactory

class StoryScreen(StartScreen):

    def __init__(self, configPath, backCallback, exitCallback):
        self.MAX_STORY_SCREENS = 20
        self.storyScreenProgression = None
        self.__firstScreenBackTextID = 'storyScreenBack'
        self.__lastScreenForwardTextID = 'enterCity'
        self.__backTextID = 'storyScreenBack'
        self.__forwardTextID = 'storyScreenContinue'
        self.__windowLayouts = []
        StartScreen.__init__(self, configPath)
        self.backCallback = backCallback
        self.exitCallback = exitCallback
        self.currentStoryScreenPointer = 0
        df = DialogFactory.getSingleton()
        if df:
            df.setNeverUnshade(True)
        self.activateStoryScreen(0)
        return

    def destroy(self):
        self.backCallback = None
        self.exitCalback = None
        StartScreen.destroy(self)
        df = DialogFactory.getSingleton()
        if df:
            df.setNeverUnshade(False)
        return

    def doExit(self):
        exitCallback = self.exitCallback
        self.destroy()
        if type(exitCallback) == type(()):
            exitCallback[0](*exitCallback[1:])
        else:
            exitCallback()
        return

    def __setButtonTextID(self, button, textID):
        if textID is None:
            button.hide()
        else:
            button.show()
            button.textID = textID
        return

    def activateStoryScreen(self, storyScreenIdx):
        GuiBuilder.destroy(self)
        self.setWindowLayout(self.__windowLayouts[storyScreenIdx])
        self.buildGuiElements(self.windowLayout)
        self.currentStoryScreenPointer = storyScreenIdx
        continueButton = self.getElementByName('storyScreenContinue')
        if continueButton:
            if storyScreenIdx == len(self.__windowLayouts) - 1:
                self.__setButtonTextID(continueButton, self.__lastScreenForwardTextID)
            else:
                self.__setButtonTextID(continueButton, self.__forwardTextID)
            continueButton.updateTextParams()
        backButton = self.getElementByName('storyScreenBack')
        if backButton:
            if storyScreenIdx == 0:
                self.__setButtonTextID(backButton, self.__firstScreenBackTextID)
            else:
                self.__setButtonTextID(backButton, self.__backTextID)
            backButton.updateTextParams()
        for element in self.getRootElements():
            element.setBin('gui-popup', 0)

        return

    def storyScreenContinueClickHandler(self):
        nextStoryScreenPointer = self.currentStoryScreenPointer + 1
        if nextStoryScreenPointer < len(self.__windowLayouts):
            self.activateStoryScreen(nextStoryScreenPointer)
        else:
            self.doExit()
        return

    def storyScreenBackClickHandler(self):
        lastStoryScreenPointer = self.currentStoryScreenPointer - 1
        if lastStoryScreenPointer >= 0:
            self.activateStoryScreen(lastStoryScreenPointer)
        elif type(self.backCallback) == type(()):
            self.backCallback[0](*self.backCallback[1:])
        else:
            self.backCallback()
        return

    def setFirstScreenBackTextID(self, value):
        self.__firstScreenBackTextID = value
        return

    def getFirstScreenBackTextID(self):
        return self.__firstScreenBackTextID

    def setLastScreenForwardTextID(self, value):
        self.__lastScreenForwardTextID = value
        return

    def getLastScreenForwardTextID(self):
        return self.__lastScreenForwardTextID

    def setForwardTextID(self, value):
        self.__forwardTextID = value
        return

    def getForwardTextID(self):
        return self.__forwardTextID

    def setBackTextID(self, value):
        self.__backTextID = value
        return

    def getBackTextID(self):
        return self.__backTextID

    def setStoryScreenLayouts(self, layouts):
        self.__windowLayouts = layouts
        self.setWindowLayout(self.__windowLayouts[0])
        return


# return  # was bare module-level return

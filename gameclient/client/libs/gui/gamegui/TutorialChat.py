# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\TutorialChat.pyo
# Compiled at: 2009-12-01 03:22:30
from panda3d.core import Vec3, Vec4, TransparencyAttrib
from direct.interval.IntervalGlobal import Wait, Sequence, LerpColorScaleInterval
from proto.framework.Configurable import Configurable
from proto.gui.Frame import Frame
from client.libs.gui.GuiBuilder import GuiBuilder, createGuiElement
from client.libs.gui.gamegui.CharacterPortraitWidget import CharacterPortraitWidget

class TutorialChat(Configurable, GuiBuilder):

    def __init__(self, configPath):
        GuiBuilder.__init__(self)
        self.layout = None
        self.minimumWait = 0
        self.waitForeachWhitespace = 0
        self.fadeDuration = 3.0
        self.portraits = {}
        Configurable.__init__(self, configPath)
        self.initialize()
        self.buildGuiElements(self.layout)
        self.verticalGroup = self.getElementByName('tutorialChat')
        self.numElements = len(self.verticalGroup.elements)
        for element in self.verticalGroup.elements:
            element.destroy()

        self.verticalGroup.elements = []
        return

    def destroy(self):
        while self.verticalGroup.elements:
            self.__destroyFirstElement()

        for portrait in self.portraits:
            portrait.destroy()

        self.portraits = {}
        GuiBuilder.destroy(self)
        return

    def __destroyFirstElement(self):
        if self.verticalGroup:
            elem = self.verticalGroup.elements[0]
            elem.interval.finish()
            elem.destroy()
            del self.verticalGroup.elements[0]
        return

    def display(self, player, text):
        if self.numElements and text and player is not None:
            portrait = None
            if player in self.portraits:
                portrait = self.portraits[player]
            elif player.isRendered() and player.getAvatar() and player.getAvatarCustomized():
                portrait = CharacterPortraitWidget(player, name='', configPath='data/config/characterPortrait_tutorial.ini')
                portrait.detachNode()
                self.portraits[player] = portrait
            if portrait:
                portrait = Frame(relief=None, geom=portrait['geom'], suppressMouse=1, state=0)
                portrait.setTransparency(TransparencyAttrib.MAlpha)
            element = createGuiElement('PortraitChatWidget', {'portrait': portrait, 'label_text': text}, {}, None)
            element.interval = Sequence(Wait(self.__calcWaitTime(text)), LerpColorScaleInterval(element.frame, self.fadeDuration, Vec4(1, 1, 1, 0)))
            element.interval.start()
            self.verticalGroup.elements.append(element)
            while len(self.verticalGroup.elements) > self.numElements:
                self.__destroyFirstElement()

            self.verticalGroup.update()
            self.verticalGroup.setPos(Vec3(10, 0, -10 - self.verticalGroup.getDimensions()[2]))
            self.verticalGroup.update()
        return

    def __calcWaitTime(self, text):
        return self.minimumWait + text.count(' ') * self.waitForeachWhitespace

    def setMinimumWait(self, minimumWait):
        self.minimumWait = minimumWait
        return

    def setWaitForeachWhitespace(self, waitForeachWhitespace):
        self.waitForeachWhitespace = waitForeachWhitespace
        return

    def setFadeDuration(self, duration):
        self.fadeDuration = duration
        return

    def setLayout(self, configPath):
        self.layout = configPath
        return


# return  # was bare module-level return

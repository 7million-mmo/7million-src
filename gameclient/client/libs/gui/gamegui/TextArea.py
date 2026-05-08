# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\TextArea.pyo
# Compiled at: 2009-12-01 03:22:30
from panda3d.core import Vec3, Vec4
from direct.interval.IntervalGlobal import Wait, Sequence, LerpColorScaleInterval
from proto.framework.Configurable import Configurable
from proto.framework.TextCatalog import TextCatalog
from proto.framework.Singleton import Singleton
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.debugUtilities import appEvent

class TextArea(Configurable, GuiBuilder, Singleton):

    @staticmethod
    def write(txt, color=Vec4(1, 1, 1, 1)):
        textArea = TextArea.getSingleton()
        if textArea:
            textArea.display(txt, color)
        return

    def __init__(self, configPath):
        Singleton.__init__(self)
        GuiBuilder.__init__(self)
        self.setLayout(None)
        self.setDisplayDuration(5.0)
        self.setFadeDuration(3.0)
        Configurable.__init__(self, configPath)
        self.initialize()
        self.buildGuiElements(self.layout)
        self.verticalGroup = self.getElementByName('textArea')
        self.__reset()
        self.yPos = 0
        if self.verticalGroup:
            self.lines = self.verticalGroup.elements
            self.yPos = self.lines[0].getPos()[2]
            self.numLines = len(self.lines)
            self.intervals = [None] * self.numLines
        for i in range(self.numLines):
            self.display('')

        return

    def destroy(self):
        GuiBuilder.destroy(self)
        for i in self.intervals:
            if i:
                i.finish()

        self.__reset()
        return

    def __reset(self):
        self.intervals = []
        self.lines = []
        self.numLines = 0
        return

    def display(self, text, color=Vec4(1, 1, 1, 1)):
        appEvent(text)
        if self.numLines:
            firstLine = self.lines[0]
            firstInterval = self.intervals[0]
            if firstInterval:
                firstInterval.finish()
            for i in range(1, self.numLines):
                self.lines[i - 1] = self.lines[i]
                self.intervals[i - 1] = self.intervals[i]

            self.lines[self.numLines - 1] = firstLine
            lastLine = self.lines[self.numLines - 1]
            lastLine['text'] = text
            lastLine.resetFrameSize()
            lastLine['text_fg'] = color
            lastLine.setColorScale(1, 1, 1, 1)
            self.intervals[self.numLines - 1] = Sequence(Wait(self.displayDuration), LerpColorScaleInterval(lastLine, self.fadeDuration, Vec4(1, 1, 1, 0)))
            self.intervals[self.numLines - 1].start()
            self.verticalGroup.update()
            self.verticalGroup.setPos(Vec3(-self.verticalGroup.getDimensions()[0] / 2, 0, self.yPos))
            self.verticalGroup.update()
        return

    def setDisplayDuration(self, duration):
        self.displayDuration = duration
        return

    def setFadeDuration(self, duration):
        self.fadeDuration = duration
        return

    def setLayout(self, configPath):
        self.layout = configPath
        return

    def loadColorsData(self, data):
        for (colorName, colorValue) in list(data.items()):
            functionName = 'write' + colorName[0].upper() + colorName[1:]
            setattr(TextArea, functionName, staticmethod((lambda text, colorValue=colorValue: TextArea.write(text, colorValue))))

        return


# return  # was bare module-level return

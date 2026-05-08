# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\AchievementUnlockedWidget.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from panda3d.core import Vec2, Vec3, Vec4, TextNode
from direct.interval.IntervalGlobal import Func
from proto.gui.Graphics2D import v2t3
from proto.engine.TextureModel import TextureModel
from proto.engine.Font import Font
from proto.engine.Text import Text
from proto.gui.Label import Label
from proto.framework.TextCatalog import TextCatalog
from client.libs.minigames.core.ScrollingGameText import ScrollingGameText

class AchievementUnlockedWidget(ScrollingGameText):

    def __init__(self, configPath):
        self.textTrim = None
        self.topFont = None
        self.topSize = 10
        self.topAlignment = TextNode.ACenter
        self.topColor = Vec4(1.0, 1.0, 1.0, 1.0)
        self.topTextPos = (0, 0)
        self.topTextTrim = None
        self.bottomFont = None
        self.bottomSize = 10
        self.bottomAlignment = TextNode.ACenter
        self.bottomColor = Vec4(1.0, 1.0, 1.0, 1.0)
        self.bottomTextPos = (0, 0)
        self.bottomTextTrim = None
        self.offset = Vec3(0, 0, 0)
        self.medalPos = (0, 0)
        self.glitter = None
        self.medals = {}
        ScrollingGameText.__init__(self, configPath)
        return

    def createWidget(self, name, title, medalType):
        font = self.font
        size = self.size
        alignment = self.alignment
        geom = self.geom
        color = self.color
        text_pos = self.textPos
        pos = self.pos
        widget = Label(text=name, geom=self.geom, relief=None, textMayChange=False, pos=v2t3(pos), text_font=self.font, text_align=self.alignment, text_scale=(
         self.size, -self.size), text_pos=self.textPos, color=self.color, text_trim=self.textTrim)
        medal = self.medals.get(medalType, None)
        if medal:
            medalInstance = medal.instanceTo(widget)
            medalInstance.setPos(self.medalPos)
        topLabel = Label(text=TextCatalog.getClienttext('achievementWidgetAchievementEarned', decodeStringEscape=True), relief=None, textMayChange=False, pos=v2t3(self.topTextPos), text_font=self.topFont, text_align=self.topAlignment, text_scale=(
         self.topSize, -self.topSize), color=self.topColor, parent=widget, text_trim=self.topTextTrim)
        if title:
            bottomLabel = Label(text=TextCatalog.getClienttext('achievementWidgetTitleUnlocked', decodeStringEscape=True), relief=None, textMayChange=False, pos=v2t3(self.bottomTextPos), text_font=self.bottomFont, text_align=self.bottomAlignment, text_scale=(
             self.bottomSize, -self.bottomSize), color=self.bottomColor, parent=widget, text_trim=self.bottomTextTrim)
        if self.glitter:
            self.glitter.instanceTo(widget)
        widget.hide()
        return widget

    def interval(self, node, callback=None, callBackArg=None):
        seq = ScrollingGameText.interval(self, node)
        if callback and callBackArg:
            seq.append(Func(callback, callBackArg))
        return seq

    def setTextTrim(self, size):
        self.textTrim = size
        return

    def setTopFont(self, fontPath):
        self.topFont = Font(fontPath).getTextFont()
        return

    def setTopSize(self, size):
        self.topSize = size
        return

    def setTopTextPos(self, textPos):
        self.topTextPos = textPos
        return

    def setTopTextTrim(self, size):
        self.topTextTrim = size
        return

    def setTopAlignment(self, align):
        if isinstance(align, str):
            align = align.lower()
        if align in Text.Alignment:
            self.topAlignment = Text.Alignment[align]
        return

    def setTopColor(self, color):
        self.topColor = color
        return

    def setBottomFont(self, fontPath):
        self.bottomFont = Font(fontPath).getTextFont()
        return

    def setBottomSize(self, size):
        self.bottomSize = size
        return

    def setBottomTextPos(self, textPos):
        self.bottomTextPos = textPos
        return

    def setBottomTextTrim(self, size):
        self.bottomTextTrim = size
        return

    def setBottomAlignment(self, align):
        if isinstance(align, str):
            align = align.lower()
        if align in Text.Alignment:
            self.bottomAlignment = Text.Alignment[align]
        return

    def setBottomColor(self, color):
        self.bottomColor = color
        return

    def setOffset(self, color):
        self.offset = color
        return

    def setMedalPos(self, color):
        self.medalPos = color
        return

    def setGlitter(self, configPath):
        self.glitter = TextureModel(configPath)
        return

    def loadMedalsData(self, data):
        self.medals = {}
        for (key, value) in data.items():
            self.medals[key] = TextureModel(value)

        return


# return  # was bare module-level return

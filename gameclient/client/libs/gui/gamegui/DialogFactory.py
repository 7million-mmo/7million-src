# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\DialogFactory.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from panda3d.core import Vec2, Vec3, Vec4, TextNode, TransparencyAttrib
from direct.interval.LerpInterval import LerpFunc
from direct.interval.IntervalManager import ivalMgr
from direct.gui.DirectGui import DirectFrame
import direct.gui.DirectGuiGlobals as DGG
from proto.framework.Configurable import Configurable
from proto.framework.Singleton import Singleton
from proto.framework.IndentedFileParser import parse, buildChildLists, copyNodeList, ParserNode
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.gamegui.DialogWindow import DialogWindow
from client.libs.minigames.core.ProgressBar import ProgressBar
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName, finishAllPendingIntervals
import client.libs.globalObjects as globalObjects

class DialogFactory(Configurable, Singleton):

    def __init__(self, configPath):
        self.scrollBarBg = None
        self.scrollBarFillTexture = None
        self.scrollBarOffsetFromBg = Vec2(5, 2)
        self.scrollBarTextOffset = Vec2(0, 0)
        self.scrollBarColor = Vec3(1.0, 0.5, 0.0)
        self.shadeColor = (0, 0, 0, 0.7)
        self.shadeSpecialColor = None
        self.lootDelayDuration = 3.0
        Singleton.__init__(self)
        Configurable.__init__(self, configPath)
        self.initialize()
        self.shadePolygon = None
        self.neverUnshade = False
        globalObjects.getLayout2D().registerHandler(self.__resizeHandler)
        return

    def __resizeHandler(self, xfactor, yfactor, scale, subpixeloffset):
        self.createShadePolygon(-1 * xfactor, 1 * xfactor, -1 * yfactor, 1 * yfactor)
        self.__updateShadeSpecialColor()
        return

    def createShadePolygon(self, left, right, bottom, top):
        stashed = True
        if self.shadePolygon is not None:
            stashed = self.shadePolygon.isStashed()
            self.shadePolygon.destroy()
        self.shadePolygon = DirectFrame(relief=DGG.FLAT, frameSize=(left, right, bottom, top), frameColor=self.shadeColor, parent=aspect2d, suppressMouse=0, state=DGG.NORMAL)
        self.shadePolygon.setBin('gui-popup-1', 0)
        self.__updateShadeSpecialColor()
        if stashed:
            self.shadePolygon.stash()
        return

    def shadeWindow(self, withColor=None):
        if self.shadePolygon is not None:
            self.shadeSpecialColor = withColor
            self.__updateShadeSpecialColor()
            if self.shadePolygon.isStashed():
                self.shadePolygon.unstash()
        return

    def getShadeSpecialColor(self):
        return self.shadeSpecialColor

    def __updateShadeSpecialColor(self):
        if self.shadePolygon is not None:
            if self.shadeSpecialColor is None:
                self.shadePolygon.clearColor()
            else:
                self.shadePolygon.setColor(self.shadeSpecialColor)
        return

    def setNeverUnshade(self, enable):
        self.neverUnshade = enable
        return

    def unShadeWindow(self):
        if self.shadePolygon is not None and not self.shadePolygon.isStashed() and not self.neverUnshade:
            self.shadePolygon.stash()
            self.shadeSpecialColor = None
        return

    def createDialog(self, displayContent, buttonTextIDs, buttonHandler, buttonHandlerParameters, descriptionText=''):
        dialogWindow = DialogWindow(self.dialogLayout, displayContent, buttonTextIDs, buttonHandler, buttonHandlerParameters, descriptionText)
        window = dialogWindow.getRootElements()[0]
        if window and hasattr(window, 'setBin'):
            window.setBin('gui-popup', 0)
        return window

    def createProgressDialog(self, text):
        guiBuilder = GuiBuilder()
        guiBuilder.buildGuiElements(self.progressLayout, {'$labelText': text})
        window = guiBuilder.getRootElements()[0]
        progressBarWidget = guiBuilder.getElementByName('progressBar')
        progressBar = progressBarWidget.progressBar
        interval = LerpFunc(progressBar.update, fromData=0, toData=1, duration=self.lootDelayDuration, blendType='noBlend', extraArgs=[], name=None)
        window.progressBar = progressBar
        window.setIntervals([interval])
        interval.start()
        return window

    def setDialogLayout(self, data):
        self.dialogLayout = data
        return

    def setProgressLayout(self, data):
        self.progressLayout = data
        return

    def setLootDelayDuration(self, data):
        self.lootDelayDuration = data
        return

    def setShadeColor(self, color):
        self.shadeColor = (color[0], color[1], color[2], color[3])
        return

    def getShadeColor(self):
        return self.shadeColor


# return  # was bare module-level return

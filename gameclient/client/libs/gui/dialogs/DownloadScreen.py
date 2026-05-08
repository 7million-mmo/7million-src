# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\DownloadScreen.pyo
# Compiled at: 2009-12-01 03:22:27
import logging, random
from panda3d.core import Vec3, Vec4, TransparencyAttrib
from direct.interval.IntervalGlobal import Wait, Sequence, Parallel, LerpColorScaleInterval, Func
from proto.framework.Service import Service, Command, handle
from proto.framework.pcast import cast
from proto.framework.Configurable import Configurable
from proto.framework.ProgressCounter import ProgressController
from proto.framework.utilities import doMethodAfterNFrames
from proto.framework.TextCatalog import TextCatalog
from client.libs.network.HttpDownloader import HttpDownloader
from client.libs.gui.MsgBoxMixin import MsgBoxMixin
from client.libs.gui.gamegui.DialogFactory import DialogFactory
from client.libs.gui.GuiBuilder import GuiBuilder

class DownloadScreen(Service, Configurable, GuiBuilder, MsgBoxMixin):

    def __init__(self, configPath, downloadID=None, cancelCallback=None, factionName=None):
        self.layoutFile = None
        self.backgroundStatesMapping = None
        self.currentDownloadFactionName = factionName
        self.progressWidget = None
        self.downloadID = downloadID
        self.cancelCallback = cancelCallback
        Service.__init__(self, 'DownLoadScreen')
        MsgBoxMixin.__init__(self)
        Configurable.__init__(self, configPath)
        self.initialize()
        if self.currentDownloadFactionName is None and self.backgroundStatesMapping is not None:
            self.currentDownloadFactionName = list(self.backgroundStatesMapping.keys())[random.randint(0, len(self.backgroundStatesMapping) - 1)]
        self.buildGuiElements(self.layoutFile)
        self.progressWidget = self.getElementByName('progress')
        if self.backgroundStatesMapping is not None:
            bgState = self.backgroundStatesMapping.get(self.currentDownloadFactionName, 0)
            element = self.getElementByName('background')
            if element:
                element.guiItem.setState(bgState)
        for element in self.getAllElements():
            if hasattr(element, 'setBin'):
                element.setBin('gui-popup', 0)

        df = DialogFactory.getSingleton()
        if df:
            df.shadeWindow(withColor=Vec4(0, 0, 0, 1))
        self.activate()
        self.updateDownloadProgress()
        return

    def destroy(self):
        df = DialogFactory.getSingleton()
        if df:
            df.unShadeWindow()
        GuiBuilder.destroy(self)
        self.progressWidget = None
        Service.destroy(self)
        return

    def __flipPages(self):
        base.graphicsEngine.renderFrame()
        base.graphicsEngine.renderFrame()
        return

    def cancelClickHandler(self):
        if self.cancelCallback is not None:
            self.cancelCallback()
        return

    @handle('updateDownloadProgress')
    def updateDownloadProgress(self):
        httpDownloader = HttpDownloader.getSingleton()
        if httpDownloader is not None:
            progress = httpDownloader.getProgress(self.downloadID)
            timeLeft = httpDownloader.getTimeLeft(self.downloadID)
            if self.progressWidget is not None and progress is not None:
                self.progressWidget.updateFloatProgress(progress.toFloat())
            remainingTimeElement = self.getElementByName('remainingTime')
            if remainingTimeElement is not None:
                if timeLeft is None:
                    remainingTimeElement.hide()
                else:
                    remainingTimeElement.show()
                    remainingTimeElement.updateTextParams(remainingTime=self.__getTimeString(timeLeft))
            self.__flipPages()
        return

    @handle('download-failed')
    def downloadFailed(self, name):
        if self.downloadID is None or self.downloadID == name:
            self.msgBox(TextCatalog.getClienttext('downloadErrorMsg', decodeStringEscape=True), shadeScreen=False)
        return

    def closeMsgBox(self, buttonID=0):
        MsgBoxMixin.closeMsgBox(self, buttonID)
        self.cancelClickHandler()
        return

    def __getTimeString(self, time):
        if time > 3600:
            return '%0.2d:%0.2d:%0.2d' % (time / 3600, time % 3600 / 60, time % 3600 % 60)
        else:
            return '%0.2d:%0.2d' % (time / 60, time % 60)
        return

    def setWindowLayout(self, layoutFile):
        self.layoutFile = layoutFile
        return

    def loadBackgroundStatesData(self, data):
        self.backgroundStatesMapping = data
        return


# return  # was bare module-level return

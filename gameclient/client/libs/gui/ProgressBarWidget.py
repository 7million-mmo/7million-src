# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\ProgressBarWidget.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from panda3d.core import TextNode, Vec2, Vec3
import direct.gui.DirectGuiGlobals as DGG
from proto.gui.Frame import Frame
from proto.gui.Label import Label
from proto.gui.utilities import extractParams
from client.libs.minigames.core.ProgressBar import ProgressBar

class ProgressBarWidget(Frame):

    def __init__(self, name=None, fillTexIni=None, fillOffset=Vec2(0, 0), mouseOverAlpha=0.0, bar_color=None, **kwds):
        label_kwds = extractParams(kwds, 'label_')
        self.defaultText = label_kwds.get('text', '')
        self.mouseOverAlpha = mouseOverAlpha
        label_kwds['text'] = self.defaultText
        label_kwds['text_align'] = TextNode.ACenter
        label_kwds['textMayChange'] = 1
        label_kwds['relief'] = None
        self.showProgressOnMouseover = kwds.pop('showProgressOnMouseover', True)
        self.isWithin = False
        Frame.__init__(self, name=name, **kwds)
        self.initialiseoptions(ProgressBarWidget)
        width = self.getWidth() - 2 * fillOffset[0]
        self.progressBar = ProgressBar(fillTexIni, fillOffset, width)
        self.progressBar.reparentTo(self, 1)
        self.progress = None
        if bar_color is not None:
            self.setProgressBarColor(bar_color)
        self.label = Label(name=('%s_label' % name), **label_kwds)
        self.label.reparentTo(self, 2)
        if self.showProgressOnMouseover:
            self.bind(DGG.WITHIN, self.within)
            self.bind(DGG.WITHOUT, self.without)
        else:
            self.__setProgressText()
        return

    def destroy(self):
        self.progressBar = None
        if self.label is not None:
            self.label.destroy()
            self.label = None
        Frame.destroy(self)
        return

    def update(self, progress):
        self.progress = progress
        if self.progress:
            self.updateFloatProgress(self.progress.toFloat())
            if self.isWithin or not self.showProgressOnMouseover:
                self.__setProgressText()
        return

    def updateFloatProgress(self, floatProgress):
        if self.progressBar is not None:
            self.progressBar.update(floatProgress)
        return

    def setProgressBarColor(self, color):
        self.progressBar.frame.setColor(color)
        return

    def within(self, mouseWatcher):
        if self.progress:
            self.isWithin = True
            self.progressBar.frame.setAlphaScale(self.mouseOverAlpha)
            self.__setProgressText()
        return

    def __setProgressText(self):
        if self.progress:
            self.label['text'] = '%s/%s' % (self.progress.current, self.progress.maximum)
        else:
            self.label['text'] = ''
        return

    def without(self, mouseWatcher):
        self.isWithin = False
        self.progressBar.frame.setAlphaScale(1.0)
        self.label['text'] = self.defaultText
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\ScoreEnhancerProgressBarWidget.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from panda3d.core import TextNode, Vec2, Vec3
import direct.gui.DirectGuiGlobals as DGG
from direct.interval.LerpInterval import LerpFunc
from direct.gui.DirectGui import *
from proto.gui.Graphics2D import v2t3
from proto.gui.Frame import Frame
from proto.gui.Label import Label
from proto.framework.Configurable import Configurable
from proto.gui.utilities import extractParams
from proto.engine.TextureModel import TextureModel
from proto.engine.Font import Font
from proto.gui.Graphics2D import solidFrame
from proto.framework.TextCatalog import TextCatalog
from client.libs.minigames.core.ProgressBar import ProgressBar

class ScoreEnhancerProgressBarWidget(Frame, Configurable):

    def __init__(self, configPath, name=None, fillTexIni=None, **kwds):
        self.bonusLabel = None
        self.bonusTextLabel = None
        self.interval = None
        self.bonus = 0
        self.progress = 0
        self.fillTexIni = None
        self.progressGeom = None
        self.brightGeom = None
        self.barSize = None
        self.barPos = None
        self.labelPos = None
        self.brightBonusPos = Vec2(0, 0)
        Configurable.__init__(self, configPath)
        self.initialize()
        Frame.__init__(self, name=name, **kwds)
        self.initialiseoptions(ScoreEnhancerProgressBarWidget)
        if self.progressGeom:
            self.progressGeom.reparentTo(self)
        if self.brightGeom:
            self.brightGeom.reparentTo(self, -1)
            self.brightGeom.setPos(Vec3(self.brightBonusPos.getX(), 0, self.brightBonusPos.getY()))
            self.brightGeom.hide()
        if self.barSize:
            width = self.barSize.getY()
            self.progressBar = ProgressBar(self.fillTexIni, self.barPos, width)
            self.progressBar.frame.reparentTo(self.progressGeom, -1)
        self.bgFrame = solidFrame(self.barSize.getX(), self.barSize.getY(), pos=self.barPos, color=self.bgColor)
        if self.bgFrame:
            self.bgFrame.reparentTo(self.progressGeom, -3)
        self.label = Label(name=('%s_label' % name), **self.bonusLabel)
        if self.label:
            self.label.reparentTo(self.progressGeom, 1)
        self.textLabel = Label(name=('%s_label' % name), **self.bonusTextLabel)
        if self.textLabel:
            self.textLabel.reparentTo(self.progressGeom, 1)
            self.textLabel['text'] = TextCatalog.getClienttext('minigameScoreEnhancerProgressBonus')
            self.textLabel.hide()
        return

    def destroy(self):
        self.progressBar = None
        if self.label:
            self.label.destroy()
        self.label = None
        if self.textLabel:
            self.textLabel.destroy()
        self.textLabel = None
        if self.interval:
            self.interval.finish()
        Frame.destroy(self)
        return

    def resetBgFrameColor(self):
        self.bgFrame.setColor(self.bgColor)
        return

    def updateProgress(self, progress):
        self.progress = progress
        if progress is not None:
            self.progressBar.update(progress)
        return

    def updateBonus(self, bonus):
        self.bonus = int(bonus)
        if self.bonus > 0:
            self.label['text'] = str(self.bonus) + '%'
            self.brightGeom.show()
            self.label.show()
            self.textLabel.show()
        else:
            self.label['text'] = ''
            self.brightGeom.hide()
            self.label.hide()
            self.textLabel.hide()
        return

    def updateCountdown(self, bonus, remainingProgress, totalProgress):
        self.updateBonus(bonus)
        if self.interval:
            self.interval.finish()
        if remainingProgress > totalProgress:
            logging.error('ScoreEnhancerProgressBarWidget.updateCountdown: remainingProgress=%s > totalProgress=%s', remainingProgress, totalProgress)
        elif totalProgress == 0:
            self.progressBar.frame.hide()
        else:
            self.progressBar.frame.show()
            fromData = float(remainingProgress) / float(totalProgress)
            self.interval = LerpFunc(self.updateProgress, fromData=fromData, toData=0, duration=remainingProgress, blendType='noBlend', extraArgs=[], name=None)
            self.interval.start()
        return

    def setProgressBarColor(self, color):
        self.progressBar.frame.setColor(color)
        return

    def setBgColor(self, value):
        if value is not None:
            self.bgColor = value
        return

    def setBarGeom(self, data):
        self.fillTexIni = data
        return

    def getBarGeom(self):
        return self.fillTexIni

    def setProgressGeom(self, data):
        if data:
            self.progressGeom = TextureModel(data)
        return

    def getProgressGeom(self):
        return self.progressGeom

    def setBrightGeom(self, data):
        if data:
            self.brightGeom = TextureModel(data)
        return

    def setBrightBonusPos(self, value):
        self.brightBonusPos = value
        return

    def getBrightBonusPos(self):
        return self.brightBonusPos

    def getBrightGeom(self):
        return self.brightGeom

    def setBarPos(self, value):
        self.barPos = value
        return

    def getBarPos(self):
        return self.barPos

    def setLabelPos(self, value):
        self.labelPos = value
        return

    def getLabelPos(self):
        return self.labelPos

    def setBarSize(self, value):
        self.barSize = value
        return

    def getBarSize(self):
        return self.barSize

    def loadBonusLabelData(self, data):
        self.bonusLabel = data
        if 'text_font' in self.bonusLabel:
            self.bonusLabel['text_font'] = Font(self.bonusLabel['text_font']).getTextFont()
        if 'align' in self.bonusLabel:
            self.bonusLabel['text_align'] = {'center': (TextNode.ACenter), 'left': (TextNode.ALeft), 'right': (TextNode.ARight)}.get(str(self.bonusLabel.pop('align', None)).lower(), TextNode.ALeft)
        return

    def loadBonusTextLabelData(self, data):
        self.bonusTextLabel = data
        if 'text_font' in self.bonusTextLabel:
            self.bonusTextLabel['text_font'] = Font(self.bonusTextLabel['text_font']).getTextFont()
        if 'align' in self.bonusTextLabel:
            self.bonusTextLabel['text_align'] = {'center': (TextNode.ACenter), 'left': (TextNode.ALeft), 'right': (TextNode.ARight)}.get(str(self.bonusTextLabel.pop('align', None)).lower(), TextNode.ALeft)
        return


# return  # was bare module-level return

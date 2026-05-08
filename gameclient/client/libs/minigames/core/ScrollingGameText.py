# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\ScrollingGameText.pyo
# Compiled at: 2009-12-01 03:22:38
import os, glob, logging
from direct.interval.IntervalGlobal import Sequence, ivalMgr, Func
from panda3d.core import Vec2, Vec4, TextNode
from proto.framework.Configurable import Configurable
from proto.engine.Text import Text
from proto.engine.TextureModel import TextureModel
from proto.engine.Font import Font
from proto.gui.Graphics2D import v2t3
from proto.gui.Label import Label
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName, finishAllPendingIntervals

class ScrollingGameText(Configurable):

    def __init__(self, configPath):
        self.font = None
        self.size = 10
        self.alignment = TextNode.ACenter
        self.color = Vec4(1.0, 1.0, 1.0, 1.0)
        self.colorScale = None
        self.geom = None
        self.textPos = (0, 0)
        self.pos = Vec2(0, 0)
        self.inAnimation = None
        self.showAnimation = None
        self.outAnimation = None
        self.destroyInterval = SimpleInterval(buildIntervalName(self, 'destroy'), {'destroy': True})
        self.suffix = os.path.basename(configPath)
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def setFont(self, fontPath):
        self.font = Font(fontPath).getTextFont()
        return

    def getFont(self):
        return self.font

    def setSize(self, size):
        self.size = size
        return

    def getSize(self):
        return self.size

    def setGeom(self, configPath):
        self.geom = TextureModel(configPath)
        return

    def getGeom(self):
        return self.geom

    def setTextPos(self, textPos):
        self.textPos = textPos
        return

    def getTextPos(self):
        return self.textPos

    def setAlignment(self, align):
        if isinstance(align, str):
            align = align.lower()
        if align in Text.Alignment:
            self.alignment = Text.Alignment[align]
        return

    def getAlignment(self):
        return self.alignment

    def setColor(self, color):
        self.color = color
        return

    def getColor(self):
        return self.color

    def setColorScale(self, color):
        self.colorScale = color
        return

    def getColorScale(self):
        return self.colorScale

    def setPos(self, pos):
        self.pos = pos
        return

    def getPos(self):
        return self.pos

    def loadInData(self, data):
        self.inAnimation = SimpleInterval(buildIntervalName(self, 'in.' + self.suffix), data)
        return

    def loadOutData(self, data):
        self.outAnimation = SimpleInterval(buildIntervalName(self, 'out.' + self.suffix), data)
        return

    def loadShowData(self, data):
        self.showAnimation = SimpleInterval(buildIntervalName(self, 'show.' + self.suffix), data)
        return

    def interval(self, node):
        if self.inAnimation and self.outAnimation and self.showAnimation:
            return Sequence(Func(node.show), self.inAnimation.interval(node, next=self.showAnimation.interval(node, next=self.outAnimation.interval(node, next=self.destroyInterval.interval(node)))), name=buildIntervalName(self, self.suffix))
        else:
            return Sequence(self.destroyInterval.interval(node), name=buildIntervalName(self, self.suffix))
        return


class ScrollingGameTextManager(Configurable):

    def __init__(self, configPath):
        self.animations = {}
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def setAnimations(self, data):
        for filename in data:
            name = os.path.splitext(os.path.basename(filename))[0]
            self.animations[name] = ScrollingGameText(filename)

        return

    def finishAllPendingIntervals(self):
        ivalMgr.finishIntervalsMatching('ScrollingGameText*')
        return

    def getScrollingGameText(self, animName):
        return self.animations.get(animName, None)

    def display(self, animName, text, parent, priorty, pos=None, color=None):
        if animName in self.animations:
            animator = self.animations[animName]
            font = animator.getFont()
            size = animator.getSize()
            alignment = animator.getAlignment()
            geom = animator.getGeom()
            if not color:
                color = animator.getColor()
            text_pos = animator.getTextPos()
            if pos is None:
                pos = animator.getPos()
            label = Label(text=text, geom=geom, relief=None, textMayChange=False, pos=v2t3(pos), text_font=font, text_align=alignment, text_scale=(
             size, -size), text_pos=text_pos, text_fg=color)
            label.reparentTo(parent, priorty)
            label.setBin('gui-popup', 2)
            label.hide()
            animator.interval(label).start()
        else:
            logging.warning("ScrollingGameTextManager.display: couldn't display text '%s' (unknown animation '%s').", text, animName)
        return


# return  # was bare module-level return

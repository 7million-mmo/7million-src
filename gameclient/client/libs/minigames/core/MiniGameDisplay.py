# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\MiniGameDisplay.pyo
# Compiled at: 2009-12-01 03:22:38
from direct.gui.DirectGui import *
from panda3d.core import Vec2, Vec3, Vec4, TextNode
from proto.framework.Configurable import Configurable
from proto.engine.Text import Text
from proto.engine.Font import Font
from proto.gui.Graphics2D import emptyFrame, v2t3
from proto.engine.TextureModel import TextureModel

class MiniGameDisplay(Configurable):
    TEXT_FRAME = 1
    CONTAINER_FRAME = 2

    def __init__(self, configPath, frameType=TEXT_FRAME, section='Configuration'):
        self.priorty = None
        self.geom = None
        self.blinkGeom = None
        if frameType == MiniGameDisplay.TEXT_FRAME:
            self.frame = DirectLabel(text='', geom=self.geom, relief=None, sortOrder=1, textMayChange=True, text_align=TextNode.ACenter, text_fg=(1,
                                                                                                                                                  1,
                                                                                                                                                  1,
                                                                                                                                                  1), pos=Vec3(0, 0, 0))
        elif frameType == MiniGameDisplay.CONTAINER_FRAME:
            self.frame = emptyFrame(0, 0)
        else:
            self.frame = emptyFrame(0, 0)
            logging.warning("MiniGameDisplay.__init__: unknown frame type '%d' requested.", frameType)
        self.frame.setColorOff()
        Configurable.__init__(self, configPath, section=section)
        self.initialize()
        self._initializeGeom()
        return

    def _initializeGeom(self):
        if self.geom and self.frame:
            self.frame['geom'] = self.geom
        return

    def destroy(self):
        if self.frame:
            self.frame.destroy()
            self.frame = None
        return

    def reparentTo(self, parent, priority):
        self.priorty = priority
        if self.frame:
            self.frame.reparentTo(parent, priority)
        return

    def detachNode(self):
        if self.frame:
            self.frame.detachNode()
        return

    def stash(self):
        if self.frame:
            self.frame.stash()
        return

    def unstash(self):
        if self.frame:
            if self.priorty is None:
                self.frame.unstash()
            else:
                self.frame.unstash(self.priorty)
        return

    def show(self):
        if self.frame:
            self.frame.show()
        return

    def hide(self):
        if self.frame:
            self.frame.hide()
        return

    def setPos(self, pos):
        if self.frame:
            self.frame.setPos(*v2t3(pos))
        return

    def setTextPos(self, xpos, ypos):
        if self.frame:
            self.frame['text_pos'] = (
             xpos, ypos)
        return

    def getPos(self):
        if self.frame:
            pos = self.frame.getPos()
            return [pos[0], pos[2]]
        else:
            return
        return

    def setGeom(self, iniFile):
        self.geom = TextureModel(iniFile)
        return

    def setBlinkGeom(self, iniFile, xOffset=0, yOffset=0):
        self.blinkGeom = TextureModel(iniFile)
        self.blinkGeom.setPos(xOffset, 0, yOffset)
        return

    def setSize(self, size):
        if self.frame:
            self.frame['text_scale'] = (
             size, -size)
        return

    def setColor(self, color):
        if self.frame:
            self.frame['text_fg'] = color
        return

    def setFont(self, fontPath):
        font = Font(fontPath)
        if font.getTextFont():
            self.frame['text_font'] = font.getTextFont()
        return

    def setTextAlignment(self, align):
        if isinstance(align, str):
            align = align.lower()
        if align in Text.Alignment:
            self.frame['text_align'] = Text.Alignment[align]
        return

    def setText(self, text):
        if self.frame:
            self.frame['text'] = text
        return

    def getText(self):
        if self.frame:
            return self.frame['text']
        return

    def update(self, *args, **kw):
        raise NotImplementedError('MiniGameDisplay.update: abstract base class method not implemented')
        return

    def descibe(self, state):
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\Text.pyo
# Compiled at: 2009-12-01 03:22:48
import logging
from panda3d.core import NodePath, TextNode
from proto.framework.Configurable import Configurable
from proto.engine.Font import Font

class Text(NodePath, Configurable):
    Alignment = {'left': (TextNode.ALeft), 
       'right': (TextNode.ARight), 'center': (TextNode.ACenter), (TextNode.ALeft): (TextNode.ALeft), 
       (TextNode.ARight): (TextNode.ARight), (TextNode.ACenter): (TextNode.ACenter)}

    def __init__(self, configPath, section='Configuration'):
        NodePath.__init__(self, '')
        Configurable.__init__(self, configPath, section)
        self.__textNode = TextNode('TextBillboard')
        self.assign(self.attachNewNode(self.__textNode))
        self.setBillboardPointEye()
        self.setLightOff()
        self.setColorOff()
        self.setScale(0.0425)
        self.setPos(0, 0, 0)
        self.setColor(1.0, 1.0, 1.0, 1.0)
        self.setShadowColor(0.0, 0.0, 0.0, 1.0)
        self.setShadowOffset(0.08, 0.08)
        self.setTextAlignment('center')
        self.setText('')
        self.initialize()
        return

    def setEnabled(self, enabled):
        if enabled:
            self.show()
        else:
            self.hide()
        return

    def getShadowColor(self):
        return self.__textNode.getShadowColor()

    def setShadowColor(self, *color):
        self.__textNode.setShadowColor(*color)
        return

    def getColor(self):
        return self.__textNode.getTextColor()

    def setColor(self, *color):
        self.__textNode.setTextColor(*color)
        return

    def getShadowOffset(self):
        return self.__textNode.getShadow()

    def setShadowOffset(self, *offset):
        self.__textNode.setShadow(*offset)
        return

    def clearShadowColor(self):
        self.__textNode.clearShadowColor()
        return

    def clearShadow(self):
        self.__textNode.clearShadow()
        return

    def setFont(self, fontPath):
        font = Font(fontPath)
        if font:
            textFont = font.getTextFont()
            self.__textNode.setFont(textFont)
        else:
            logging.warning("Text: could not open font '%s'", fontName)
        return

    def getText(self):
        return self.__textNode.getText()

    def setText(self, text):
        self.__textNode.setText(text)
        return

    def getTextAlignment(self):
        return self.__textNode.getAlign()

    def getTextAlignmentName(self, align):
        for (k, v) in list(Text.Alignment.items()):
            if v == align and isinstance(k, str):
                return k

        return

    def setTextAlignment(self, align):
        if isinstance(align, str):
            align = align.lower()
        if align in Text.Alignment:
            self.__textNode.setAlign(Text.Alignment[align])
        else:
            logging.warning("Text: invalid alignment value '%s' specified", align)
        return


# return  # was bare module-level return

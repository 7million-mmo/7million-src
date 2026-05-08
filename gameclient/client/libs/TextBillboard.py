# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\TextBillboard.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from panda3d.core import TextNode, Vec2, Vec3, Vec4
from proto.framework.Configurable import Configurable
from proto.engine.Font import Font

class TextBillboard(Configurable):
    __alignDict = {'left': (TextNode.ALeft), 'right': (TextNode.ARight), 'center': (TextNode.ACenter)}

    def __init__(self, configPath, nodePath):
        self.__textNode = TextNode('TextBillboard')
        self.__nodePath = nodePath.attachNewNode(self.__textNode)
        self.__nodePath.setBillboardPointEye()
        self.__nodePath.setLightOff()
        self.__nodePath.setColorOff()
        self.setEnabled(True)
        self.setColor(Vec4(1, 1, 1, 1))
        self.setAlign('center')
        self.setTextsize(0.7)
        self.setPosition(Vec3(0, 0, 4.2))
        self.setFont(None)
        self.setText(u'')
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def setEnabled(self, enabled):
        if enabled:
            self.__nodePath.show()
        else:
            self.__nodePath.hide()
        return

    def setColor(self, color):
        self.__textNode.setTextColor(color)
        return

    def getColor(self):
        return self.__textNode.getTextColor()

    def setShadowColor(self, color):
        self.__textNode.setShadowColor(color)
        return

    def setTextsize(self, textSize):
        self.__nodePath.setScale(textSize)
        return

    def setPosition(self, position):
        self.__nodePath.setPos(position)
        return

    def setFont(self, font):
        if font:
            f = Font(font)
            tf = f.getTextFont()
            if tf:
                self.__textNode.setFont(tf)
        return

    def setText(self, text):
        self.__textNode.setText(text)
        return

    def setShadowOffset(self, offset):
        self.__textNode.setShadow(offset)
        return

    def setAlign(self, align):
        a = TextBillboard.__alignDict.get(align.lower(), None)
        if a:
            self.__textNode.setAlign(a)
        else:
            logging.warning('Invalid allignment specified: %s', align)
        return

    def reparentTo(self, nodePath):
        self.__nodePath.reparentTo(nodePath)
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\SimpleTextInterval.pyo
# Compiled at: 2009-12-01 03:22:38
from panda3d.core import Vec3, TextNode
from direct.gui.DirectGui import DirectLabel
from direct.interval.IntervalGlobal import Func, Sequence
from proto.engine.Font import Font
from client.libs.minigames.core.SimpleInterval import SimpleInterval

class SimpleTextInterval(SimpleInterval):

    def __init__(self, name, data):
        SimpleInterval.__init__(self, name, data)
        self.align = {'center': (TextNode.ACenter), 'left': (TextNode.ALeft), 'right': (TextNode.ARight)}.get(str(data.pop('align', None)).lower(), TextNode.ALeft)
        self.textSize = data.pop('textSize', 10)
        self.textFont = None
        fontPath = data.pop('textFont', None)
        if fontPath:
            self.textFont = Font(fontPath).getTextFont()
        return

    def intervalHoldingText(self, text, pos=Vec3(0, 0, 0), scale=10, **kwds):
        label = DirectLabel(text=text, geom=None, relief=None, textMayChange=False, pos=pos, scale=(
         self.textSize, 1, -self.textSize), text_font=self.textFont, text_align=self.align, **kwds)
        return Sequence(self.interval(label), Func(self.remove, label))

    def remove(self, node):
        node.destroy()
        node.removeNode()
        return


# return  # was bare module-level return

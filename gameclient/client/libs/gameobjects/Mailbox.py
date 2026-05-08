# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gameobjects\Mailbox.pyo
# Compiled at: 2009-12-01 03:22:34
from client.libs.gameobjects.GameObject import GameObject

class Mailbox(GameObject):

    def __init__(self, configPath):
        GameObject.__init__(self, configPath)
        self.setCursorOnMouseOver('use')
        self.setCursorOnMouseOverDisabled('use_disabled')
        return

    def onObjectAction(self):
        return


# return  # was bare module-level return

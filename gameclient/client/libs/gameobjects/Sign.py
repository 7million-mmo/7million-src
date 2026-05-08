# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gameobjects\Sign.pyo
# Compiled at: 2009-12-01 03:22:34
import sys, logging
from proto.engine.Entity import Entity
from client.libs.gameobjects.GameObject import GameObject

class Sign(GameObject):

    def __init__(self, configPath):
        GameObject.__init__(self, configPath)
        return

    def seralizeConfiguration(self):
        data = Entity.seralizeConfiguration(self)
        if self.getTextId() is not None:
            data['textId'] = int(self.getTextId())
        return data

    def getTooltipText(self):
        return str(self.getDescription())


# return  # was bare module-level return

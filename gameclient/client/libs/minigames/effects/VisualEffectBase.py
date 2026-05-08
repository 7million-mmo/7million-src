# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\VisualEffectBase.pyo
# Compiled at: 2009-12-01 03:22:36
from client.libs.minigames.core.MiniGameDisplay import MiniGameDisplay
from proto.engine.SoundSource import SoundSource
from proto.framework.TextCatalog import TextCatalog

class VisualEffectBase(MiniGameDisplay, SoundSource):

    def __init__(self, configPath):
        self.setEffectDescription('')
        MiniGameDisplay.__init__(self, configPath, frameType=MiniGameDisplay.CONTAINER_FRAME)
        return

    def apply(self, miniGame, slot, withSound, **kwds):
        descNodePath = miniGame.progressMessageManager.getAnimatedProgressMessage(self.effectDescription, TextCatalog.getClienttext, **kwds)
        descNodePath.reparentTo(miniGame.mainWindow)
        return

    def setEffectDescription(self, data):
        self.effectDescription = data
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\VisualGenericEffect.pyo
# Compiled at: 2009-12-01 03:22:36
from proto.framework.TextCatalog import TextCatalog
from client.libs.minigames.effects.VisualEffectBase import VisualEffectBase

class VisualGenericEffect(VisualEffectBase):

    def __init__(self, configPath):
        self.setGameTextName('')
        self.setEffectText('')
        VisualEffectBase.__init__(self, configPath)
        return

    def apply(self, miniGame, slot, withSound, **kwds):
        if withSound:
            self.playSound('apply')
        if slot:
            pos = slot.getPos() + slot.getDimensions() / 2
            miniGame.displayGameText(self.gameTextName, '', pos, slot.getParent())
        nameNodePath = miniGame.progressMessageManager.getAnimatedProgressMessage(self.effectText, TextCatalog.getClienttext)
        nameNodePath.reparentTo(miniGame.mainWindow)
        VisualEffectBase.apply(self, miniGame, slot, withSound, **kwds)
        return

    def setGameTextName(self, data):
        self.gameTextName = data
        return

    def setEffectText(self, data):
        self.effectText = data
        return


# return  # was bare module-level return

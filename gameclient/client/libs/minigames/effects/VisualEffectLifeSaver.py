# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\VisualEffectLifeSaver.pyo
# Compiled at: 2009-12-01 03:22:36
from panda3d.core import Vec4
from client.libs.minigames.effects.VisualGenericEffect import VisualGenericEffect
from client.libs.gui.gamegui.GameGUI import GameGUI
from proto.framework.TextCatalog import TextCatalog
import client.libs.globalObjects as globalObjects

class VisualEffectLifeSaver(VisualGenericEffect):

    def __init__(self, configPath):
        VisualGenericEffect.__init__(self, configPath)
        return

    def apply(self, miniGame, levels, players, slot, withSound=True):
        if withSound:
            self.playSound('apply')
        if slot:
            slotPos = slot.getPos() + slot.getDimensions() / 2
            gui = GameGUI.getSingleton()
            ufPositions = gui.getUnitFramePositions([player for player in players])
            if ufPositions:
                gameText = miniGame.scrollingGameTextManager.getScrollingGameText(self.gameTextName)
                anim = None
                startAnim = None
                if gameText:
                    anim = gameText.outAnimation
                    startAnim = gameText.inAnimation
                if anim:
                    oldEndPos = anim.endPos
                for (idx, pos) in enumerate(ufPositions):
                    mainWindowPos = miniGame.mainWindow.getRelativePoint(globalObjects.getUnitFrameParent(), pos)
                    if anim:
                        anim.endPos = mainWindowPos
                    if startAnim:
                        if idx:
                            startAnim.endColor = Vec4(1, 1, 1, 0)
                        else:
                            startAnim.endColor = Vec4(1, 1, 1, 1)
                    miniGame.displayGameText(self.gameTextName, '', slotPos, slot.getParent())

                if anim:
                    anim.endPos = oldEndPos
                nameNodePath = miniGame.progressMessageManager.getAnimatedProgressMessage(self.effectText, TextCatalog.getClienttext)
                nameNodePath.reparentTo(miniGame.mainWindow)
                descNodePath = miniGame.progressMessageManager.getAnimatedProgressMessage(self.effectDescription, TextCatalog.getClienttext, levels=levels)
                descNodePath.reparentTo(miniGame.mainWindow)
        return


# return  # was bare module-level return

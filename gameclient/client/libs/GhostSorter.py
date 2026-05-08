# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\GhostSorter.pyo
# Compiled at: 2009-12-01 03:22:38
from proto.framework.Runnable import Runnable
from proto.engine.CameraManager import CameraManager
from client.libs.PlayerCharacterRegistry import PlayerCharacterRegistry

class GhostSorter(Runnable):

    def __init__(self):
        Runnable.__init__(self)
        self.activate()
        return

    def tick(self, dt):
        pr = PlayerCharacterRegistry.getSingleton()
        camera = CameraManager.getSingleton().getActiveCamera()
        if pr and camera:
            transparentPlayersList = []
            for player in list(pr.values()):
                if player.isTransparent():
                    direction = camera.getPos() - player.getPos()
                    distance = direction.length()
                    transparentPlayersList.append((distance, player))

            if len(transparentPlayersList) > 0:
                transparentPlayersList.sort(reverse=True)
                drawOrder = 0
                for (distance, player) in transparentPlayersList:
                    player.setTransparentDrawOrder(drawOrder)
                    drawOrder = drawOrder + 1

        return


# return  # was bare module-level return

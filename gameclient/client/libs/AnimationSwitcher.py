# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\AnimationSwitcher.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.Configurable import Configurable
from proto.framework.Singleton import Singleton

class AnimationSwitcher(Configurable, Singleton):

    def __init__(self, configPath):
        self.animData = {}
        Singleton.__init__(self)
        Configurable.__init__(self, configPath)
        return

    def switchAnims(self, player, anim):
        if anim not in self.animData:
            logging.error('Warning: %s animation data not specified in AnimationSwitcher.ini' % anim)
        elif player and player.getAvatar():
            controller = player.getAvatar().getController()
            for item in self.animData[anim]:
                loader = getattr(controller, 'set' + item, None)
                if loader:
                    loader(self.animData[anim][item])

            if controller.isActivated():
                controller.deactivate()
                controller.activate()
        return

    def loadData(self, section, data):
        self.animData[section] = data
        return


# return  # was bare module-level return

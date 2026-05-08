# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\MusicManager.pyo
# Compiled at: 2009-12-01 03:22:27
import logging
from proto.framework.Configurable import Configurable
from proto.engine.SoundSource import SoundSource

class MusicManager(SoundSource, Configurable):

    def __init__(self, configPath):
        Configurable.__init__(self, configPath)
        self.initialize()
        self.playSound('song')
        return

    def destroy(self):
        self.stopSound('song')
        return


# return  # was bare module-level return

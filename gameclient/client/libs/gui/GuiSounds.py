# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\GuiSounds.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from direct.gui.DirectGuiGlobals import getDefaultRolloverSound, setDefaultClickSound, getDefaultClickSound
from proto.framework.Singleton import Singleton
from proto.framework.Configurable import Configurable
from proto.engine.SoundSource import SoundSource

class GuiSounds(Singleton, Configurable, SoundSource):

    def __init__(self, configPath):
        Singleton.__init__(self)
        Configurable.__init__(self, configPath)
        _r = getDefaultRolloverSound()
        if _r is not None:
            _r.setVolume(0)
        clickSound = self.getSound('click')
        if clickSound:
            setDefaultClickSound(clickSound)
        else:
            _c = getDefaultClickSound()
            if _c is not None:
                _c.setVolume(0)
        return

    def destroy(self):
        self.removeAllSounds()
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\SoundOptionsMenu.pyo
# Compiled at: 2009-12-01 03:22:27
from client.libs.gui.dialogs.OptionsMenu import OptionsMenu
from proto.framework.Configurable import Configurable
from proto.engine.SoundSource import SoundSource

class SoundOptionsMenu(OptionsMenu, Configurable, SoundSource):

    def __init__(self, configPath, gameOptions, closeCallback):
        Configurable.__init__(self, configPath)
        OptionsMenu.__init__(self, gameOptions, closeCallback)
        self.initialize()
        return

    def getLayoutFileName(self):
        return 'data/config/dialogs/soundOptionsMenu_Layout.ini'

    def getOptionValues(self):
        return [
         'enableSFX', 'volumeSFX', 'enableMusic', 'volumeMusic']

    def enableSoundChangedHandler(self, value):
        self.gameOptions.localSettings['enableSFX'] = value == 1
        self.gameOptions.setAudioOptions()
        return

    def soundVolumeReleaseHandler(self, value):
        self.playSound('soundFX')
        return

    def soundVolumeChangedHandler(self, value):
        self.gameOptions.localSettings['volumeSFX'] = value
        self.gameOptions.setAudioOptions()
        return

    def enableMusicChangedHandler(self, value):
        self.gameOptions.localSettings['enableMusic'] = value == 1
        self.gameOptions.setAudioOptions()
        return

    def musicVolumeChangedHandler(self, value):
        self.gameOptions.localSettings['volumeMusic'] = value
        self.gameOptions.setAudioOptions()
        return

    def cancelClickHandler(self):
        if self.wasValueChanged():
            self.revertChanges()
            self.gameOptions.setAudioOptions()
        self.doClose()
        return

    def okClickHandler(self):
        if self.wasValueChanged():
            self.gameOptions.setAudioOptions()
            self.gameOptions.localSettings.write()
        self.doClose()
        return


# return  # was bare module-level return

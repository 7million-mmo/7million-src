# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\GameOptions.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.Configurable import Configurable
from proto.engine.SoundManager import SoundManager

class GameOptions(Configurable):
    configPrcFile = 'data/config/config.prc'

    def __init__(self, configPath, localSettings):
        Configurable.__init__(self, configPath)
        self.localSettings = localSettings
        self.configPRCSettings = None
        return

    def setOptionsBeforePandaStart(self):
        self.configPRCSettings = self.__getSettingsFromConfigPRC(['load-display', 'fullscreen', 'win-size'])
        self.setVideoOptions()
        self.setInterfaceOptions()
        return

    def setOptionsAfterPandaStart(self):
        self.setAudioOptions()
        return

    def setInterfaceOptions(self):
        self.__getSetting('activeLanguage', True, self.__validationLanguage)
        self.__getSetting('enableTutorial', True, self.__validationTrueOrFalse)
        self.__getSetting('autoTrackLastAcceptedQuest', True, self.__validationTrueOrFalse)
        self.__getSetting('notifyFriendsStatus', True, self.__validationTrueOrFalse)
        return

    def setVideoOptions(self):
        displayDefault = None
        fullscreenDefault = None
        sizeDefault = None
        if self.configPRCSettings:
            displayDefault = self.configPRCSettings.get('load-display', None)
            if displayDefault is not None:
                if displayDefault.startswith('panda'):
                    displayDefault = displayDefault[5:]
                else:
                    displayDefault = None
            fullscreenDefault = self.configPRCSettings.get('fullscreen', None)
            if fullscreenDefault is not None:
                if fullscreenDefault.lower() == 't':
                    fullscreenDefault = True
                elif fullscreenDefault.lower() == 'f':
                    fullscreenDefault = False
                else:
                    fullscreenDefault = None
            sizeDefault = self.configPRCSettings.get('win-size', None)
            if sizeDefault is not None:
                sizes = sizeDefault.split(' ')
                sizeDefault = None
                if len(sizes) > 1:
                    try:
                        sizeDefault = (
                         int(sizes[0]), int(sizes[1]))
                    except:
                        sizeDefault = None

        display = self.__getSetting('display', displayDefault, self.__validationDisplay)
        fullscreen = self.__getSetting('fullscreen', fullscreenDefault, self.__validationTrueOrFalse)
        size = self.__getSetting('displaySize', sizeDefault)
        return

    def __validationDisplay(self, val):
        return val in ('dx8', 'dx9', 'gl')

    def __validationLanguage(self, val):
        return val in ('eng', 'ger')

    def __validationBetweenZeroAndOne(self, val):
        return val >= 0 and val <= 1

    def __validationTrueOrFalse(self, val):
        return val == True or val == False

    def __validationString(self, val):
        return type(val) == str

    def setAudioOptions(self):
        enableMusic = self.__getSetting('enableMusic', True, self.__validationTrueOrFalse)
        volumeMusic = 0
        if enableMusic:
            volumeMusic = self.__getSetting('volumeMusic', 0.1, self.__validationBetweenZeroAndOne)
        SoundManager.getSingleton().setMusicVolume(volumeMusic)
        enableSFX = self.__getSetting('enableSFX', True, self.__validationTrueOrFalse)
        volumeSFX = 0
        if enableSFX:
            volumeSFX = self.__getSetting('volumeSFX', 1.0, self.__validationBetweenZeroAndOne)
        SoundManager.getSingleton().setSoundEffectsVolume(volumeSFX)
        return

    def __getSetting(self, settingName, defaultFallback=None, validationCallback=None):
        if settingName in self.localSettings:
            val = self.localSettings.get(settingName)
            isOk = True
            if validationCallback is not None:
                isOk = validationCallback(val)
            if isOk:
                return val
            else:
                logging.warning('GameOptions: invalid value %s for option %s found in local settings. taking default value instead', val, settingName)
        if settingName in self.configuration:
            ret = self.configuration.get(settingName)
            self.localSettings[settingName] = ret
            return ret
        if defaultFallback is not None:
            self.localSettings[settingName] = defaultFallback
        logging.warning('GameOptions: no default setting for %s specified in %s, using %s', settingName, self.path, defaultFallback)
        return defaultFallback

    def __getOptionPairFromLine(self, line):
        if line:
            l = line.replace('\t', ' ').strip()
            splitList = l.split(' ', 1)
            if len(splitList) > 0:
                if len(splitList) == 1:
                    splitList.append('')
                else:
                    splitList[1] = splitList[1].strip()
                return splitList
        return

    def __getSettingsFromConfigPRC(self, settingNameList):
        ret = {}
        f = None
        try:
            f = open(GameOptions.configPrcFile, 'r')
            for line in f:
                if isinstance(line, bytes):
                    line = line.decode('utf-8', errors='replace')
                optionPair = self.__getOptionPairFromLine(line)
                if optionPair is not None:
                    if optionPair[0] in settingNameList:
                        ret[optionPair[0]] = optionPair[1]

        except:
            logging.error('__getSettingsFromConfigPRC could not read %s', GameOptions.configPrcFile)

        if f is not None:
            f.close()
        return ret


# return  # was bare module-level return

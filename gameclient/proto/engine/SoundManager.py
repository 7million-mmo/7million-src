# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\SoundManager.pyo
# Compiled at: 2009-12-01 03:22:48
import logging
from proto.framework.Singleton import Singleton
from proto.framework.fileUtilities import pathExists

class SoundManager(Singleton):

    def __init__(self):
        Singleton.__init__(self)
        self.__soundOff = False
        self.__soundSources = {}
        return

    def destroy(self):
        for id in self.__soundSources:
            self.unregister(id)

        self.__soundSources = {}
        return

    def __destroySound(self, sounds, name):
        if name in sounds:
            del sounds[name]
        return

    def isSoundOff(self):
        return self.__soundOff

    def setSoundOff(self, soundOff):
        self.__soundOff = soundOff
        if soundOff:
            for sounds in list(self.__soundSources.values()):
                for (soundObj, soundPos) in list(sounds.values()):
                    soundObj.stop()

        return

    def pauseAll(self):
        for id in self.__soundSources:
            sounds = self.__soundSources[id]
            for name in sounds:
                self.pause(id, name)

        return

    def resumeAll(self):
        for id in self.__soundSources:
            sounds = self.__soundSources[id]
            for name in sounds:
                self.resume(id, name)

        return

    def register(self, id, name, filename):
        if pathExists(filename):
            if id not in self.__soundSources:
                self.__soundSources[id] = {}
            sounds = self.__soundSources[id]
            self.__destroySound(sounds, name)
            sounds[name] = (loader.loadSfx(filename), -1)
        else:
            logging.error("%s.load: could not find '%s'", self.__class__.__name__, filename)
        return

    def unregister(self, id, name=None):
        if id in self.__soundSources:
            if name is None:
                sounds = self.__soundSources[id]
                for name in list(sounds.items()):
                    sounds[name] = None

                del self.__soundSources[id]
            else:
                self.__destroySound(self.__soundSources[id], name)
        return

    def registerMusic(self, id, name, filename):
        if pathExists(filename):
            if id not in self.__soundSources:
                self.__soundSources[id] = {}
            sounds = self.__soundSources[id]
            self.__destroySound(sounds, name)
            sounds[name] = (loader.loadMusic(filename), -1)
        else:
            logging.error("%s.load: could not find '%s'", self.__class__.__name__, filename)
        return

    def setMusicVolume(self, volume):
        base.musicManager.setVolume(volume)
        return

    def setSoundEffectsVolume(self, volume):
        for i in range(len(base.sfxManagerList)):
            if base.sfxManagerIsValidList[i]:
                base.sfxManagerList[i].setVolume(volume)

        return

    def enableMusic(self, bEnableMusic):
        base.enableMusic(bEnableMusic)
        return

    def enableSoundEffects(self, bEnableMusic):
        base.enableSoundEffects(bEnableMusic)
        return

    def pause(self, id, name):
        if id in self.__soundSources:
            sounds = self.__soundSources[id]
            if name in sounds:
                (soundObj, soundPos) = sounds[name]
                if soundObj.status() == 2:
                    sounds[name] = (
                     soundObj, soundObj.getTime())
                    soundObj.stop()
        return

    def resume(self, id, name):
        if id in self.__soundSources:
            sounds = self.__soundSources[id]
            if name in sounds:
                (soundObj, soundPos) = sounds[name]
                if soundPos != -1:
                    soundObj.setTime(soundPos)
                    sounds[name] = (
                     soundObj, -1)
        return

    def getSound(self, id, name):
        if id in self.__soundSources:
            sounds = self.__soundSources[id]
            if name in sounds:
                (soundObj, soundPos) = sounds[name]
                return soundObj
        return

    def copySounds(self, id, toID):
        if id in self.__soundSources:
            sounds = self.__soundSources[id]
            if toID not in self.__soundSources:
                self.__soundSources[toID] = {}
            self.__soundSources[toID].update(sounds)
        return

    def __getattr__(self, key):
        return (lambda *args: self.__delegateToAudioObject(key, *args))

    def __delegateToAudioObject(self, funcName, id, name, *args):
        if not self.__soundOff:
            if id in self.__soundSources:
                sounds = self.__soundSources[id]
                if name in sounds:
                    (soundObj, soundPos) = sounds[name]
                    func = getattr(soundObj, funcName)
                    return func(*args)
        return


# return  # was bare module-level return

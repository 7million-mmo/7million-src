# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\SoundSource.pyo
# Compiled at: 2009-12-01 03:22:48
from proto.engine.SoundManager import SoundManager

class SoundSource:
    BAD = 0
    READY = 1
    PLAYING = 2

    def getSound(self, name):
        return SoundManager.getSingleton().getSound(id(self), name)

    def playSound(self, name):
        if hasattr(self, 'defaultVolume'):
            volume = self.defaultVolume.get(name, None)
            if volume:
                soundObj = self.getSound(name)
                if soundObj:
                    soundObj.setVolume(volume)
        SoundManager.getSingleton().play(id(self), name)
        return

    def stopSound(self, name):
        SoundManager.getSingleton().stop(id(self), name)
        return

    def pauseSound(self, name):
        SoundManager.getSingleton().pause(id(self), name)
        return

    def resumeSound(self, name):
        SoundManager.getSingleton().resume(id(self), name)
        return

    def setSoundLoop(self, name, flag):
        SoundManager.getSingleton().setLoop(id(self), name, flag)
        return

    def setSoundLoopCount(self, name, n):
        SoundManager.getSingleton().setLoopCount(id(self), name, n)
        return

    def getSoundStatus(self, name):
        return SoundManager.getSingleton().status(id(self), name)

    def isSoundPlaying(self, name):
        return self.getSoundStatus(name) == SoundSource.PLAYING

    def isSoundReady(self, name):
        return self.getSoundStatus(name) == SoundSource.READY

    def isSoundBad(self, name):
        return self.getSoundStatus(name) == SoundSource.BAD

    def addSound(self, name, filename):
        SoundManager.getSingleton().register(id(self), name, filename)
        return

    def addMusic(self, name, filename):
        SoundManager.getSingleton().registerMusic(id(self), name, filename)
        return

    def removeSound(self, name):
        SoundManager.getSingleton().unregister(id(self), name)
        return

    def removeAllSounds(self):
        SoundManager.getSingleton().unregister(id(self))
        return

    def copySounds(self, toObject):
        SoundManager.getSingleton().copySounds(id(self), id(toObject))
        if hasattr(self, 'defaultVolume'):
            if not hasattr(toObject, 'defaultVolume'):
                toObject.defaultVolume = {}
            toObject.defaultVolume.update(self.defaultVolume)
        return

    def loadSoundData(self, data):
        self.defaultVolume = {}
        for (name, param) in list(data.items()):
            if type(param) == type(''):
                self.addSound(name, param)
            elif type(param) == tuple:
                self.addSound(name, param[0])
                soundObj = self.getSound(param[0])
                self.defaultVolume[name] = param[1]
                if soundObj:
                    soundObj.setVolume(param[1])
                    if len(param) > 1:
                        soundObj.setLoop(param[2])
            else:
                logging.error('%s.loadSoundData unknown %s type', self.__class__.__name__, param)

        return

    def loadMusicData(self, data):
        self.defaultVolume = {}
        for (name, param) in list(data.items()):
            if type(param) == type(''):
                self.addMusic(name, param)
            elif type(param) == tuple:
                self.addMusic(name, param[0])
                soundObj = self.getSound(param[0])
                self.defaultVolume[name] = param[1]
                if soundObj:
                    soundObj.setVolume(param[1])
                    if len(param) > 1:
                        soundObj.setLoop(param[2])
            else:
                logging.error('%s.loadMusicData unknown %s type', self.__class__.__name__, param)

        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\interfacehacker\InterfaceHackerCharacterAnimations.pyo
# Compiled at: 2009-12-01 03:22:38
from proto.framework.Configurable import Configurable
from direct.interval.IntervalGlobal import Sequence, Func, Wait
from itertools import zip_longest

class InterfaceHackerCharacterAnimations(Configurable):

    def __init__(self, configPath):
        self.characterMappings = {}
        self.characterScreens = {}
        self.rawCharacterScreens = {}
        self.characterAnimations = {}
        self.characterAnimationIntervals = {}
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def destroy(self):
        self.characterMappings = {}
        self.characterScreens = {}
        self.rawCharacterScreens = {}
        self.characterAnimations = {}
        self.characterAnimationIntervals = {}
        return

    def initializeAnimations(self, backgroundGrid):
        for characterScreen in self.rawCharacterScreens:
            self.characterScreens[characterScreen] = []
            for line in self.rawCharacterScreens[characterScreen].split('\n'):
                for char in line:
                    self.characterScreens[characterScreen].append(self.characterMappings[char])

        for animation in self.characterAnimations:
            characterAnimationInterval = []
            for (screen, timeout) in zip_longest(self.characterAnimations[animation][::2], self.characterAnimations[animation][1::2]):
                characterAnimationInterval.append(Sequence(Func(backgroundGrid.setAllCellStates, self.characterScreens[screen]), Wait(timeout / 1000.0)))

            self.characterAnimationIntervals[animation] = characterAnimationInterval

        return

    def loadCharacterMappingsData(self, data):
        for char in data:
            self.characterMappings[data[char]] = int(char)

        return

    def loadCharacterScreensData(self, data):
        self.rawCharacterScreens = data
        return

    def loadCharacterAnimationsData(self, data):
        self.characterAnimations = data
        return


# return  # was bare module-level return

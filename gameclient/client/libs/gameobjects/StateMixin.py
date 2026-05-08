# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gameobjects\StateMixin.pyo
# Compiled at: 2009-12-01 03:22:34
import os, logging

class StateMixin:
    STATES = {0: 'closed', 1: 'opened'}

    def __init__(self, changePicking):
        self.__changePicking = changePicking
        self.__visualState = 0
        self.__isActive = True
        return

    def setVisualState(self, state):
        self.__visualState = state
        self.__updateVisualState()
        return

    def updateState(self, on):
        if self.questRelevance == -1:
            self.setPickable(False)
        elif self.questRelevance == 0:
            if self.__changePicking:
                self.setPickable(on)
        else:
            self.setPickable(on)
        self.setVisualState(not on)
        self.__isActive = on == True
        return

    def isActive(self):
        return self.__isActive

    def __getNumVisualStates(self):
        numStates = 0
        model = self.getModel()
        if model:
            switch = model.find('**/+SwitchNode')
            if switch is not None and not switch.isEmpty():
                numStates = switch.node().getNumChildren()
        return numStates

    def toggleVisualState(self):
        if self.__visualState < self.__getNumVisualStates() - 1:
            self.setVisualState(self.__visualState + 1)
        else:
            self.setVisualState(0)
        return

    def __updateVisualState(self):
        model = self.getModel()
        if model:
            switch = model.find('**/+SwitchNode')
            if switch is not None and not switch.isEmpty():
                if self.__visualState >= 0 and self.__visualState < switch.node().getNumChildren():
                    switch.node().setVisibleChild(self.__visualState)
                else:
                    logging.warning('visualState index out of range - not switching model')
        return


# return  # was bare module-level return

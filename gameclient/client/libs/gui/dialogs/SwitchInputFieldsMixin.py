# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\SwitchInputFieldsMixin.pyo
# Compiled at: 2009-12-01 03:22:27
import logging

class SwitchInputFieldsMixin:

    def __init__(self):
        self.switchableInputElements = []
        return

    def switchInputByTabHandler(self, currentElementName):
        for idx in range(len(self.switchableInputElements)):
            if currentElementName == self.switchableInputElements[idx]:
                newIdx = idx + 1
                if newIdx == len(self.switchableInputElements):
                    newIdx = 0
                elem = self.getElementByName(self.switchableInputElements[idx])
                elem['focus'] = 0
                elem = self.getElementByName(self.switchableInputElements[newIdx])
                elem['focus'] = 1

        return

    def setSwitchableInputElements(self, data):
        self.switchableInputElements = data
        return


# return  # was bare module-level return

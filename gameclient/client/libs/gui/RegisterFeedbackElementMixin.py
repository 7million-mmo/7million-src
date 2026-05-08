# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\RegisterFeedbackElementMixin.pyo
# Compiled at: 2009-12-01 03:22:30
import logging, direct.gui.DirectGuiGlobals as DGG
from proto.gui.utilities import isCursorHidden

class RegisterFeedbackElementMixin:

    def __init__(self, withinFunc=None, withoutFunc=None, bindingElement=None):
        if bindingElement is None:
            bindingElement = self
        self.withinFunc = withinFunc
        self.withoutFunc = withoutFunc
        bindingElement.bind(DGG.WITHIN, self.baseWithin)
        bindingElement.bind(DGG.WITHOUT, self.baseWithout)
        return

    def destroy(self):
        self.withinFunc = None
        self.withoutFunc = None
        return

    def baseWithin(self, *args):
        if not isCursorHidden():
            if callable(self.withinFunc):
                self.withinFunc(*args)
            messenger.send('registerFeedbackElement', [self])
        return

    def baseWithout(self, *args):
        if not isCursorHidden():
            if callable(self.withoutFunc):
                self.withoutFunc(*args)
            messenger.send('unregisterFeedbackElement', [self])
        return

    def getDebugInfo(self):
        return ''


# return  # was bare module-level return

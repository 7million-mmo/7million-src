# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gameobjects\GameObjectEventFilter.pyo
# Compiled at: 2009-12-01 03:22:34
import logging
from proto.framework.Singleton import Singleton
from proto.framework.Service import Service, handle

class GameObjectEventFilter(Service, Singleton):

    def __init__(self):
        Singleton.__init__(self)
        Service.__init__(self, 'ClickableGameObjectEventFilter')
        self.activate()
        return

    @handle(('pickerObjectUnselect', 'onMouseUnselect'), ('pickerObjectSelect', 'onMouseSelect'), ('pickerObjectClick',
                                                                                                   'onMouseClick'), ('pickerMouseEnter',
                                                                                                                     'onMouseEnter'), ('pickerMouseLeave',
                                                                                                                                       'onMouseLeave'), (
     'pickerMouseOver', 'onMouseOver', True), (
     'pickerObjectAction', 'onDistanceBasedObjectAction', True))
    def forwardCall(self, object, hitPosition, methodName, needsHitPosition=False):
        func = getattr(object, methodName, None)
        if func:
            if needsHitPosition:
                func(hitPosition)
            else:
                func()
        return


# return  # was bare module-level return

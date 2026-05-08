# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\AttributeStateIcon.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from proto.gui.Frame import Frame
from proto.gui.OrderedGeom import OrderedGeom
from proto.framework.Configurable import Configurable
from proto.framework.pcast import cast

class AttributeStateIconBase(Frame):

    def __init__(self, name=None, **kwds):
        Frame.__init__(self, name=name, geom=self.stateDict.get(self.initialValue, None), relief=None, **kwds)
        self.initialiseoptions(AttributeStateIconBase)
        return

    def update(self, state):
        geom = self.stateDict.get(state, None)
        self['geom'] = geom
        self.initialiseoptions(AttributeStateIconBase)
        return

    def initialize(self):
        Configurable.initialize(self)
        if self.stateDictData is not None:
            for (key, value) in list(self.stateDictData.items()):
                castedKey = cast(key)
                self.stateDict[castedKey] = OrderedGeom(value, self.geomOrder).asTuple()

        return

    def __isStateValid(self, state):
        return self['geom'] and len(self['geom']) > state

    def getItemState(self):
        return self.guiItem.getState()

    def setItemState(self, state):
        if self.__isStateValid(state):
            self.guiItem.setState(state)
        return


class AttributeStateIconClone(AttributeStateIconBase):

    def __init__(self, attributeStateIcon, name=None, **kwds):
        self.frameKwds = attributeStateIcon.frameKwds
        self.stateDict = attributeStateIcon.stateDict
        self.stateDictData = attributeStateIcon.stateDictData
        self.initialValue = attributeStateIcon.initialValue
        self.geomOrder = attributeStateIcon.geomOrder
        AttributeStateIconBase.__init__(self, name, **self.frameKwds)
        self.initialiseoptions(AttributeStateIconClone)
        return

    def update(self, state):
        AttributeStateIconBase.update(self, state)
        self.initialiseoptions(AttributeStateIconClone)
        return


class AttributeStateIcon(AttributeStateIconBase, Configurable):

    def __init__(self, name=None, configPath='', **kwds):
        self.frameKwds = kwds
        self.stateDict = {}
        self.stateDictData = None
        self.initialValue = None
        self.geomOrder = None
        Configurable.__init__(self, configPath)
        self.initialize()
        AttributeStateIconBase.__init__(self, name, **self.frameKwds)
        self.initialiseoptions(AttributeStateIcon)
        return

    def update(self, state):
        AttributeStateIconBase.update(self, state)
        self.initialiseoptions(AttributeStateIcon)
        return

    def setInitialValue(self, data):
        self.initialValue = data
        return

    def setGeomOrder(self, data):
        self.geomOrder = cast(data)
        return

    def loadStateDictData(self, data):
        self.stateDictData = data
        return


# return  # was bare module-level return

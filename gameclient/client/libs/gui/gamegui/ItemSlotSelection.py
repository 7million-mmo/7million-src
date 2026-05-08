# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\ItemSlotSelection.pyo
# Compiled at: 2009-12-01 03:22:30
from proto.framework.Configurable import Configurable
from client.libs.gui.gamegui.ItemSlotSelectionStates import MOUSE_OVER, SELECT, SELECT_MO, CLICK
from client.libs.minigames.core.MiniGameCellFactory import MiniGameCellFactory

class ItemSlotSelection(Configurable):
    state2key = {MOUSE_OVER: 'mouseOver', SELECT: 'select', 
       SELECT_MO: 'selectMO', 
       CLICK: 'click'}

    def __init__(self, configPath):
        self.slotClasses = {}
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def loadData(self, section, data):
        geoms = MiniGameCellFactory(None)
        geoms.loadCellsData(data)
        geoms.loadGeometry()
        self.slotClasses[section] = geoms
        return

    def getSelection(self, slotClass, slotState):
        result = None
        if slotClass not in self.slotClasses:
            slotClass = 'Default'
        geoms = self.slotClasses.get(slotClass, None)
        if geoms:
            key = self.state2key.get(slotState, None)
            geomTuple = geoms.getCellByName(key)
            if geomTuple:
                result = geomTuple[0]
        return result


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\codecracker\BejeweledGrid.pyo
# Compiled at: 2009-12-01 03:22:36
from client.libs.minigames.core.Grid import Grid
from client.libs.minigames.codecracker.BejeweledSpecialCell import BejeweledSpecialCell
from client.libs.minigames.codecracker.BejeweledCellClassFactory import BejeweledCellClassFactory

class BejeweledGrid(Grid):

    def __init__(self, width, height, cellSizeX, cellSizeY, cellFactory, gridFrame):
        Grid.__init__(self, width, height, cellSizeX, cellSizeY, cellFactory, gridFrame)
        return

    def destroy(self):
        if self.bcf:
            self.bcf.destroy()
        Grid.destroy(self)
        return

    def setCellClass(self):
        self.bcf = BejeweledCellClassFactory('data/config/minigames/CodeCracker/CellClassFactory.ini')
        self.cellClass = self.bcf.produceCell
        return


# return  # was bare module-level return

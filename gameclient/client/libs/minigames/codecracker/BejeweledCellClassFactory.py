# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\codecracker\BejeweledCellClassFactory.pyo
# Compiled at: 2009-12-01 03:22:36
from proto.framework.Configurable import Configurable
from proto.gui.OrderedGeom import OrderedGeom
from client.libs.minigames.codecracker.BejeweledCell import BejeweledCell
from client.libs.minigames.codecracker.BejeweledSpecialCell import BejeweledSpecialCell
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName, finishAllPendingIntervals

class BejeweledCellClassFactory(Configurable):

    def __init__(self, configPath):
        self.setRemoveWaitNormal(0)
        self.setRemoveWaitAfterStage(0)
        self.setRemoveSortOrder(1)
        self.stoneShadow = None
        self.shadowIntervalMaker = None
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def destroy(self):
        if self.stoneShadow:
            self.stoneShadow.removeNode()
        return

    def produceCell(self, geom, stoneType, cellIndex, position, parentNode, clickCallback=None, rightClickCallback=None, withinCallback=None, withoutCallback=None, **kwds):
        if stoneType < 8:
            cell = BejeweledCell(geom, stoneType, cellIndex, position, parentNode, clickCallback=clickCallback, rightClickCallback=rightClickCallback, withinCallback=withinCallback, withoutCallback=withoutCallback, **kwds)
        else:
            cell = BejeweledSpecialCell(geom, stoneType, cellIndex, position, parentNode, clickCallback=clickCallback, rightClickCallback=rightClickCallback, withinCallback=withinCallback, withoutCallback=withoutCallback, **kwds)
        cell.setParameters(self.removeWaitNormal, self.removeWaitAfterStage, self.removeSortOrder, self.removeIntervalMaker, self.stoneShadow, self.shadowIntervalMaker)
        return cell

    def setRemoveWaitNormal(self, data):
        self.removeWaitNormal = data
        return

    def setRemoveWaitAfterStage(self, data):
        self.removeWaitAfterStage = data
        return

    def setRemoveSortOrder(self, data):
        self.removeSortOrder = data
        return

    def setStoneShadow(self, data):
        self.stoneShadow = OrderedGeom(data).geom
        return

    def loadRemoveIntervalData(self, data):
        self.removeIntervalMaker = SimpleInterval(buildIntervalName(self, 'removeInterval'), data)
        return

    def loadShadowIntervalData(self, data):
        self.shadowIntervalMaker = SimpleInterval(buildIntervalName(self, 'shadowInterval'), data)
        return


# return  # was bare module-level return

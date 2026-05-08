# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\VisualEffectDeepScan.pyo
# Compiled at: 2009-12-01 03:22:36
from panda3d.core import Vec2
from direct.interval.FunctionInterval import Func
from direct.interval.FunctionInterval import Wait
from direct.interval.MetaInterval import Sequence
from direct.interval.MetaInterval import Parallel
from proto.engine.TextureModel import TextureModel
from client.libs.minigames.effects.VisualEffectBase import VisualEffectBase
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName

class VisualEffectDeepScan(VisualEffectBase):

    def __init__(self, configPath):
        self.timeOffset = 0.2
        self.scanGeom = None
        self.geomAnimationIntervalMaker = None
        self.geomInterval = None
        VisualEffectBase.__init__(self, configPath)
        return

    def setTimeOffset(self, timeOffset):
        self.timeOffset = timeOffset
        return

    def setScanGeom(self, scanGeomIni):
        self.scanGeom = TextureModel(scanGeomIni)
        return

    def loadEffectAnimationIntervalData(self, data):
        self.geomAnimationIntervalMaker = SimpleInterval(buildIntervalName(self, 'effectAnim'), data)
        return

    def setScanToCell(self, cell):
        if self.scanGeom:
            self.scanGeom.reparentTo(cell.getParent(), 2)
            self.scanGeom.setPos(cell.getPos())
            if self.geomAnimationIntervalMaker and self.geomInterval is None:
                self.geomInterval = self.geomAnimationIntervalMaker.interval(self.scanGeom)
                self.geomInterval.loop()
        return

    def resetScan(self):
        if self.geomInterval:
            self.geomInterval.finish()
            self.geomInterval = None
        if self.scanGeom:
            self.scanGeom.detachNode()
        return

    def apply(self, game, func, changeList, centerIndex, withSound=True):
        cellList = []
        sequenceList = []
        centerPos = Vec2(*game.grid.indexToXY(centerIndex))
        for cellIndex in changeList:
            pos = Vec2(*game.grid.indexToXY(cellIndex))
            cell = game.grid[cellIndex]
            if cell:
                cellList.append(cell)
                dist = pos - centerPos
                waitTime = dist.length() * self.timeOffset
                (squNodePath, duration) = cell.switchToAnimState(18, False, False)
                squNode = squNodePath.node()
                squNode.stop()
                squNodePath.hide()
                sequenceList.append(Sequence(Wait(waitTime), Func(squNodePath.show), Func(squNode.play), Wait(duration), Func(squNodePath.removeNode)))

        self.setScanToCell(game.grid[centerIndex])
        if self.scanGeom:
            centerCell = game.grid[centerIndex]
            self.scanGeom.reparentTo(centerCell.getParent(), 2)
            self.scanGeom.setPos(centerCell.getPos())
            if self.geomAnimationIntervalMaker:
                self.geomInterval = self.geomAnimationIntervalMaker.interval(self.scanGeom)
                self.geomInterval.loop()
        if withSound:
            return Sequence(Func(self.playSound, 'apply'), Parallel(*sequenceList), Func(self.finished, func, cellList))
        else:
            return Sequence(Parallel(*sequenceList), Func(self.finished, func, cellList))
        return

    def changeCell(self, game, cell, newType):
        cell.changeType(newType, game.grid.cellFactory.cells[newType])
        return

    def finished(self, func, cellList):
        if func:
            func.start()
        self.resetScan()
        return


# return  # was bare module-level return

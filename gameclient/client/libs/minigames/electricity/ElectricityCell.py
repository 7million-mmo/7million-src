# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\electricity\ElectricityCell.pyo
# Compiled at: 2009-12-01 03:22:36
from panda3d.core import TextureStage, TextureAttrib, DepthWriteAttrib, TransparencyAttrib
from panda3d.core import Vec2, Vec3
from direct.interval.LerpInterval import LerpPosInterval
from direct.interval.IntervalGlobal import *
from client.libs.minigames.core.MiniGameCell import MiniGameCell

class ElectricityCell(MiniGameCell):

    def __init__(self, geom, stoneType, index, stoneGroupID, stonePins, cellSizeX, cellSizeY, position, parentNode, clickCallback=None, rightClickCallback=None, withinCallback=None, withoutCallback=None, **kwds):
        self.movable = stoneGroupID == 1
        self.stoneGroupID = stoneGroupID
        self.stonePins = stonePins
        self.cellSizeX = cellSizeX
        self.cellSizeY = cellSizeY
        MiniGameCell.__init__(self, geom, stoneType, index, position, parentNode, clickCallback=clickCallback, rightClickCallback=rightClickCallback, withinCallback=withinCallback, withoutCallback=withoutCallback, sortOrder=2, **kwds)
        self.initialiseoptions(ElectricityCell)
        self.animInterval = None
        self.flowAnimInterval = None
        self.setTransparency(TransparencyAttrib.MAlpha)
        self.flowGeom = None
        self.setFlowTexture = None
        self.numFlowTypes = 0
        self.flowAnimFinishCallback = None
        self.animScale = None
        self.startPin = None
        self.endPin = None
        self.flown = False
        self.destroyed = False
        self.flowPositions = None
        self.flowHeadGeomScale = None
        self.animDelta = None
        return

    def isEmpty(self):
        return self.stoneType == 0

    def isFlown(self):
        return self.flown

    def destroy(self):
        self.destroyed = True
        MiniGameCell.destroy(self)
        if self.animInterval:
            self.animInterval.finish()
            self.animInterval = None
        if self.flowAnimInterval:
            self.flowAnimInterval.finish()
            self.flowAnimInterval = None
        return

    def isCurved(self):
        return self.stonePins in (3, 6, 12, 9)

    def isStraight(self):
        return self.stonePins in (5, 10)

    def isFuse(self):
        return self.stoneGroupID == 2

    def isStart(self):
        return self.stoneGroupID == 3

    def isEnd(self):
        return self.stoneGroupID == 4

    def isMovable(self):
        return self.movable

    def highlight(self, on):
        if not self.destroyed and not self.isEmpty():
            MiniGameCell.highlight(self, on)
        return

    def rotate(self, direction):
        if self.isEmpty():
            return
        else:
            stonePins = self.stonePins
            carryOver = False
            if direction:
                if stonePins & 8:
                    carryOver = True
                stonePins = stonePins << 1
                if carryOver:
                    stonePins = stonePins + 1 - 16
            elif stonePins & 1:
                carryOver = True
            stonePins = stonePins >> 1
            if carryOver:
                stonePins += 8
            return self.encodeGroupIDAndPins(self.stoneGroupID, stonePins)
        return

    def getEncoding(self, stoneGroupID=None, stonePins=None):
        if not stoneGroupID:
            stoneGroupID = self.stoneGroupID
        if not stonePins:
            stonePins = self.stonePins
        if self.isEmpty():
            return 0
        elif self.flown:
            return self.encodeGroupIDAndPins(stoneGroupID, stonePins) + 128
        else:
            return self.encodeGroupIDAndPins(stoneGroupID, stonePins)
        return

    def encodeGroupIDAndPins(self, stoneGroupID, stonePins):
        return (stoneGroupID << 4) + (stonePins & 15)

    def getMovingInterval(self, moveSpeed, movePos):
        return LerpPosInterval(self, moveSpeed, movePos, blendType='easeIn')

    def __progressAnim(self):
        self.animIdx += 1
        self.animTrans += self.animTransAdd
        if self.animTrans[0] >= 1 or self.animTrans[1] >= 1 or self.animTrans[0] < 0 or self.animTrans[1] < 0:
            if self.animInterval:
                self.animInterval.finish()
                self.animInterval = None
            self.doCallback()
        else:
            self.__updateAnim()
        return

    def doCallback(self):
        if self.flowAnimFinishCallback:
            flowAnimFinishCallback = self.flowAnimFinishCallback
            self.flowAnimFinishCallback = None
            flowAnimFinishCallback(self, self.startPin)
        return

    def __updateAnim(self):
        transform = self.flowGeom.getTexTransform(self.flowTs)
        transform = transform.makePosRotateScale2d(self.animTrans, self.animRotate, self.animScale)
        self.flowGeom.setTexTransform(self.flowTs, transform)
        if self.flowHeadGeom and self.flowPositions:
            if self.animIdx >= len(self.flowPositions):
                self.animIdx = len(self.flowPositions) - 1
            pos = self.flowPositions[self.animIdx]
            if pos:
                self.flowHeadGeom.show()
                if self.flowHeadGeomScale:
                    self.flowHeadGeom.setScale(self.flowHeadGeomScale)
                self.flowHeadGeom.setPos(pos[0], 0, pos[1])
            else:
                self.flowHeadGeom.hide()
        return

    def __progressFlowAnim(self):
        if self.flowAnimInterval:
            self.flowAnimTrans += Vec2(self.flowAnimScale[0], 0)
            if self.flowAnimTrans[0] >= 1:
                self.flowAnimTrans -= Vec2(1, 0)
            self.__updateFlowAnim()
        return

    def __updateFlowAnim(self):
        transform = self.flowGeom.getTexTransform(TextureStage.getDefault())
        transform = transform.makePosRotateScale2d(self.flowAnimTrans, 0, self.flowAnimScale)
        self.flowGeom.setTexTransform(TextureStage.getDefault(), transform)
        return

    def __sgn(self, val):
        if val < 0:
            return -1
        elif val > 0:
            return 1
        else:
            return 0
        return

    def setEndAnim(self, maskCurveTexture, maskStraightTexture, maskFuseCurveTexture, maskFuseStraightTexture, maskStartTexture, maskEndTexture):
        if self.flowGeom and self.animScale is not None:
            if self.isStart():
                self.flowGeom.setTexture(self.flowTs, maskStartTexture)
            elif self.isEnd():
                self.flowGeom.setTexture(self.flowTs, maskEndTexture)
            elif self.isCurved():
                if self.isFuse():
                    self.flowGeom.setTexture(self.flowTs, maskFuseCurveTexture)
                else:
                    self.flowGeom.setTexture(self.flowTs, maskCurveTexture)
            elif self.isStraight():
                if self.isFuse():
                    self.flowGeom.setTexture(self.flowTs, maskFuseStraightTexture)
                else:
                    self.flowGeom.setTexture(self.flowTs, maskStraightTexture)
            if self.animInterval:
                self.animInterval.finish()
                self.animInterval = None
            self.animScale = Vec2(self.__sgn(self.animScale[0]), self.__sgn(self.animScale[1]))
            self.animTrans = Vec2(0, 0)
            self.__updateAnim()
        return

    def removeFlow(self):
        if self.flowGeom:
            self.flowAnimInterval.finish()
            self.flowAnimInterval = None
            self.flowTs = None
            self.flowGeom.removeNode()
            self.flowGeom = None
        return

    def unselect(self):
        if hasattr(self, 'guiItem'):
            for i in range(self.getNumChildren() - 1, -1, -1):
                node = self.getChild(i)
                if node != self.flowGeom:
                    node.removeNode()

        return

    def changeFlowTime(self, speed, duration):
        if self.animDelta is not None:
            animInterval = self.animInterval
            self.animInterval = None
            if animInterval:
                animInterval.finish()
            self.animInterval = Sequence(Wait(self.animDelta * duration), Func(self.__progressAnim))
            self.animInterval.loop()
            if speed > 0:
                self.flowHeadGeomScale = (duration + 100) / 2 / 100.0
            else:
                self.flowHeadGeomScale = 1
        return

    def startFlow(self, startPin, endPin, duration, flowGeom, maskCurveTexture, numCurveAnims, maskStraightTexture, numStraightAnims, maskFuseCurveTexture, numFuseCurveAnims, maskFuseStraightTexture, numFuseStraightAnims, maskStartTexture, numStartAnims, maskEndTexture, numEndAnims, chipPositions, fusePositions, startPositions, endPositions, flowHeadGeom, finishCallback=None):
        self.movable = False
        self.flowAnimFinishCallback = finishCallback
        self.flown = True
        self.flowGeom = flowGeom.copyTo(self)
        self.flowHeadGeom = flowHeadGeom
        bounds = self.flowGeom.getTightBounds()
        numFlowAnims = (bounds[1][0] - bounds[0][0]) / self.cellSizeX
        self.numFlowTypes = int((bounds[1][2] - bounds[0][2]) / self.cellSizeY)
        delta = 1.0 / numFlowAnims
        deltaY = 1.0 / self.numFlowTypes
        self.flowGeom.setScale(Vec3(delta, 1.0, deltaY))
        self.flowAnimScale = Vec2(delta, deltaY)
        self.flowAnimTrans = Vec2(0, 0)
        self.__updateFlowAnim()
        self.flowAnimInterval = Sequence(Wait(delta), Func(self.__progressFlowAnim))
        self.flowAnimInterval.loop()
        self.flowPositions = None
        self.flowTs = TextureStage('ts')
        if self.isStart():
            self.animDelta = 1.0 / numStartAnims
            self.setFlowTexture = maskStartTexture
            self.animTransAdd = Vec2(self.animDelta, 0)
            (self.animRotate, self.animScale, self.animTrans) = {2: (0, Vec2(self.animDelta, 1), Vec2(0, 0)), 3: (
                 90, Vec2(1, self.animDelta), Vec2(self.animDelta, 0)), 
               0: (
                 180, Vec2(self.animDelta, 1), Vec2(self.animDelta, 0)), 
               1: (
                 270, Vec2(1, self.animDelta), Vec2(self.animDelta, 0))}[endPin]
            if startPositions:
                self.flowPositions = startPositions.get(endPin, None)
        elif self.isEnd():
            self.animDelta = 1.0 / numEndAnims
            self.setFlowTexture = maskEndTexture
            self.animTransAdd = Vec2(self.animDelta, 0)
            (self.animRotate, self.animScale, self.animTrans) = {0: (0, Vec2(self.animDelta, 1), Vec2(0, 0)), 1: (
                 90, Vec2(1, self.animDelta), Vec2(self.animDelta, 0)), 
               2: (
                 180, Vec2(self.animDelta, 1), Vec2(self.animDelta, 0)), 
               3: (
                 270, Vec2(1, self.animDelta), Vec2(self.animDelta, 0))}[startPin]
            if endPositions:
                self.flowPositions = endPositions.get(startPin, None)
        elif self.isCurved():
            if self.isFuse():
                self.animDelta = 1.0 / numFuseCurveAnims
                self.setFlowTexture = maskFuseCurveTexture
                if fusePositions:
                    self.flowPositions = fusePositions.get(startPin * 10 + endPin, None)
            else:
                self.animDelta = 1.0 / numCurveAnims
                self.setFlowTexture = maskCurveTexture
                if chipPositions:
                    self.flowPositions = chipPositions.get(startPin * 10 + endPin, None)
            self.animTransAdd = Vec2(self.animDelta, 0)
            (self.animRotate, self.animScale, self.animTrans) = {(0, 1): (0, Vec2(self.animDelta, 1), Vec2(0, 0)), (1, 2): (
                      90, Vec2(1, self.animDelta), Vec2(self.animDelta, 0)), 
               (2, 3): (
                      180, Vec2(self.animDelta, 1), Vec2(self.animDelta, 0)), 
               (3, 0): (
                      270, Vec2(1, self.animDelta), Vec2(self.animDelta, 0)), 
               (1, 0): (
                      270, Vec2(-1, self.animDelta), Vec2(self.animDelta, 0)), 
               (2, 1): (
                      0, Vec2(self.animDelta, -1), Vec2(0, 0)), 
               (3, 2): (
                      90, Vec2(-1, self.animDelta), Vec2(self.animDelta, 0)), 
               (0, 3): (
                      180, Vec2(self.animDelta, -1), Vec2(self.animDelta, 0))}[(startPin, endPin)]
        elif self.isStraight():
            if self.isFuse():
                self.animDelta = 1.0 / numFuseStraightAnims
                self.setFlowTexture = maskFuseStraightTexture
                if fusePositions:
                    self.flowPositions = fusePositions.get(startPin * 10 + endPin, None)
            else:
                self.animDelta = 1.0 / numStraightAnims
                self.setFlowTexture = maskStraightTexture
                if chipPositions:
                    self.flowPositions = chipPositions.get(startPin * 10 + endPin, None)
            self.animTransAdd = Vec2(self.animDelta, 0)
            (self.animRotate, self.animScale, self.animTrans) = {(0, 2): (0, Vec2(self.animDelta, 1), Vec2(0, 0)), (1, 3): (
                      90, Vec2(1, self.animDelta), Vec2(self.animDelta, 0)), 
               (2, 0): (
                      180, Vec2(self.animDelta, 1), Vec2(self.animDelta, 0)), 
               (3, 1): (
                      270, Vec2(1, self.animDelta), Vec2(self.animDelta, 0))}[(startPin, endPin)]
        else:
            logging.error('%s.startFlow unknown pintype %d', self.__class__.__name__, self.stonePins)
            return
        self.flowGeom.setTexture(self.flowTs, self.setFlowTexture)
        if self.flowHeadGeom:
            self.flowHeadGeom.reparentTo(self.flowGeom)
        self.startPin = startPin
        self.animIdx = 0
        self.endPin = endPin
        self.animInterval = Sequence(Wait(self.animDelta * duration), Func(self.__progressAnim))
        if self.flowHeadGeom and self.flowPositions:
            self.flowHeadGeom.reparentTo(self)
        self.__updateAnim()
        self.animInterval.loop()
        return

    def stopFlow(self, duration, finishCallback):
        if self.flowGeom:
            self.flowGeom.setTexture(self.flowTs, self.setFlowTexture)
            self.animTransAdd = self.animTransAdd * -1.0
            self.flowAnimFinishCallback = finishCallback
            self.animInterval = Sequence(Wait(duration * self.animDelta), Func(self.__progressAnim))
            self.animInterval.loop()
        elif finishCallback:
            self.flowAnimFinishCallback = finishCallback
            self.startPin = {1: 0, 2: 1, 4: 2, 8: 3}.get(self.stonePins, None)
            self.doCallback()
        return

    def setFlowAnimType(self, animType):
        if self.flowGeom:
            if self.getCurrentFlowAnimType() != animType:
                self.flowAnimTrans = Vec2(self.flowAnimTrans[0], self.flowAnimScale[1] * animType)
                self.__updateFlowAnim()
        else:
            return
        return

    def getCurrentFlowAnimType(self):
        if self.flowGeom:
            return int(self.flowAnimTrans[1] / self.flowAnimScale[1])
        else:
            return
        return

    def getEndPin(self):
        if self.flowGeom:
            return self.endPin
        else:
            return
        return


# return  # was bare module-level return

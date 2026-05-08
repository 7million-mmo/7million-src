# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\lockcracker\SecurityStonesInfo.pyo
# Compiled at: 2009-12-01 03:22:36
from direct.interval.IntervalGlobal import Sequence
from direct.interval.FunctionInterval import Func
from panda3d.core import Vec2, Vec3, TransparencyAttrib
from client.libs.minigames.core.MiniGameDisplay import MiniGameDisplay
from client.libs.minigames.core.StandardInfoDescriptionMixIn import StandardInfoDescriptionMixIn
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName, finishAllPendingIntervals

class SecurityStonesInfo(MiniGameDisplay, StandardInfoDescriptionMixIn):

    def __init__(self, configPath, cellFactory):
        self.stoneIDs = None
        StandardInfoDescriptionMixIn.__init__(self)
        MiniGameDisplay.__init__(self, configPath, frameType=MiniGameDisplay.CONTAINER_FRAME)
        self.cellFactory = cellFactory
        self.nodePaths = None
        return

    def destroy(self):
        finishAllPendingIntervals(self)
        MiniGameDisplay.destroy(self)
        StandardInfoDescriptionMixIn.destroy(self)
        if self.nodePaths:
            for nodePath in self.nodePaths:
                for i in range(nodePath.getNumChildren()):
                    nodePath.getChild(0).detachNode()

            self.nodePaths = None
        return

    def createStoneDisplay(self):
        if len(self.stoneIDs) > 0:
            self.nodePaths = []
            startx = self.stonePos[0] - self.stoneWidth * (len(self.stoneIDs) - 1) / 2
            for stoneId in self.stoneIDs:
                if type(stoneId) == type(''):
                    cell = self.cellFactory.getCellByName(stoneId)
                else:
                    cell = self.cellFactory.cells[stoneId]
                nodePath = self.frame.attachNewNode('SecurityStonesInfo')
                self.nodePaths.append(nodePath)
                cell[0].instanceTo(nodePath, 0)
                nodePath.setPos(Vec3(startx, 0, self.stonePos[1]))
                nodePath.setTransparency(TransparencyAttrib.MAlpha)
                nodePath.setAlphaScale(1.0)
                startx += self.stoneWidth

        return

    def setStoneIDList(self, data):
        self.stoneIDs = data
        return

    def setStonePos(self, data):
        self.stonePos = data
        return

    def setStoneWidth(self, data):
        self.stoneWidth = data
        return

    def __unstash(self):
        if self.nodePaths:
            for nodePath in self.nodePaths:
                nodePath.unstash()

        return

    def __stash(self):
        if self.nodePaths:
            for nodePath in self.nodePaths:
                nodePath.stash()

        return

    def describe(self, state, fade=False, callback=None, descriptionTextId=None, boardType=None, **args):
        if not self.nodePaths:
            self.createStoneDisplay()
        if not state:
            if fade and self.descriptionFadeOutAnimation:
                intervals = []
                for nodePath in self.nodePaths:
                    intervals.append(self.descriptionFadeOutAnimation.interval(nodePath))

                Sequence(intervals, Func(self.__stash), name=buildIntervalName(self, 'fadeOut')).start()
            else:
                self.stash()
        else:
            self.__unstash()
        StandardInfoDescriptionMixIn.describe(self, state, fade, callback, descriptionTextId, **args)
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\GameProgressMessageManager.pyo
# Compiled at: 2009-12-01 03:22:38
import math
from direct.gui.DirectGui import DirectLabel
from direct.interval.IntervalGlobal import Func, Sequence, Wait, Parallel
from panda3d.core import Vec2, Vec3, Vec4, TextNode, NodePath
from proto.framework.Configurable import Configurable
from proto.framework.pcast import cast
from proto.framework.TextCatalog import TextCatalog
from proto.engine.Text import Text
from proto.engine.Font import Font
from proto.gui.Label import Label
from proto.gui.OrderedGeom import OrderedGeom
from client.libs.minigames.core.SimpleTextInterval import SimpleTextInterval
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName, finishAllPendingIntervals

class GameProgressMessageManager(Configurable):

    def __init__(self, configPath):
        self.setFont(None)
        self.setFontSize(1)
        self.setWhiteSpaceWidth(0)
        self.setLetterShadow(None)
        self.setShadowOffset(Vec3(0, 0, 0))
        self.setShadowScale(1)
        self.loadTextIntervalMappingData({})
        self.loadParentIntervalMappingData({})
        self.loadTextColorsData({})
        self.loadStartTimeOffsetsData({})
        self.loadIntervalsData({})
        Configurable.__init__(self, configPath)
        self.initialize()
        self.tn = TextNode('')
        if self.font:
            self.tn.setFont(self.font)
        self.tn.setGlyphScale(self.fontSize)
        self.runningIntervals = {}
        return

    def getAnimatedProgressMessage(self, textID, textCatalog=None, **kwds):
        np = NodePath('')
        if textCatalog is None:
            textCatalog = TextCatalog.getScript
        kwds['decodeStringEscape'] = True
        text = textCatalog(textID, **kwds)
        if isinstance(text, bytes):
            text = text.decode('utf8')
        intervalMakers = self._getIntervalMakers(self.textIntervalMapping, textID)
        parentIntervalsMakers = self._getIntervalMakers(self.parentIntervalMapping, textID)
        xOffset = -(self._calcCharWidth(text) / 2)
        labels = []
        intervals = {}
        numChars = len(text)
        for (idx, char) in zip(list(range(numChars)), text):
            childNP = NodePath('')
            childNP.reparentTo(np)
            label = Label(text=char, geom=None, relief=None, textMayChange=False, pos=Vec3(0, 0, 0), text_scale=(
             self.fontSize, -self.fontSize), text_font=self.font, text_align=TextNode.ALeft, text_fg=self.textColors.get(str(textID), (1,
                                                                                                                                       1,
                                                                                                                                       1,
                                                                                                                                       1)), pad=(0,
                                                                                                                                                 0))
            labels.append(label)
            label.reparentTo(childNP)
            label.setPos(Vec3(xOffset, 0, 0))
            label.setBin('gui-popup', 3)
            if self.letterShadow:
                newshadow = self.letterShadow.instanceTo(label)
                newshadow.setPos(self.shadowOffset)
                newshadow.setScale(self.shadowScale)
                newshadow.setBin('gui-popup-1', 0)
            xOffset += self._calcCharWidth(char)
            timeOffset = self.startTimeOffsets.get(str(textID), 0) * idx
            startInterval = self._buildOffsetSequence('StartupSequence', 'loopedInterval', timeOffset, intervalMakers, label, np, loop=True)
            intervals[label] = [startInterval]
            startInterval.start()
            if idx == numChars - 1:
                additionalInterval = Func(self._destroyAnimatedMessage, labels, np)
            else:
                additionalInterval = None
            parallelInterval = self._buildOffsetSequence('parentStartupSequence', 'playingInterval', timeOffset, parentIntervalsMakers, childNP, np, loop=False, additionalInterval=additionalInterval)
            intervals[childNP] = [parallelInterval]
            parallelInterval.start()

        self.runningIntervals[np] = intervals
        return np

    def _startInterval(self, intervalMakers, childNP, np, startedIntervalName, loop, additionalInterval):
        intervals = self.runningIntervals.get(np, None)
        if intervals is not None:
            interval = intervals.get(childNP, None)
            if interval is not None:
                intervals = []
                for intervalMaker in intervalMakers:
                    if intervalMaker:
                        intervals.append(intervalMaker.interval(childNP))

                if additionalInterval:
                    intervals.append(additionalInterval)
                interval = self._buildSequenceWithNames(intervals, startedIntervalName)
                if loop:
                    interval.loop()
                else:
                    interval.start()
                self.runningIntervals[np][childNP].append(interval)
        return

    def _buildOffsetSequence(self, parentSequenceName, startedIntervalName, timeOffset, intervalMakers, childNP, np, loop=False, additionalInterval=None):
        if intervalMakers and intervalMakers[0]:
            startPos = intervalMakers[0].getStartPos()
            if startPos:
                childNP.setPos(startPos[0], startPos[1], startPos[2])
        return Sequence(Wait(timeOffset), Func(self._startInterval, intervalMakers, childNP, np, startedIntervalName, loop, additionalInterval), name=buildIntervalName(self, parentSequenceName))

    def _calcCharWidth(self, char):
        if char != ' ':
            width = self.tn.calcWidth(char)
        else:
            width = self.whiteSpaceWidth
        width = width + 4
        return int(width)

    def _getIntervalMakers(self, intervalMapping, textID):
        intervalMakers = []
        intervalNames = intervalMapping.get(str(textID), [])
        for intervalName in intervalNames:
            intervalMakers.append(self.intervals.get(intervalName, None))

        return intervalMakers

    def _buildSequenceWithNames(self, intervals, name):
        seq = Sequence(name=buildIntervalName(self, name))
        for interval in intervals:
            seq.append(interval)

        return seq

    def _destroyAnimatedMessage(self, labels, parentNP):
        intervals = self.runningIntervals.get(parentNP, None)
        if intervals is not None:
            del self.runningIntervals[parentNP]
            for intervalListKey in intervals:
                for interval in intervals[intervalListKey]:
                    interval.finish()

        for label in labels:
            label.destroy()

        parentNP.removeNode()
        return

    def destroy(self):
        for np in list(self.runningIntervals.keys()):
            self._destroyAnimatedMessage([], np)

        return

    def setFont(self, data):
        self.font = Font(data).getTextFont()
        return

    def setFontSize(self, data):
        self.fontSize = data
        return

    def setWhiteSpaceWidth(self, data):
        self.whiteSpaceWidth = data
        return

    def setLetterShadow(self, data):
        self.letterShadow = OrderedGeom(data).geom
        return

    def setShadowOffset(self, data):
        self.shadowOffset = data
        return

    def setShadowScale(self, data):
        self.shadowScale = data
        return

    def loadTextIntervalMappingData(self, data):
        self.textIntervalMapping = data
        return

    def loadParentIntervalMappingData(self, data):
        self.parentIntervalMapping = data
        return

    def loadTextColorsData(self, data):
        self.textColors = data
        return

    def loadStartTimeOffsetsData(self, data):
        self.startTimeOffsets = data
        return

    def loadIntervalsData(self, data):
        self.intervals = {}
        for (key, value) in data.items():
            self.intervals[key] = SimpleInterval(buildIntervalName(self, key), cast(value))

        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\SimpleInterval.pyo
# Compiled at: 2009-12-01 03:22:38
from panda3d.core import Vec3, Vec2, Vec4
from direct.interval.IntervalGlobal import *
from proto.gui.Graphics2D import v2t3
_intervalCounter = 0

def getNextIntervalCount():
    global _intervalCounter
    _intervalCounter += 1
    return _intervalCounter


def buildIntervalName(obj, suffix):
    global _intervalCounter
    _intervalCounter += 1
    return obj.__class__.__name__ + '.' + suffix + '-%d' % getNextIntervalCount()


def finishAllPendingIntervals(obj):
    ivalMgr.finishIntervalsMatching(obj.__class__.__name__ + '*')
    return


class SimpleInterval:

    def __init__(self, name, data):
        for (attribute, defaultVal) in [
         ('startPos', None), ('endPos', None), ('relativeStartPos', False), ('relativeEndPos', None), ('resetPos', False),
         ('startHpr', None), ('endHpr', None), ('relativeStartHpr', None), ('relativeEndHpr', None), ('resetHpr', False),
         ('startColor', None), ('endColor', None), ('resetColor', False),
         ('startFg', None), ('endFg', None),
         ('startAlpha', None), ('endAlpha', None), ('resetAlpha', False),
         ('startScale', None), ('endScale', None), ('relativeStartScale', None), ('relativeEndScale', None), ('resetScale', False),
         ('duration', 1.0), ('blendType', 'noBlend'),
         (
          'hide', False), ('stash', False), ('removeNode', False), ('destroy', False), ('detachNode', False),
         (
          'pingPong', False), ('times', 0),
         ('waitBefore', None), ('wait', 0),
         ('waitVisibleBefore', None),
         (
          'name', name)]:
            setattr(self, attribute, data.pop(attribute, defaultVal))

        for vectorName in ['startPos', 'endPos', 'relativeEndPos']:
            vectorValue = getattr(self, vectorName)
            if isinstance(vectorValue, Vec2):
                vectorValue = Vec3(*v2t3(vectorValue))
                setattr(self, vectorName, vectorValue)

        return

    def __getCurrentPos(self, node):
        if self.startPos:
            return self.startPos
        elif not node.isEmpty():
            return node.getPos()
        else:
            return Vec3(0, 0, 0)
        return

    def getStartPos(self):
        if self.startPos:
            return self.startPos
        else:
            return
        return

    def __getCurrentColor(self, node):
        if self.startColor:
            return self.startColor
        else:
            return node.getColor()
        return

    def __getCurrentAlpha(self, node):
        if self.startAlpha is not None:
            return Vec4(1, 1, 1, self.startAlpha)
        else:
            col = node.getColor()
            return Vec4(1, 1, 1, node.getColor()[3])
        return

    def __getCurrentScale(self, node):
        if self.startScale:
            return self.startScale
        else:
            return node.getScale()
        return

    def __getCurrentHpr(self, node):
        if self.startHpr:
            return self.startHpr
        else:
            return node.getHpr()
        return

    def __makeNamedInterval(self, cls, args, kwds):
        if self.name:
            kwds['name'] = '%s.%s-%d' % (self.name, cls.__name__, getNextIntervalCount())
        return cls(*args, **kwds)

    def myLerpPosInterval(self, *args, **kwds):
        return self.__makeNamedInterval(LerpPosInterval, args, kwds)

    def myLerpColorInterval(self, *args, **kwds):
        return self.__makeNamedInterval(LerpColorInterval, args, kwds)

    def myLerpColorScaleInterval(self, *args, **kwds):
        return self.__makeNamedInterval(LerpColorScaleInterval, args, kwds)

    def myLerpScaleInterval(self, *args, **kwds):
        return self.__makeNamedInterval(LerpScaleInterval, args, kwds)

    def myLerpHprInterval(self, *args, **kwds):
        return self.__makeNamedInterval(LerpHprInterval, args, kwds)

    def mySequence(self, *args, **kwds):
        return self.__makeNamedInterval(Sequence, args, kwds)

    def myParallel(self, *args, **kwds):
        return self.__makeNamedInterval(Parallel, args, kwds)

    def destroyFunc(self, node):
        node.destroy()
        return

    def interval(self, node, next=None):
        intervals = []
        if self.endPos is not None:
            if self.relativeStartPos:
                intervals.append(self.myLerpPosInterval(node, self.duration, self.endPos, blendType=self.blendType))
            else:
                intervals.append(self.myLerpPosInterval(node, self.duration, self.endPos, self.__getCurrentPos(node), blendType=self.blendType))
        elif self.relativeEndPos is not None:
            if self.relativeStartPos:
                intervals.append(self.myLerpPosInterval(node, self.duration, (lambda node=node, self=self: self.__getCurrentPos(node) + self.relativeEndPos), blendType=self.blendType))
            else:
                intervals.append(self.myLerpPosInterval(node, self.duration, (lambda node=node, self=self: self.__getCurrentPos(node) + self.relativeEndPos), self.__getCurrentPos(node), blendType=self.blendType))
        elif self.startPos is not None:
            node.setPos(self.startPos)
        if self.endColor is not None:
            intervals.append(self.myLerpColorInterval(node, self.duration, self.endColor, self.__getCurrentColor(node), blendType=self.blendType))
        elif self.startColor is not None:
            intervals.append(self.myLerpColorInterval(node, self.duration, node.getColor(), self.startColor, blendType=self.blendType))
        if self.endFg is not None:
            intervals.append(Wait(self.duration))
            intervals.append(Func(self.setFg, node, self.endFg))
        elif self.startFg is not None:
            intervals.append(Func(self.setFg, node, self.startFg))
        if self.endAlpha is not None:
            intervals.append(self.myLerpColorScaleInterval(node, self.duration, Vec4(1, 1, 1, self.endAlpha), self.__getCurrentAlpha(node), blendType=self.blendType))
        elif self.startAlpha is not None:
            intervals.append(self.myLerpColorScaleInterval(node, self.duration, Vec4(1, 1, 1, node.getColor()[3]), Vec4(1, 1, 1, self.startAlpha), blendType=self.blendType))
        if self.endScale is not None:
            intervals.append(self.myLerpScaleInterval(node, self.duration, self.endScale, self.__getCurrentScale(node), blendType=self.blendType))
        elif self.startScale is not None:
            intervals.append(self.myLerpScaleInterval(node, self.duration, node.getScale(), self.startScale, blendType=self.blendType))
        elif self.relativeEndScale is not None:
            curScale = node.getScale()
            endScale = Vec3(curScale[0] * self.relativeEndScale, curScale[1] * self.relativeEndScale, curScale[2] * self.relativeEndScale)
            intervals.append(self.myLerpScaleInterval(node, self.duration, endScale, self.__getCurrentScale(node), blendType=self.blendType))
        elif self.relativeStartScale is not None:
            curScale = node.getScale()
            startScale = Vec3(curScale[0] * self.relativeStartScale, curScale[1] * self.relativeStartScale, curScale[2] * self.relativeStartScale)
            intervals.append(self.myLerpScaleInterval(node, self.duration, node.getScale(), startScale, blendType=self.blendType))
        if self.endHpr is not None:
            intervals.append(self.myLerpHprInterval(node, self.duration, self.endHpr, self.__getCurrentHpr(node), blendType=self.blendType))
        elif self.startHpr is not None:
            intervals.append(self.myLerpHprInterval(node, self.duration, node.getHpr(), self.startHpr, blendType=self.blendType))
        elif self.relativeEndHpr is not None:
            curHpr = node.getHpr()
            endHpr = Vec3(curHpr[0] * self.relativeEndHpr, curHpr[1] * self.relativeEndHpr, curHpr[2] * self.relativeEndHpr)
            intervals.append(self.myLerpHprInterval(node, self.duration, endHpr, self.__getCurrentHpr(node), blendType=self.blendType))
        elif self.relativeStartHpr is not None:
            curHpr = node.getHpr()
            startHpr = Vec3(curHpr[0] * self.relativeStartHpr, curHpr[1] * self.relativeStartHpr, curHpr[2] * self.relativeStartHpr)
            intervals.append(self.myLerpHprInterval(node, self.duration, node.getHpr(), startHpr, blendType=self.blendType))
        if len(intervals) > 1:
            result = self.myParallel(*intervals)
        elif len(intervals) == 1:
            result = intervals[0]
        else:
            result = self.mySequence()
        if self.waitBefore:
            result = self.mySequence(Func((lambda n: node.hide()), node), Wait(self.waitBefore), Func((lambda n: node.show()), node), result)
        if self.waitVisibleBefore:
            result = self.mySequence(Wait(self.waitVisibleBefore), result)
        if self.pingPong:
            pingPongIntervals = []
            if self.endPos is not None:
                pingPongIntervals.append(self.myLerpPosInterval(node, self.duration, self.__getCurrentPos(node), self.endPos, blendType=self.blendType))
            elif self.relativeEndPos is not None:
                pingPongIntervals.append(self.myLerpPosInterval(node, self.duration, self.__getCurrentPos(node), self.__getCurrentPos(node) + self.relativeEndPos, blendType=self.blendType))
            if self.endColor is not None:
                pingPongIntervals.append(self.myLerpColorInterval(node, self.duration, self.__getCurrentColor(node), self.endColor, blendType=self.blendType))
            elif self.startColor is not None:
                pingPongIntervals.append(self.myLerpColorInterval(node, self.duration, self.startColor, node.getColor(), blendType=self.blendType))
            if self.endScale is not None:
                pingPongIntervals.append(self.myLerpScaleInterval(node, self.duration, self.__getCurrentScale(node), self.endScale, blendType=self.blendType))
            elif self.startScale is not None:
                pingPongIntervals.append(self.myLerpScaleInterval(node, self.duration, self.startScale, node.getScale(), blendType=self.blendType))
            elif self.relativeEndScale is not None:
                curScale = node.getScale()
                endScale = Vec3(curScale[0] * self.relativeEndScale, curScale[1] * self.relativeEndScale, curScale[2] * self.relativeEndScale)
                pingPongIntervals.append(self.myLerpScaleInterval(node, self.duration, self.__getCurrentScale(node), endScale, blendType=self.blendType))
            elif self.relativeStartScale is not None:
                curScale = node.getScale()
                startScale = Vec3(curScale[0] * self.relativeStartScale, curScale[1] * self.relativeStartScale, curScale[2] * self.relativeStartScale)
                pingPongIntervals.append(self.myLerpScaleInterval(node, self.duration, startScale, node.getScale(), blendType=self.blendType))
            if len(pingPongIntervals) > 1:
                result = self.mySequence(result, *pingPongIntervals)
            elif len(pingPongIntervals) == 1:
                result = self.mySequence(result, pingPongIntervals[0])
        resetIntervals = []
        if self.resetPos:
            resetIntervals.append(Func((lambda n, d: node.setPos(d)), node, self.__getCurrentPos(node)))
        if self.resetColor:
            resetIntervals.append(Func((lambda n, d: node.setColor(d)), node, self.__getCurrentColor(node)))
        if self.resetAlpha:
            resetIntervals.append(Func((lambda n: node.clearColorScale()), node))
        if self.resetScale:
            resetIntervals.append(Func((lambda n, d: node.setScale(d)), node, self.__getCurrentScale(node)))
        if len(resetIntervals) > 1:
            result = self.mySequence(result, Parallel(*resetIntervals))
        elif len(resetIntervals) == 1:
            result = self.mySequence(result, resetIntervals[0])
        if self.wait:
            result = self.mySequence(result, Wait(self.wait))
        if self.hide:
            result = self.mySequence(result, Func((lambda n: node.hide()), node))
        if self.stash:
            result = self.mySequence(result, Func((lambda n: node.stash()), node))
        if self.detachNode:
            result = self.mySequence(result, Func((lambda n: node.detachNode()), node))
        if self.removeNode:
            result = self.mySequence(result, Func((lambda n: node.removeNode()), node))
        if self.destroy and hasattr(node, 'destroy'):
            result = self.mySequence(result, Func(self.destroyFunc, node))
        if next:
            result = self.mySequence(result, next)
        if self.times > 1:
            result = Sequence(*([result] * self.times))
        return result

    def setFg(self, node, text_fg):
        node['text_fg'] = text_fg
        return


# return  # was bare module-level return

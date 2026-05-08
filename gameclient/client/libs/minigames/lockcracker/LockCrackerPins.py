# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\lockcracker\LockCrackerPins.pyo
# Compiled at: 2009-12-01 03:22:36
import logging
from direct.interval.IntervalGlobal import Sequence, Parallel, Wait, Func
from client.libs.network.Protocol import MT_Duel
from client.libs.minigames.core.MiniGameDisplay import MiniGameDisplay
from client.libs.minigames.core.MiniGameCellFactory import MiniGameCellFactory
from client.libs.minigames.lockcracker.LockCrackerGrid import LockCrackerPinGrid
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName, finishAllPendingIntervals

class LockCrackerPins(MiniGameDisplay):

    def __init__(self, configPath):
        self.numberOfPins = 0
        self.stoneDimensions = 0
        MiniGameDisplay.__init__(self, configPath, frameType=MiniGameDisplay.CONTAINER_FRAME)
        self.pins = LockCrackerPinGrid(self.numberOfPins, 1, self.stoneDimensions[0], self.stoneDimensions[1], self.cellFactory, self.frame)
        return

    def destroy(self):
        finishAllPendingIntervals(self)
        self.reset()
        MiniGameDisplay.destroy(self)
        return

    def setUnusedPins(self, indices):
        intervals = []
        pinsToRemove = []
        pinsToAdd = []
        for (index, pin) in enumerate(self.pins):
            if pin is None:
                if index in indices:
                    pinsToRemove.append(index)
            elif index not in indices:
                pinsToAdd.append(index)

        for index in indices:
            if index < len(self.pins) and self.pins[index] is None:
                self.pins.addNewCell(self.pinDefaultStoneType, index)

        for index in pinsToAdd:
            intervals.append(self.animatePin(index, 2, True))

        for index in pinsToRemove:
            intervals.append(self.animatePin(index, 1))

        return Parallel(*intervals)

    def animatePin(self, index, state, remove=False):
        intervals = []
        intervals.append(Func(self.switchToAnimState, index, state))
        intervals.append(Wait(0.4))
        if remove:
            intervals.append(Func(self.removeFromGrid, index))
        return Sequence(*intervals)

    def switchToAnimState(self, index, state):
        if self.pins[index]:
            self.pins[index].switchToAnimState(state, hide=False)
        return

    def removeFromGrid(self, index):
        if self.pins[index]:
            self.pins[index].destroy()
            self.pins[index] = None
        return

    def updateSolvedPins(self, freePins, stoneTypeToFree):
        intervals = []
        for pin in freePins:
            if pin.stoneType == stoneTypeToFree:
                index = pin.cellIndex % self.pins.width
                if self.pins[index] is None:
                    self.pins.addNewCell(self.pinSolvedStoneType, index)
                    highlightPin = self.pins[index]
                    targetPos = highlightPin.getPos()
                    highlightPin.setPos(self.frame.getRelativePoint(pin.getParent(), pin.getPos()))
                    self.pinRemoveIntervalMaker.endPos = targetPos
                    intervals.append(Sequence(self.pinRemoveIntervalMaker.interval(highlightPin), Func(highlightPin.switchToAnimState, 3), Wait(0.4)))
                else:
                    logging.error('Tried to free a pin, but the destination slot is already taken')
                pin.destroy()

        return Parallel(*intervals)

    def reset(self):
        self.pins.destroy()
        return

    def setNumberOfPins(self, numberOfPins):
        self.numberOfPins = numberOfPins
        return

    def setStoneDimensions(self, stoneDimensions):
        self.stoneDimensions = stoneDimensions
        return

    def setStones(self, data):
        self.cellFactory = MiniGameCellFactory(data)
        self.pinDefaultStoneType = self.cellFactory.getCellIndexByName('pinDefault')
        self.pinSolvedStoneType = self.cellFactory.getCellIndexByName('pinSolved')
        return

    def setDescriptionTextIdMultiLock(self, textId):
        self.descriptionTextIdMultiLock = textId
        return

    def setDescriptionTextIdDuel(self, textId):
        self.descriptionTextIdDuel = textId
        return

    def loadPinRemoveIntervalData(self, data):
        self.pinRemoveIntervalMaker = SimpleInterval(buildIntervalName(self, 'pinRemove'), data)
        return


# return  # was bare module-level return

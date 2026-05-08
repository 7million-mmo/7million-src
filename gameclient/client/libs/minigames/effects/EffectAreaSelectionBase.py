# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\effects\EffectAreaSelectionBase.pyo
# Compiled at: 2009-12-01 03:22:36
import logging
from proto.framework.Service import Command
from client.libs.minigames.effects.EffectBase import EffectBase
from client.libs.network.Message import MessageOutWithAnswer
from client.libs.network.Protocol import useToolbagItemMsg
from client.libs.network.ProtocolDatatypes import Byte, Int

class EffectAreaSelectionBase(EffectBase):

    def __init__(self, game, ackMsgID=None):
        EffectBase.__init__(self, game, ackMsgID)
        self.allowCanceling = False
        return

    def activateEffect(self, toolItem, slot, effectParams, index, startCellIndex=None):
        EffectBase.activateEffect(self, toolItem, slot, effectParams, index)
        self.allowCanceling = True
        self.areaType = effectParams.get('area', None)
        if self.areaType is None:
            logging.error('parameter area expected but not defined')
        else:
            self.areaType = int(self.areaType)
            self.game.startMarking(self.areaType, self.onSelection, self.selectionCallback, self.effectName, startCellIndex=startCellIndex)
        return

    def onSelection(self, areaTypeId, areaIndex):
        if self.slot:
            self.slot.highlight(False)
        self.areaIndex = areaIndex
        self.oldTypes = []
        for cell in self.game.grid:
            self.oldTypes.append(cell.stoneType)

        self.allowCanceling = False
        self.game.activateEffectCallback(self)
        MessageOutWithAnswer(self.game.answerDispatcher, useToolbagItemMsg, Byte(self.activationIndex), Int(areaIndex))
        return

    def acknowledge(self, question, answer):
        if not EffectBase.acknowledge(self, question, answer):
            return False
        if question.getData()[1] != self.areaIndex:
            logging.error('acknowledge - wrong areaIndex got %d, expected %d', question.getData()[1], self.areaIndex)
            return False
        return True

    def cancelEffect(self):
        if EffectBase.cancelEffect(self):
            if self.slot:
                self.slot.highlight(False)
            if self.game:
                self.game.stopMarking()
            return True
        else:
            return False
        return

    def canBeCanceled(self):
        return self.allowCanceling

    def rejectEffect(self, question, answer):
        if EffectBase.rejectEffect(self, question, answer):
            if not self.allowCanceling:
                self.game.rejectEffectCallback(self)
        return

    def selectionCallback(self, cellIndex, parentIndex):
        return cellIndex == parentIndex


# return  # was bare module-level return

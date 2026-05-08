# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\lockcracker\LockCrackerProtocol.pyo
# Compiled at: 2009-12-01 03:22:36
import logging
from client.libs.network.Protocol import lockCrackerClickMsg, lockCrackerMoveColumnMsg
from client.libs.network.ProtocolDatatypes import Byte, SignedByte
from client.libs.network.Message import MessageOut

class LockCrackerProtocol:
    NORMAL = 0
    WMA = 1
    ERROR = 2

    def __init__(self):
        self.__gotoNormalState()
        self.relaxedMode = False
        return

    def __gotoNormalState(self):
        self.gameState = self.NORMAL
        self.removedStones = []
        self.removedPins = []
        self.md5 = None
        return

    def __gotoState(self, state):
        if self.relaxedMode == True:
            if state == LockCrackerProtocol.ERROR:
                state = LockCrackerProtocol.NORMAL
        stateDict = {(LockCrackerProtocol.NORMAL): 'NORMAL', (LockCrackerProtocol.WMA): 'WMA', (LockCrackerProtocol.ERROR): 'ERROR'}
        newStateStr = stateDict.get(state, 'ERROR - UNKNOWN')
        logging.debug('going to: %s', newStateStr)
        if state not in stateDict:
            logging.error('Wrong state in __gotoState!')
            state = LockCrackerProtocol.ERROR
        if state == LockCrackerProtocol.NORMAL:
            self.__gotoNormalState()
        else:
            self.gameState = state
        return

    def getState(self):
        return self.gameState

    def transmitClick(self, clickIndex, removedStones, removedPins, md5):
        if self.gameState == self.NORMAL:
            logging.debug('NORMAL: Client sends click Request: %s', clickIndex)
            self.__gotoState(self.WMA)
            self.md5 = md5
            self.removedStones = removedStones
            self.removedPins = removedPins
            MessageOut(lockCrackerClickMsg, Byte(clickIndex), md5)
        else:
            logging.error('WMA:   LockCracker in inconsistent state: client tried to send click request while still waiting for ack')
            self.__gotoState(self.ERROR)
        return self.getState() != self.ERROR

    def transmitMoveColumn(self, startColumn, endColumn, yOffset, md5):
        if self.gameState == self.NORMAL:
            logging.debug('NORMAL: Client sends move column Request: %d %d %d', startColumn, endColumn, yOffset)
            self.__gotoState(self.WMA)
            self.md5 = md5
            MessageOut(lockCrackerMoveColumnMsg, Byte(startColumn), Byte(endColumn), SignedByte(yOffset), md5)
        else:
            logging.error('WMA:   LockCracker in inconsistent state: client tried to send transmitMoveColumn request while still waiting for ack')
            self.__gotoState(self.ERROR)
        return self.getState() != self.ERROR

    def receiveBoardDelta(self, numStones, numPins, data):
        if self.gameState == self.NORMAL:
            logging.error('NORMAL: LockCracker in inconsistent state: received board delt while in normal state')
            self.__gotoState(self.ERROR)
        elif self.gameState == self.WMA:
            logging.debug('WMA:    Client received a board delta')
            error = True
            if len(data) == numStones + numPins:
                if numStones > 0:
                    removedStones = data[:numStones]
                    removedPins = data[numStones:]
                    if sorted(removedStones) == sorted(self.removedStones):
                        if sorted(removedPins) == sorted(self.removedPins):
                            error = False
                        else:
                            logging.error("WMA:    Lock Cracker in inconsistent state, removed pins don't match up")
                    else:
                        logging.error("WMA:    Lock Cracker in inconsistent state, removed stones don't match up")
                else:
                    logging.error('WMA:    Lock Cracker in inconsistent state, received board delta with 0 stones removed')
            else:
                logging.error("WMA:    Received bad data. Array lengths don't macth up")
            if error == False:
                self.__gotoState(self.NORMAL)
            else:
                logging.error('WMA:    LockCracker in inconsistent state, board delta invalid or inconsistent')
                self.__gotoState(self.ERROR)
        return self.getState() != self.ERROR

    def receiveMD5(self, md5):
        if self.gameState == self.NORMAL:
            logging.error('NORMAL: LockCracker in inconsistent state: received MD5 while in normal state')
            self.__gotoState(self.ERROR)
        elif self.gameState == self.WMA:
            logging.debug('WMA:    Client received a MD5')
            if md5 == self.md5:
                self.__gotoState(self.NORMAL)
            else:
                logging.error('WMA:    LockCracker in inconsistent state, MD5 invalid or inconsistent')
                self.__gotoState(self.ERROR)
        self.md5 = None
        return self.getState() != self.ERROR


# return  # was bare module-level return

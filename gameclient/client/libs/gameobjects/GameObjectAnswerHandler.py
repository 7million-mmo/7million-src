# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gameobjects\GameObjectAnswerHandler.pyo
# Compiled at: 2009-12-01 03:22:34
import logging
from client.libs.network.Protocol import rejectedMsg, acknowledgedMsg, executeObjectActionMsg, placeBagItemWithItemListMsg
from client.libs.PlayerCharacterRegistry import getPlayer
from client.libs.network.Handler import Handler
import client.libs.globalObjects as globalObjects

class GameObjectAnswerHandler:

    def __init__(self, answerDispatcher):
        answerDispatcher.registerAnswerHandler(executeObjectActionMsg, Handler(self.executeObjectActionAnswerHandler))
        return

    def __lookupObject(self, objectID):
        gameObject = getPlayer(objectID)
        if not gameObject:
            if globalObjects.sectorRegistry:
                gameObject = globalObjects.sectorRegistry.getCurrentSectorObject(objectID)
        return gameObject

    def executeObjectActionAnswerHandler(self, question, answer):
        objectID = question.getData()[0]
        gameObject = self.__lookupObject(objectID)
        if gameObject:
            funcName = {rejectedMsg: 'onObjectActionRejected', acknowledgedMsg: 'onObjectActionAcknowledged', placeBagItemWithItemListMsg: 'onObjectActionAcknowledged'}.get(answer.getID(), '')
            if funcName and hasattr(gameObject, funcName):
                func = getattr(gameObject, funcName)
                if callable(func):
                    func(*answer.getData())
        else:
            logging.warning('Game object with %r not found in both PlayerCharacterFactory and SectorRegistry - cannot handle executeObjectActionMsg answer', objectID)
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gameobjects\GameObject.pyo
# Compiled at: 2009-12-01 03:22:34
import logging
from panda3d.core import Vec4
from proto.engine.Entity import Entity
from proto.engine.MouseCursor import MouseCursor
from proto.engine.SoundSource import SoundSource
from proto.framework.TextCatalog import TextCatalog
from client.libs.network.Message import MessageOut
from client.libs.network.ProtocolDatatypes import ObjectID, Short
from client.libs.network.Protocol import executeObjectActionMsg, AC_None
from client.libs.TextOutputDispatcher import TextOutputDispatcher
from client.libs.PlayerCharacterRegistry import getOwnPlayer
import client.libs.globalObjects as globalObjects

class ObjectIDMixin:

    def __init__(self):
        self.__objectID = None
        self.__originalObjectID = None
        return

    def getObjectID(self):
        return self.__objectID

    def setObjectID(self, data):
        if isinstance(data, int):
            self.__objectID = ObjectID(data)
        else:
            self.__objectID = None
        return

    def setOriginalObjectID(self, data):
        self.__originalObjectID = data
        return

    def getOriginalObjectID(self):
        if self.__originalObjectID is None:
            logging.error('%s.getOriginalObjectID: original object id is None', self.__class__.__name__)
        return self.__originalObjectID


class GameObject(Entity, ObjectIDMixin, SoundSource):

    def __init__(self, configPath=None):
        ObjectIDMixin.__init__(self)
        self.__actionCode = AC_None
        self.__textId = None
        self.__typeNameTextId = None
        self.setNormalColor(Vec4(1.0, 1.0, 1.0, 1.0))
        self.setHighlightColor(Vec4(2, 2, 2, 1.0))
        self.setActionClickDistance(6)
        self.setCursorOnMouseOver('default')
        self.setCursorOnMouseOverDisabled('default')
        self.setTooltipAtMousePos(False)
        Entity.__init__(self, configPath)
        self.setQuestRelevance(0)
        return

    def destroy(self):
        self.setPickable(False)
        Entity.destroy(self)
        self.removeAllSounds()
        return

    def getActionCode(self):
        return self.__actionCode

    def setActionCode(self, actionCode):
        self.__actionCode = actionCode
        return

    def setPickable(self, enable):
        globalObjects.getPicker().setPickable(self, enable)
        return

    def onMouseOver(self, hitPosition):
        mouseCursor = MouseCursor.getSingleton()
        if mouseCursor:
            if self.isActionClickable(hitPosition):
                mouseCursor.setCurrent(self.cursorOnMouseOver)
            else:
                mouseCursor.setCurrent(self.cursorOnMouseOverDisabled)
        return

    def onMouseEnter(self):
        if not self.isEmpty():
            self.setColorScale(self.highlightColor)
        return

    def onMouseLeave(self):
        if not self.isEmpty():
            self.setColorScaleOff()
        mouseCursor = MouseCursor.getSingleton()
        if mouseCursor:
            if mouseCursor.getCurrent() == self.cursorOnMouseOver or mouseCursor.getCurrent() == self.cursorOnMouseOverDisabled:
                mouseCursor.setCurrent('default')
        return

    def onMouseSelect(self):
        return

    def onMouseUnselect(self):
        return

    def onMouseClick(self):
        return

    def onDistanceBasedObjectAction(self, hitPosition):
        if self.isActionClickable(hitPosition):
            self.onObjectAction()
        return

    def onObjectAction(self):
        if self.getObjectID() is not None and self.getActionCode():
            MessageOut(executeObjectActionMsg, self.getObjectID(), Short(self.getActionCode()))
            return True
        else:
            return False
        return

    def onObjectActionRejected(self, serial, stringID, string):
        TextOutputDispatcher.writeScript(stringID)
        return

    def isActionClickable(self, hitPosition):
        ownPlayer = getOwnPlayer()
        if ownPlayer:
            dist = ownPlayer.getRelativePoint(self, hitPosition).length()
            return dist <= self.actionClickDistance
        else:
            return False
        return

    def setActionClickDistance(self, data):
        self.actionClickDistance = data
        return

    def getActionClickDistance(self):
        return self.actionClickDistance

    def setQuestRelevance(self, data):
        self.questRelevance = data
        return

    def getQuestRelevance(self):
        return self.questRelevance

    def setCursorOnMouseOver(self, data):
        self.cursorOnMouseOver = data
        return

    def getCursorOnMouseOver(self):
        return self.cursorOnMouseOver

    def setCursorOnMouseOverDisabled(self, data):
        self.cursorOnMouseOverDisabled = data
        return

    def getCursorOnMouseOverDisabled(self):
        return self.cursorOnMouseOverDisabled

    def setHighlightColor(self, data):
        self.highlightColor = data
        return

    def setTooltipAtMousePos(self, data):
        self.tooltipAtMousePos = data
        return

    def getHighlightColor(self):
        return self.highlightColor

    def setNormalColor(self, data):
        self.normalColor = data
        return

    def getNormalColor(self, data):
        return self.normalColor

    def seralizeConfiguration(self):
        data = Entity.seralizeConfiguration(self)
        if self.getObjectID() is not None:
            data['objectID'] = int(self.getObjectID())
        else:
            logging.warning('GameObject.seralizeConfiguration: unset object id with %s', self.getName())
        if self.getTextId() is not None:
            data['textId'] = int(self.getTextId())
        return data

    def setTextId(self, textId):
        self.__textId = textId
        return

    def getTextId(self):
        return self.__textId

    def setTypeNameTextId(self, textId):
        self.__typeNameTextId = textId
        return

    def getTypeNameTextId(self):
        return self.__typeNameTextId

    def getDescription(self):
        name = ''
        if self.__textId is not None:
            if TextCatalog.hasGameobjectname(self.__textId):
                name = TextCatalog.getGameobjectname(self.__textId)
        if not name:
            name = self.getName()
        return name


# return  # was bare module-level return

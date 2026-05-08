# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gameobjects\Camera.pyo
# Compiled at: 2009-12-01 03:22:34
import logging
from panda3d.core import Vec3
from direct.interval.IntervalGlobal import LerpHprInterval, Sequence, Wait
from proto.framework.TextCatalog import TextCatalog
from client.libs.gameobjects.GameObject import GameObject
from client.libs.gameobjects.Protection import Protection
from client.libs.gameobjects.StateMixin import StateMixin
from client.libs.network.Protocol import AC_None, MM_PingPong, MM_Loop

class Camera(GameObject, Protection, StateMixin):

    def __init__(self, configPath):
        self.__movementMode = -1
        self.__startAngle = 0.0
        self.__stopAngle = 0.0
        self.__angularSpeed = 0.0
        self.__pauseTime = 0.0
        self.__viewRange = 20.0
        self.__fieldOfView = 75.0
        self.__interval = None
        self.__script = ''
        self.__active = True
        Protection.__init__(self)
        GameObject.__init__(self, configPath)
        StateMixin.__init__(self, changePicking=True)
        self.setActionCode(AC_None)
        self.__typeName = ''
        if self.getTypeNameTextId():
            self.__typeName = TextCatalog.getClienttext(self.getTypeNameTextId())
        return

    def removeNode(self):
        self.finishMovementInterval()
        GameObject.removeNode(self)
        return

    def calcDuration(self, startAngle, stopAngle, angularSpeed):
        angularDistance = abs(stopAngle - startAngle)
        duration = float(angularDistance) / angularSpeed
        return duration

    def updateNotification(self, receivedTime, status, protectorIDs, movementMode, startAngle, stopAngle, angularSpeed, pauseTime, intervalTime):
        self.setProtectors(protectorIDs)
        self.updateInterval(movementMode, startAngle, stopAngle, angularSpeed, pauseTime)
        self.updateState(status)
        self.__updateIntervalTime(receivedTime, intervalTime)
        return

    def movementUpdateNotification(self, receivedTime, objectID, intervalTime):
        self.__updateIntervalTime(receivedTime, intervalTime)
        return

    def __updateIntervalTime(self, receivedTime, intervalTime):
        if self.__interval:
            timeshift = 0.0
            if receivedTime is not None:
                timeshift = globalClock.getRealTime() - receivedTime
            self.__interval.setT(timeshift + intervalTime)
        return

    def startInterval(self):
        self.finishMovementInterval()
        if self.__angularSpeed > 0 and self.getModel():
            hpr = self.getHpr()
            p = hpr[1]
            r = hpr[2]
            duration = self.calcDuration(self.__startAngle, self.__stopAngle, self.__angularSpeed)
            forward = LerpHprInterval(self.getModel(), duration, Vec3(self.__stopAngle, p, r), Vec3(self.__startAngle, p, r))
            backward = LerpHprInterval(self.getModel(), duration, Vec3(self.__startAngle, p, r), Vec3(self.__stopAngle, p, r))
            wait = Wait(self.__pauseTime)
            if self.__movementMode == MM_PingPong:
                self.__interval = Sequence(forward, backward, wait)
            elif self.__movementMode == MM_Loop:
                self.__interval = Sequence(forward, wait)
            else:
                logging.error("Camera.updateInterval: got unknown movement mode '%r'", self.__movementMode)
                self.__interval = wait
            self.__interval.loop()
        elif self.__angularSpeed == 0:
            self.getModel().setH(self.__startAngle)
        else:
            logging.error("Camera.updateInterval: got a negative angular speed '%r' or missing a model to turn", self.__angularSpeed)
        return

    def finishMovementInterval(self):
        if self.__interval:
            self.__interval.finish()
            self.__interval = None
        return

    def updateInterval(self, movementMode, startAngle, stopAngle, angularSpeed, pauseTime):
        self.__movementMode = movementMode
        self.__startAngle = startAngle
        self.__stopAngle = stopAngle
        self.__angularSpeed = angularSpeed
        self.__pauseTime = pauseTime
        self.startInterval()
        return

    def getTooltipText(self):
        return self.getDescription() + '\n' + self.__typeName + self.getProtectorsProtecteesExtraLineBreak() + self.getProtectorsText()

    def updateState(self, on):
        self.__active = on
        if on:
            self.startInterval()
        else:
            self.finishMovementInterval()
        StateMixin.updateState(self, on)
        return

    def getMovementMode(self):
        return self.__movementMode

    def setMovementMode(self, data):
        self.__movementMode = data
        return

    def getStartAngle(self):
        return self.__startAngle

    def setStartAngle(self, data):
        self.__startAngle = data
        return

    def getStopAngle(self):
        return self.__stopAngle

    def setStopAngle(self, data):
        self.__stopAngle = data
        return

    def getAngularSpeed(self):
        return self.__angularSpeed

    def setAngularSpeed(self, data):
        self.__angularSpeed = data
        return

    def getPauseTime(self):
        return self.__pauseTime

    def setPauseTime(self, data):
        self.__pauseTime = data
        return

    def getViewRange(self):
        return self.__viewRange

    def setViewRange(self, data):
        self.__viewRange = data
        return

    def getFieldOfView(self):
        return self.__fieldOfView

    def setFieldOfView(self, data):
        self.__fieldOfView = data
        return

    def getScript(self):
        return self.__script

    def setScript(self, data):
        self.__script = data
        return

    def seralizeConfiguration(self):
        data = GameObject.seralizeConfiguration(self)
        data['movementMode'] = self.getMovementMode()
        data['startAngle'] = self.getStartAngle()
        data['stopAngle'] = self.getStopAngle()
        data['angularSpeed'] = self.getAngularSpeed()
        data['pauseTime'] = self.getPauseTime()
        data['viewRange'] = self.getViewRange()
        data['fieldOfView'] = self.getFieldOfView()
        data['script'] = self.getScript()
        return data

    def getTooltipBorderColor(self):
        if self.isProtected():
            return self.getColorFromCode('gameObjectDanger')
        else:
            return self.getColorFromCode('gameObjectYellow')
        return

    def isActive(self):
        return self.__active

    def updateMouseCursorState(self):
        return


# return  # was bare module-level return

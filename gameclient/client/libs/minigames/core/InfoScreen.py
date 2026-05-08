# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\InfoScreen.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from direct.interval.IntervalGlobal import Sequence, Parallel, Func
from proto.framework.pcast import cast
from proto.engine.SoundSource import SoundSource
from proto.framework.Configurable import Configurable
from proto.gui.TabGroup import TabGroup
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.network.Protocol import MT_Duel, MT_Normal
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName
from client.libs.minigames.core.Countdown import Countdown

class InfoScreen(GuiBuilder, Configurable, SoundSource):

    def __init__(self, configPath, closeCallback, holder=None):
        self.__switchNames = None
        self.__layoutConfigPath = None
        self.__switchOrder = None
        self.minigameType = None
        self.__blinkInterval = None
        self.__countdownInterval = None
        self.__countdownField = None
        self.__blinkTimes = 3
        self.countdown = None
        self.__blinkConnectionDict = {}
        self.__inAnimation = None
        self.__outAnimation = None
        GuiBuilder.__init__(self)
        Configurable.__init__(self, configPath)
        self.initialize(holder)
        self.closeCallback = closeCallback
        constants = {'self': self}
        self.buildGuiElements(self.__layoutConfigPath, constants)
        if self.countdown and self.__countdownField:
            element = self.getElementByName(self.__countdownField)
            if element:
                self.countdown.setTextElement(element)
        return

    def initialize(self, holder):
        Configurable.initialize(self)
        if holder:
            for (key, value) in list(self.__blinkConnectionDict.items()):
                attr = getattr(holder, value, None)
                if attr:
                    self.__blinkConnectionDict[key] = attr
                else:
                    logging.warning
                    del self.__blinkConnectionDict[key]

        return

    def update(self, **params):
        switchNamesList = []
        if self.__switchOrder is not None:
            switchNamesList = self.__switchOrder
        for switchNameKey in list(self.__switchNames.keys()):
            if switchNameKey not in switchNamesList:
                switchNamesList.append(switchNameKey)

        for key in switchNamesList:
            switchNames = self.__switchNames.get(key, None)
            typeSwitch = params.get(key, None)
            if switchNames and typeSwitch is not None:
                for switchName in switchNames:
                    element = self.getElementByName(switchName)
                    if element:
                        if not isinstance(element, TabGroup):
                            if typeSwitch:
                                element.show()

        for key in switchNamesList:
            switchNames = self.__switchNames.get(key, None)
            typeSwitch = params.get(key, None)
            if switchNames and typeSwitch is not None:
                for switchName in switchNames:
                    element = self.getElementByName(switchName)
                    if element:
                        if isinstance(element, TabGroup):
                            element.tabSelected(typeSwitch)
                        elif not typeSwitch:
                            element.hide()

        for textElementName in self.__updateTextFieldNames:
            element = self.getElementByName(textElementName)
            if element:
                element.updateTextParams(**params)

        for element in self.getRootElements():
            element.update()

        return

    def startBlink(self, isDuel=False):
        self.stopBlink()
        intervalNames = self.__blinkFieldNamesNormal
        if isDuel:
            intervalNames = self.__blinkFieldNamesDuel
            if self.countdown:
                self.__countdownInterval = self.countdown.createInterval(self.doCloseCall)
                self.__countdownInterval.start()
        intervals = []
        for intervalList in intervalNames:
            for numblink in range(self.__blinkTimes):
                for (anim, fadeIn) in [(self.__inAnimation, True), (self.__outAnimation, False)]:
                    blinkIntervals = []
                    if anim:
                        for intervalName in intervalList:
                            element = self.getElementByName(intervalName)
                            if element and not element.isHidden():
                                oldFg = element['text_fg']
                                blinkIntervals.append(anim.interval(element))
                                if self.__blinkConnectionDict:
                                    connectedObj = self.__blinkConnectionDict.get(intervalName, None)
                                    if numblink == 0 and fadeIn and hasattr(connectedObj, 'infoScreenBlinkStart'):
                                        blinkIntervals.append(Func(connectedObj.infoScreenBlinkStart))
                                    if connectedObj and hasattr(connectedObj, 'infoScreenBlinkCallback'):
                                        blinkIntervals.append(Func(connectedObj.infoScreenBlinkCallback, fadeIn))
                                if numblink == self.__blinkTimes - 1 and anim == self.__outAnimation:
                                    blinkIntervals.append(Func(self.setFg, element, oldFg))

                    if len(blinkIntervals) > 0:
                        intervals.append(Parallel(*blinkIntervals))

            for intervalName in intervalList:
                element = self.getElementByName(intervalName)
                if element:
                    oldColor = element.getColor()
                    intervals.append(Func(element.setColor, oldColor))
                    if self.__blinkConnectionDict:
                        connectedObj = self.__blinkConnectionDict.get(intervalName, None)
                        if connectedObj and hasattr(connectedObj, 'infoScreenBlinkReset'):
                            intervals.append(Func(connectedObj.infoScreenBlinkReset))

        if len(intervals) > 0:
            self.__blinkInterval = Sequence(*intervals)
            self.__blinkInterval.loop()
        return

    def setFg(self, node, text_fg):
        node['text_fg'] = text_fg
        return

    def stopBlink(self):
        if self.__blinkInterval:
            blinkInterval = self.__blinkInterval
            self.__blinkInterval = None
            blinkInterval.finish()
        if self.__countdownInterval:
            countdownInterval = self.__countdownInterval
            self.__countdownInterval = None
            countdownInterval.finish()
        return

    def destroy(self):
        self.stopBlink()
        GuiBuilder.destroy(self)
        self.closeCallback = None
        self.__switchNames = None
        self.__layoutConfigPath = None
        self.__switchOrder = None
        self.minigameType = None
        self.__blinkInterval = None
        self.__countdownInterval = None
        self.__countdownField = None
        self.countdown = None
        self.__blinkConnectionDict = {}
        self.__inAnimation = None
        self.__outAnimation = None
        return

    def reparentTo(self, parent, order=3):
        for element in self.getRootElements():
            element.reparentTo(parent, order)

        return

    def stash(self):
        self.stopBlink()
        GuiBuilder.stash(self)
        return

    def doCloseCall(self):
        if self.closeCallback:
            self.closeCallback()
        return

    def closeInfoScreenClickHandler(self):
        self.doCloseCall()
        return

    def setLayoutConfigPath(self, value):
        self.__layoutConfigPath = value
        return

    def setCountdown(self, iniFile):
        self.countdown = Countdown(iniFile)
        return

    def setSwitchNames(self, valueDict):
        self.__switchNames = cast(valueDict)
        return

    def setSwitchOrder(self, data):
        self.__switchOrder = data
        return

    def setUpdateTextFieldNames(self, valueList):
        self.__updateTextFieldNames = valueList
        return

    def setBlinkFieldNamesNormal(self, valueList):
        self.__blinkFieldNamesNormal = valueList
        return

    def setBlinkFieldNamesDuel(self, valueList):
        self.__blinkFieldNamesDuel = valueList
        return

    def setCountdownField(self, countdownField):
        self.__countdownField = countdownField
        return

    def setBlinkTimes(self, value):
        self.__blinkTimes = value
        return

    def loadInData(self, data):
        self.__inAnimation = SimpleInterval(buildIntervalName(self, 'infoScreenBlinkIn'), data)
        return

    def loadOutData(self, data):
        self.__outAnimation = SimpleInterval(buildIntervalName(self, 'infoScreenBlinkOut'), data)
        return

    def setBlinkConnections(self, data):
        self.__blinkConnectionDict = cast(data)
        return


# return  # was bare module-level return

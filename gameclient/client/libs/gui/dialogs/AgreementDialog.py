# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\AgreementDialog.pyo
# Compiled at: 2009-12-01 03:22:27
import logging
from panda3d.core import Vec3, Vec4
from proto.framework.IndentedFileParser import parse, buildChildLists, ParserNode
from proto.framework.Configurable import Configurable
from client.libs.network.Message import MessageOut
from client.libs.network.Protocol import cancelAgreementMsg, acceptAgreementMsg, chooseMinigameRequestMsg, chooseCashRequestMsg
from client.libs.network.Protocol import offerReadyStateMsg, chooseMinigameNotificationMsg, chooseCashNotificationMsg, rejectedMsg, acknowledgedMsg
from client.libs.network.ProtocolDatatypes import Int, Byte
from client.libs.Money import Money
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.MsgBoxMixin import MsgBoxMixin
from client.libs.gui.dialogs.SwitchInputFieldsMixin import SwitchInputFieldsMixin
from client.libs.TextOutputDispatcher import TextOutputDispatcher
import direct.gui.DirectGuiGlobals as DGG, client.libs.globalObjects as globalObjects

class AgreementDialog(GuiBuilder, Configurable, MsgBoxMixin, SwitchInputFieldsMixin):

    def __init__(self, ownPlayer, otherPlayer, cancelCallback):
        GuiBuilder.__init__(self)
        SwitchInputFieldsMixin.__init__(self)
        self.ownPlayer = ownPlayer
        self.otherPlayer = otherPlayer
        self.stakeMoney = 0
        self.cancelCallback = cancelCallback
        self.readyColor = Vec4(0, 0, 0, 1)
        self.choosingColor = Vec4(0, 0, 0, 1)
        self.lastSuccessFullChosenCash = '0'
        return

    def setReadyColor(self, color):
        self.readyColor = color
        return

    def setChoosingColorColor(self, color):
        self.choosingColor = color
        return

    def initDialogEntries(self):
        for elemName in ['moneyInputDollars', 'moneyInputCents', 'otherMoneyDollars', 'otherMoneyCents']:
            elem = self.getElementByName(elemName)
            if elem:
                elem.enterText('0')

        self.changeChoosingState(0, False)
        self.changeChoosingState(1, False)
        return

    def destroy(self):
        self.ownPlayer = None
        self.otherPlayer = None
        self.cancelCallback = None
        GuiBuilder.destroy(self)
        return

    def getConstants(self):
        return {'$yourName': (self.ownPlayer.getName()), '$opponentName': (self.otherPlayer.getName())}

    def changeChoosingWindowState(self, isReady, windowName):
        chooseGameWindowElement = self.getElementByName(windowName)
        if chooseGameWindowElement:
            if isReady:
                chooseGameWindowElement.fill.setColorScale(self.readyColor)
            else:
                chooseGameWindowElement.fill.setColorScale(self.choosingColor)
        return

    def changeChoosingState(self, player, isReady):
        if player == 0:
            self.changeChoosingWindowState(isReady, 'yourWindow')
        elif player == 1:
            self.changeChoosingWindowState(isReady, 'otherWindow')
        return

    def chooseCashMsgHandler(self, cash):
        self.setMoneyInputs(cash, 'otherMoneyDollars', 'otherMoneyCents')
        return

    def setMoneyInputs(self, cash, dollarElemName, centElemName):
        (dollars, cents) = Money.calcDollarsCents(int(cash))
        moneyInputElement = self.getElementByName(dollarElemName)
        if moneyInputElement:
            moneyInputElement.enterText(str(dollars))
        moneyInputElement = self.getElementByName(centElemName)
        if moneyInputElement:
            moneyInputElement.enterText(str(cents))
        return

    def offerReadyStateHandler(self, ownReady, otherReady):
        self.changeChoosingState(0, ownReady)
        self.changeChoosingState(1, otherReady)
        if ownReady and otherReady:
            self.bothReadyStateHandler()
        return

    def bothReadyStateHandler(self):
        self.msgBoxDisabledElements = self.disableElements()
        return

    def chooseCashAnswerHandler(self, question, answer):
        if answer.getID() == rejectedMsg:
            TextOutputDispatcher.writeScript(answer.getData()[1])
            self.setMoneyInputs(self.lastSuccessFullChosenCash, 'moneyInputDollars', 'moneyInputCents')
        elif answer.getID() == acknowledgedMsg:
            self.lastSuccessFullChosenCash = int(question.getData()[0])
        return

    def moneyInputDollarsTextEnteredHandler(self, input):
        self.moneyEnteredHandler()
        return

    def moneyInputCentsTextEnteredHandler(self, input):
        self.moneyEnteredHandler()
        return

    def moneyEnteredHandler(self):
        dollarInputElement = self.getElementByName('moneyInputDollars')
        centInputElement = self.getElementByName('moneyInputCents')
        moneyVal = -1
        if dollarInputElement and centInputElement:
            dollarStr = dollarInputElement.get()
            centStr = centInputElement.get()
            try:
                moneyVal = int(dollarStr) * 100 + int(centStr)
            except:
                moneyVal = -1

        if moneyVal < 0:
            self.setMoneyInputs(self.stakeMoney, 'moneyInputDollars', 'moneyInputCents')
        elif moneyVal != self.stakeMoney:
            self.stakeMoney = moneyVal
            MessageOut(chooseCashRequestMsg, Int(moneyVal))
        return

    def cancelClickHandler(self):
        if self.cancelCallback:
            self.cancelCallback()
        self.destroy()
        MessageOut(cancelAgreementMsg)
        return

    def okClickHandler(self):
        self.moneyEnteredHandler()
        pu = globalObjects.getPickerUpdater()
        if pu:
            pu.selectObject(self.otherPlayer)
        MessageOut(acceptAgreementMsg)
        return


# return  # was bare module-level return

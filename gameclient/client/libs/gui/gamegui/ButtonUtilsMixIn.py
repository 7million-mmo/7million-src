# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\ButtonUtilsMixIn.pyo
# Compiled at: 2009-12-01 03:22:30
from proto.framework.TextCatalog import TextCatalog
import client.libs.globalObjects as globalObjects
from client.libs.gui.gamegui.TooltipFactory import TooltipFactory
import direct.gui.DirectGuiGlobals as DGG

class ButtonUtilsMixIn:

    def createTooltip(self, button, **kwds):
        tooltipFactory = globalObjects.getTooltipFactory()
        if tooltipFactory:
            button.setTooltip(tooltipFactory.createTooltip(button, **kwds))
            button.getTooltip().reparentTo(globalObjects.getTopLeft())
            button.getTooltip().setPos(tooltipFactory.calcTooltipPosition(self, button.getTooltip(), TooltipFactory.Pivot))
            button.getTooltip().stash()
        return

    def showButton(self, name, enabled=True, update=True):
        for button in self.getButton(name):
            if button:
                button.show()

        self.__setButtonState(name, enabled, update)
        return

    def hideButton(self, name, update=True):
        for button in self.getButton(name):
            if button:
                button.hide()

        if update:
            self.update()
        return

    def __setButtonState(self, name, state, update):
        (button, buttonDisable) = self.getButton(name)
        if button:
            if buttonDisable and not button.isHidden() or not buttonDisable.isHidden():
                if state == DGG.NORMAL:
                    button.show()
                    buttonDisable.hide()
                else:
                    button.hide()
                    buttonDisable.show()
                if update:
                    self.update()
        return

    def disable(self, name, update=True):
        self.__setButtonState(name, DGG.DISABLED, update)
        return

    def enable(self, name, update=True):
        self.__setButtonState(name, DGG.NORMAL, update)
        return


# return  # was bare module-level return

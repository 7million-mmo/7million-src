# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\GuiFacade.pyo
# Compiled at: 2009-12-01 03:22:30
from proto.framework.Service import Service, handle
from client.libs.gui.gamegui.GameGUI import GameGUI
from client.libs.gui.LootContainerLogic import LootContainerLogic
from client.libs.gui.gamegui.TextArea import TextArea
from client.libs.gui.gamegui.MiniMap import MiniMap
from client.libs.gui.gamegui.MenuBar import MenuBar
from client.libs.gui.gamegui.FactionReputationColors import FactionReputationColors
from client.libs.gui.gamegui.ChatBubbleManager import ChatBubbleManager
from client.libs.TutorialLogic import isTutorialEnabled

class GuiFacade(Service):

    def __init__(self, messageDispatcher, answerDispatcher):
        GameGUI.instantiateSingleton('data/config/gameGui.ini')
        self.lcl = LootContainerLogic('data/config/lootContainerLogic.ini')
        self.miniMap = MiniMap.instantiateSingleton('data/config/miniMap.ini', messageDispatcher, answerDispatcher)
        self.menuBar = MenuBar('data/config/dialogs/menuBar_Layout.ini')
        self.textArea = TextArea.instantiateSingleton('data/config/dialogs/textArea.ini')
        FactionReputationColors.instantiateSingleton('data/config/factionReputationColors.ini')
        ChatBubbleManager.instantiateSingleton('data/config/chatBubbleManager.ini')
        Service.__init__(self, 'GuiFacade')
        self.activate()
        self.updateTutorialStatus(isTutorialEnabled())
        return

    def destroy(self):
        Service.destroy(self)
        for destroyable in [self.lcl, self.menuBar, self.textArea]:
            if destroyable is not None:
                destroyable.destroy()

        GameGUI.resetSingleton()
        self.lcl = None
        self.menuBar = None
        MiniMap.resetSingleton()
        self.miniMap = None
        TextArea.resetSingleton()
        self.textArea = None
        FactionReputationColors.resetSingleton()
        ChatBubbleManager.resetSingleton()
        return

    @handle('updateTutorialStatus')
    def updateTutorialStatus(self, isTutorialEnabled):
        gg = GameGUI.getSingleton()
        elements = [self.menuBar]
        if gg:
            elements.extend([gg.toolBar, gg.actionBar, gg.bagBar])
        for element in elements:
            if element is not None:
                if isTutorialEnabled:
                    element.hide()
                else:
                    element.show()

        self.miniMap.updateTutorialStatus(isTutorialEnabled)
        return


# return  # was bare module-level return

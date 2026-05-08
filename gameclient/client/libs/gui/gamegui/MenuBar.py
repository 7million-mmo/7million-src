# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\MenuBar.pyo
# Compiled at: 2009-12-01 03:22:30
from proto.framework.ServiceManager import ServiceManager
from proto.framework.Service import Service, Command, handle
from client.libs.gui.GuiBuilder import GuiBuilder

class MenuBar(GuiBuilder, Service):

    def __init__(self, configPath):
        GuiBuilder.__init__(self)
        self.buildGuiElements(configPath)
        self.setLookingForPlayersQueryActive(False)
        Service.__init__(self)
        self.addCommand(Command('setLookingForPlayersQueryActive', self.setLookingForPlayersQueryActive))
        self.activate()
        return

    def destroy(self):
        GuiBuilder.destroy(self)
        Service.destroy(self)
        return

    def hide(self):
        for elem in self.getRootElements():
            if elem is not None:
                elem.hide()

        return

    def show(self):
        for elem in self.getRootElements():
            if elem is not None:
                elem.show()

        return

    def __dispatch(self, command):
        sm = ServiceManager.getSingleton()
        if sm:
            sm.dispatch(command)
        return

    def mainMenuClickHandler(self):
        self.__dispatch('toggleMainMenu')
        return

    def lookingForPlayersClickHandler(self):
        self.__dispatch('toggleLookingForPlayers')
        return

    def lookingForPlayersActiveClickHandler(self):
        self.lookingForPlayersClickHandler()
        return

    def questLogClickHandler(self):
        self.__dispatch('toggleQuestLog')
        return

    def achievementLogClickHandler(self):
        self.__dispatch('toggleAchievementWindow')
        return

    def dressingRoomClickHandler(self):
        self.__dispatch('toggleDressingRoom')
        return

    @handle('setLookingForPlayersQueryActive')
    def setLookingForPlayersQueryActive(self, isActive):
        lookingForPlayers = self.getElementByName('lookingForPlayers')
        lookingForPlayersActive = self.getElementByName('lookingForPlayersActive')
        menuGroup = self.getElementByName('menuGroup')
        menuWindow = self.getElementByName('menuWindow')
        if lookingForPlayers and lookingForPlayersActive and menuGroup and menuWindow:
            if isActive:
                lookingForPlayersActive.show()
                lookingForPlayers.hide()
            else:
                lookingForPlayersActive.hide()
                lookingForPlayers.show()
            menuGroup.update()
            dimension = menuGroup.getDimensions()
            menuWindow.frame['frameSize'] = (0, dimension[0], dimension[2], 0)
        return


# return  # was bare module-level return

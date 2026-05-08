# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\CanSelectWorld.pyo
# Compiled at: 2009-12-01 03:22:27
from client.libs.gui.dialogs.WorldSelectionDialog import WorldSelectionDialog

class CanSelectWorld:

    def __init__(self, serverListRequestHandler):
        self.serverListRequestHandler = serverListRequestHandler
        self.worldSelectionDialog = None
        if self.serverListRequestHandler:
            (serverList, selected) = self.serverListRequestHandler.getServerList()
            self.worldSelectionDialog = WorldSelectionDialog('data/config/dialogs/worldSelectionDialog.ini', serverList, selected, self.selectWorldHandler)
            self.updateWorldLabel()
        return

    def destroy(self):
        if self.worldSelectionDialog is not None:
            self.worldSelectionDialog.destroy()
            self.worldSelectionDialog = None
        self.serverListRequestHandler = None
        return

    def changeWorldClickHandler(self):
        (worldList, idx) = self.serverListRequestHandler.getServerList()
        self.worldSelectionDialog.selectWorld(idx)
        self.worldSelectionDialog.unstash()
        return

    def selectWorldHandler(self, idx):
        self.serverListRequestHandler.setSelectedIndex(idx)
        self.updateWorldLabel()
        server = self.serverListRequestHandler.getSelectedServer()
        (success, result, msgBoxTxt, msgBoxButtons, msgBoxParams) = self.loginHandler.changeIPaddressPort(server.getAddress(), server.getPort())
        if not success:
            if msgBoxButtons:
                self.msgBoxEx(msgBoxTxt, msgBoxButtons, msgBoxParams, shadeScreen=True)
            else:
                self.msgBox(msgBoxTxt, shadeScreen=True)
        return

    def updateWorldLabel(self):
        if self.serverListRequestHandler is None:
            return
        (worldList, idx) = self.serverListRequestHandler.getServerList()
        if worldList:
            label = self.getElementByName('currentWorldLabel')
            if label is not None and idx is not None:
                label['text'] = worldList[idx].getName()
        return

    def selectWorld(self, worldName):
        if self.serverListRequestHandler is None:
            return
        (worldList, idx) = self.serverListRequestHandler.getServerList()
        if worldList:
            for idx in range(len(worldList)):
                world = worldList[idx]
                if world.getName() == worldName:
                    self.selectWorldHandler(idx)
                    break

        return


# return  # was bare module-level return

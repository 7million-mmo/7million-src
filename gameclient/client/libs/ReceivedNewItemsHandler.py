# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\ReceivedNewItemsHandler.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from panda3d.core import NodePath
from proto.framework.Service import Service, handle
from proto.framework.Configurable import Configurable
from proto.engine.TextureModel import TextureModel
from client.libs.network.Protocol import receivedNewItemsMsg
from client.libs.network.Handler import Handler
from client.libs.gui.PlaceVisualization import PlaceVisualization
from client.libs.utilities import getCorrectedPath
import client.libs.globalObjects as globalObjects

class ReceivedNewItemsHandler(Service, Configurable):

    def __init__(self, messageDispatcher, configPath):
        self.moneyIcon = None
        Service.__init__(self, 'ReceivedNewItemsHandler')
        Configurable.__init__(self, configPath)
        self.initialize()
        self.firstMoneySet = False
        self.pv = PlaceVisualization('data/config/PlaceIntoBag.ini')
        messageDispatcher.registerHandler(receivedNewItemsMsg, Handler(self.receivedNewItemsMsgHandler))
        self.activate()
        return

    def destroy(self):
        Service.destroy(self)
        self.pv.destroy()
        return

    def receivedNewItemsMsgHandler(self, itemList):
        itemFactory = globalObjects.itemFactory
        if itemFactory:
            for (bagID, slotID) in itemList:
                item = itemFactory.getItem(bagID, slotID)
                if item:
                    im = globalObjects.getIconResourceManager()
                    if im:
                        icon = im.getIcon(item.iconID)
                        self.pv.showPlacement(icon)

        return

    @handle('showMoneyPlacement')
    def showMoneyPlacement(self):
        if self.firstMoneySet and self.moneyIcon:
            icon = NodePath('')
            self.moneyIcon.instanceTo(icon)
            self.pv.showPlacement(icon)
        else:
            self.firstMoneySet = True
        return

    def setMoneyIcon(self, path):
        self.moneyIcon = TextureModel(path)
        return


# return  # was bare module-level return

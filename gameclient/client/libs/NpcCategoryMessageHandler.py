# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\NpcCategoryMessageHandler.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from panda3d.core import Vec3, Vec4, NodePath
from proto.framework.Configurable import Configurable
from proto.framework.Singleton import Singleton
from proto.engine.StaticModel import StaticModel
from client.libs.network.Protocol import npcCategoryNotificationMsg, NC_VendorBit
from client.libs.network.Protocol import NC_QuestGiverBit, NC_OffersQuestBit, NC_WillOfferQuestSoonBit, NC_QuestCanBeReturnedBit
from client.libs.network.Protocol import NC_RepeatableQuestCanBeReturnedBit, NC_OffersRepeatableQuestBit, NC_QuestCannotYetBeReturnedBit
from client.libs.network.Protocol import NC_OffersDailyQuestBit, NC_DailyQuestCanBeReturnedBit
from client.libs.network.Handler import Handler
from client.libs.PlayerCharacterRegistry import getPlayer

class NpcCategoryMessageHandler(Configurable, Singleton):

    def __init__(self, configPath, messageDispatcher):
        self.colorActive = Vec4(1, 1, 0.4, 1)
        self.colorRepeat = Vec4(0, 0, 1, 1)
        self.colorDaily = Vec4(0, 0.1, 1, 1)
        self.colorInactive = Vec4(0.5, 0.5, 0.5, 1)
        self.relativeDecorationPos = Vec3(0, 0, 0.75)
        self.getQuestModel = None
        self.returnQuestModel = None
        self.vendorModel = None
        Singleton.__init__(self)
        Configurable.__init__(self, configPath)
        self.initialize()
        messageDispatcher.registerHandler(npcCategoryNotificationMsg, Handler(self.npcCategoryNotificationHandler))
        return

    def npcCategoryNotificationHandler(self, objectID, bitfield):
        player = getPlayer(objectID)
        if player:
            player.setCategoryBits(bitfield)
            self.updatePlayerDecoration(player, bitfield)
        else:
            logging.warning("Player %r not found - Couldn't update category bitfields", objectID)
        return

    def updatePlayerDecoration(self, player, bitfield):
        (model, color) = self.computeModelAndColor(bitfield, self.getQuestModel, self.returnQuestModel, self.vendorModel)
        self.decorate(player, model, color, self.relativeDecorationPos)
        return

    def computeModelAndColor(self, bitfield, getQuestModel, returnQuestModel, vendorModel):
        if bitfield.getBit(NC_QuestCanBeReturnedBit):
            return (
             returnQuestModel, self.colorActive)
        elif bitfield.getBit(NC_RepeatableQuestCanBeReturnedBit):
            return (
             returnQuestModel, self.colorRepeat)
        elif bitfield.getBit(NC_DailyQuestCanBeReturnedBit):
            return (
             returnQuestModel, self.colorDaily)
        elif bitfield.getBit(NC_OffersQuestBit):
            return (
             getQuestModel, self.colorActive)
        elif bitfield.getBit(NC_OffersRepeatableQuestBit):
            return (
             getQuestModel, self.colorRepeat)
        elif bitfield.getBit(NC_OffersDailyQuestBit):
            return (
             getQuestModel, self.colorDaily)
        elif bitfield.getBit(NC_QuestCannotYetBeReturnedBit):
            return (
             returnQuestModel, self.colorInactive)
        elif bitfield.getBit(NC_WillOfferQuestSoonBit):
            return (
             getQuestModel, self.colorInactive)
        elif bitfield.getBit(NC_VendorBit):
            return (
             vendorModel, None)
        else:
            return (None, None)
        return

    def decorate(self, nodepath, model, color, relativePosition):
        name = 'NpcCategoryDecoration'
        nodepath.findAllMatches(name).detach()
        if model:
            if hasattr(nodepath, 'getAvatar'):
                position = Vec3(0, 0, 5)
                avatar = nodepath.getAvatar()
                if avatar:
                    position = avatar.billboardPosition
                newNP = NodePath(name)
                if color:
                    newNP.setColor(color)
                newNP.setLightOff()
                newNP.setBillboardAxis()
                newNP.setPos(position + relativePosition)
                newNP.reparentTo(nodepath)
                model.instanceTo(newNP)
                if hasattr(nodepath, 'setDecorationModelandCallback'):
                    nodepath.setDecorationModelandCallback(newNP, self.updatePlayerDecoration)
        return

    def setVendorModel(self, configPath):
        self.vendorModel = StaticModel(configPath)
        return

    def setGetQuestModel(self, configPath):
        self.getQuestModel = StaticModel(configPath)
        return

    def setReturnQuestModel(self, configPath):
        self.returnQuestModel = StaticModel(configPath)
        return

    def setColorActive(self, color):
        self.colorActive = color
        return

    def setColorRepeat(self, color):
        self.colorRepeat = color
        return

    def setColorInactive(self, color):
        self.colorInactive = color
        return

    def setColorDaily(self, color):
        self.colorDaily = color
        return

    def setRelativeDecorationPos(self, pos):
        self.relativeDecorationPos = pos
        return


# return  # was bare module-level return

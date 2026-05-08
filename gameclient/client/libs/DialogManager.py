# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\DialogManager.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.Singleton import Singleton
from client.libs.network.Message import MessageOut
from client.libs.network.Protocol import rejectOpenDialogMsg
from client.libs.AgreementMessageHandler import AgreementMessageHandler
from client.libs.QueryUserMessageHandler import QueryUserMessageHandler
from client.libs.QuestLog import QuestLog
from client.libs.VendorMessageHandler import VendorMessageHandler
from client.libs.FriendsListMessageHandler import FriendsListMessageHandler
from client.libs.LookingForPlayersMessageHandler import LookingForPlayersMessageHandler
from client.libs.AchievementLog import AchievementLog
from client.libs.MiniGames import MiniGames
from client.libs.gui.gamegui.GameGUI import GameGUI

class DialogManager(Singleton):

    def __init__(self, messageDispatcher, answerDispatcher, localSettings):
        Singleton.__init__(self)
        logging.info('creating quest environment...')
        self.questLog = QuestLog('data/config/questLog.ini', self, messageDispatcher, answerDispatcher, localSettings)
        logging.info('creating trade and duels environment...')
        self.agreementMessageHandler = AgreementMessageHandler(self, messageDispatcher, answerDispatcher)
        logging.info('creating vendor environment...')
        self.vendorMessageHandler = VendorMessageHandler(self, messageDispatcher, answerDispatcher)
        logging.info('creating query user environment...')
        self.queryUserMessageHandler = QueryUserMessageHandler(self, messageDispatcher)
        logging.info('creating friend list environment...')
        self.friendsListMessageHandler = FriendsListMessageHandler(self, messageDispatcher, localSettings)
        logging.info('creating looking for players environment...')
        self.lookingForPlayersMessageHandler = LookingForPlayersMessageHandler(self, answerDispatcher)
        achievementLog = AchievementLog.getSingleton()
        if achievementLog:
            achievementLog.setDialogManager(self)
        self.requestObjectIDList = set()
        return

    def destroy(self):
        self.closeAllDialogs()
        self.questLog.destroy()
        self.questLog = None
        self.agreementMessageHandler.destroy()
        self.agreementMessageHandler = None
        self.vendorMessageHandler.destroy()
        self.vendorMessageHandler = None
        self.queryUserMessageHandler.destroy()
        self.queryUserMessageHandler = None
        self.requestObjectIDList = None
        self.friendsListMessageHandler.destroy()
        self.friendsListMessageHandler = None
        self.lookingForPlayersMessageHandler.destroy()
        self.lookingForPlayersMessageHandler = None
        return

    def __isMinigamePlayed(self):
        ret = False
        minigames = MiniGames.getSingleton()
        if minigames and minigames.isAMinigameActivated():
            ret = True
        return ret

    def __isOpenDialogAllowedForObject(self, objectID):
        ret = not self.__isMinigamePlayed()
        ret = ret and self.questLog.isOpenDialogRequestAllowedForObject(objectID)
        ret = ret and self.agreementMessageHandler.isOpenDialogRequestAllowedForObject(objectID)
        ret = ret and self.vendorMessageHandler.isOpenDialogRequestAllowedForObject(objectID)
        ret = ret and self.queryUserMessageHandler.isOpenDialogRequestAllowedForObject(objectID)
        ret = ret and self.friendsListMessageHandler.isOpenDialogRequestAllowedForObject(objectID)
        ret = ret and self.lookingForPlayersMessageHandler.isOpenDialogRequestAllowedForObject(objectID)
        return ret

    def isOpenDialogRequestAllowedForObject(self, objectID):
        if self.__isMinigamePlayed():
            return False
        self.requestObjectIDList.add(objectID)
        return True

    def isOpenDialogAllowedForObject(self, objectID, serial, isServerMsgboxDialog=False):
        if objectID in self.requestObjectIDList:
            ret = True
            self.requestObjectIDList.clear()
            if isServerMsgboxDialog:
                self.queryUserMessageHandler.closeMsgboxDialog()
            else:
                self.closeAllDialogs(includingServerMessages=False)
        else:
            if isServerMsgboxDialog:
                ret = not self.__isMinigamePlayed()
                if ret:
                    ret = self.queryUserMessageHandler.isOpenServerMsgboxDialogRequestAllowedForObject(objectID)
            else:
                ret = self.__isOpenDialogAllowedForObject(objectID)
            if not ret and serial:
                MessageOut(rejectOpenDialogMsg, serial)
        return ret

    def closeAllDialogs(self, includingServerMessages=True):
        self.agreementMessageHandler.cancelDialog()
        self.vendorMessageHandler.cancelDialog()
        self.queryUserMessageHandler.closeDialog()
        if includingServerMessages:
            self.queryUserMessageHandler.closeMsgboxDialog()
        self.questLog.questCloseQuestDialogs()
        self.friendsListMessageHandler.closeDialog()
        self.lookingForPlayersMessageHandler.closeDialog()
        achievementLog = AchievementLog.getSingleton()
        if achievementLog:
            achievementLog.closeAchievementWindow()
        gui = GameGUI.getSingleton()
        if gui:
            gui.closeCharacterWindows()
        return


# return  # was bare module-level return

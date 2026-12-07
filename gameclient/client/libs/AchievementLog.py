# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\AchievementLog.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.TextCatalog import TextCatalog
from proto.framework.Service import Service, Command
from proto.framework.Singleton import Singleton
from client.libs.Achievement import Achievement, AchievementBool, AchievementProgress, AchievementMeta, createAchievementClass
from client.libs.gui.dialogs.AchievementsDialog import AchievementsDialog
from client.libs.network.ProtocolDatatypes import StableID, Byte, Date, Time, Boolean, ProgressInt
from client.libs.network.Protocol import achievementStatesLogMsg, updatedAchievementStatesMsg, achievementNotificationMsg
from client.libs.network.Handler import Handler
from client.libs.PlayerCharacterRegistry import getOwnPlayer, getPlayer
from client.libs.TutorialLogic import isTutorialEnabled
from functools import reduce

class AchievementLog(Service, Singleton):

    def __init__(self, messageDispatcher):
        self.achievements = {}
        self.__categoryNameToID = {}
        self.dialog = None
        self.dialogManager = None
        self.firstCategory = TextCatalog.getClienttext('achievementFirstCategory')
        messageDispatcher.registerHandler(achievementStatesLogMsg, Handler(self.achievementStatesLogHandler))
        messageDispatcher.registerHandler(updatedAchievementStatesMsg, Handler(self.updatedAchievementStatesHandler))
        messageDispatcher.registerHandler(achievementNotificationMsg, Handler(self.achievementNotificationHandler))
        Service.__init__(self)
        self.addCommand(Command('toggleAchievementWindow', self.toggleAchievementWindow))
        self.activate()
        return

    def destroy(self):
        if self.dialog:
            self.dialog.destroy()
            self.dialog = None
        self.achievements = {}
        self.__categoryNameToID = {}
        Service.destroy(self)
        return

    def setDialogManager(self, dialogManager):
        self.dialogManager = dialogManager
        return

    def getAchievement(self, id):
        return self.achievements.get(id)

    def initializeDialog(self):
        self.dialog = AchievementsDialog('data/config/dialogs/achievementsDialog.ini', self)
        if self.dialog:
            self.dialog.stash()
        return

    def closeAchievementWindow(self):
        if self.dialog:
            if not self.dialog.stashed:
                self.dialog.stash()
        return

    def toggleAchievementWindow(self):
        if self.dialog:
            if self.dialog.stashed:
                if self.dialogManager:
                    self.dialogManager.closeAllDialogs(includingServerMessages=False)
                self.dialog.unstash()
            else:
                self.dialog.stash()
        return

    def achievementStatesLogHandler(self, achievements):
        for achievement in achievements:
            ac = createAchievementClass(*achievement)
            if ac.stableID in self.achievements:
                logging.error('Encountered duplicate achievement ID: %r - the old achievement will get overwritten', ac.stableID)
            self.achievements[ac.stableID] = ac

        self.__buildCategoryMapping()
        self.initializeDialog()
        messenger.send('achievementStatesChanged', [self.getAchievementTitles()])
        return

    def updatedAchievementStatesHandler(self, achievements):
        if isTutorialEnabled():
            return
        achievementsToUpdate = []
        for achievement in achievements:
            ac = createAchievementClass(*achievement)
            achievementsToUpdate.append(ac)
            oldState = self.getAchievement(ac.stableID)
            if oldState:
                self.achievements[ac.stableID] = ac
                if ac.isFullAchievement and ac.isCompleted() and not oldState.isCompleted():
                    messenger.send({(Achievement.Bronze): 'achievementUnlockedBronze', (Achievement.Silver): 'achievementUnlockedSilver', 
                       (Achievement.Gold): 'achievementUnlockedGold', 
                       (Achievement.Diamond): 'achievementUnlockedDiamond'}.get(ac.value, 'achievementUnlockedBronze'), [getOwnPlayer(), ac.getName(), ac.getTitle() != ''])
                    messenger.send('achievementUnlocked', [getOwnPlayer(), ac])
            else:
                logging.error("Got an update for an achievement that wasn't originally in the log: %r", ac.stableID)

        if self.dialog:
            self.dialog.update(self, achievementsToUpdate)
        messenger.send('achievementStatesChanged', [self.getAchievementTitles()])
        return

    def achievementNotificationHandler(self, objectID, stableID):
        ac = self.getAchievement(stableID)
        if ac:
            player = getPlayer(objectID)
            if player:
                messenger.send({(Achievement.Bronze): 'achievementUnlockedBronze', (Achievement.Silver): 'achievementUnlockedSilver', 
                   (Achievement.Gold): 'achievementUnlockedGold', 
                   (Achievement.Diamond): 'achievementUnlockedDiamond'}.get(ac.value, 'achievementUnlockedBronze'), [player, ac.getName(), ac.getTitle() != ''])
                messenger.send('achievementUnlocked', [player, ac])
            else:
                logging.error('Got an achievement notification for an unknown player: %s', objectID)
        else:
            logging.error("Got a notification for an achievement that wasn't originally in the log: %r", stableID)
        return

    def __buildCategoryMapping(self):
        for ac in self.achievements.values():
            if ac.isFullAchievement:
                category = ac.getCategory()
                if category not in self.__categoryNameToID:
                    self.__categoryNameToID[category] = ac.getCategoryID()

        return

    def getAchievementsCategories(self):
        categories = [key for (key, value) in sorted(self.__categoryNameToID.items())]
        firstID = self.__categoryNameToID.get(self.firstCategory)
        if firstID in categories:
            categories.remove(firstID)
            categories.insert(0, firstID)
        return categories

    def getAchievementsForCategory(self, categoryID):
        if categoryID in list(self.__categoryNameToID.values()):
            idx = list(self.__categoryNameToID.values()).index(categoryID)
            catName = list(self.__categoryNameToID.keys())[idx]
            achievementsForCategory = [ac for ac in self.achievements.values() if ac.isFullAchievement == True if ac.getCategory() == catName]
            # Py3 port: the decompiler mangled these comprehensions (`_[n]`).
            completed = [id for (value, date, time, id) in sorted([(ac.value, ac.fulfillmentDate.value, ac.fulfillmentTime.value, ac.stableID) for ac in achievementsForCategory if ac.isCompleted()], reverse=True)]
            uncompleted = [id for (order, id) in sorted([(int(ac.displayOrder), ac.stableID) for ac in achievementsForCategory if not ac.isCompleted()])]
            return completed + uncompleted
        else:
            return []
        return

    def __getCompletedAchievements(self):
        for ac in self.achievements.values():
            if ac.isFullAchievement and ac.isCompleted():
                yield ac

        return

    def getAchievementsSummary(self):
        counts = [
         0, 0, 0, 0]
        mapping = {(Achievement.Bronze): 3, (Achievement.Silver): 2, 
           (Achievement.Gold): 1, 
           (Achievement.Diamond): 0}
        for ac in self.__getCompletedAchievements():
            counts[mapping.get(ac.value, 3)] += 1

        return counts

    def getAchievementsCompleted(self):
        achievementsCompleted = reduce(int.__add__, self.getAchievementsSummary())
        numAchievements = len(self.achievements)
        return (achievementsCompleted, numAchievements)

    def getRecentAchievements(self, numRecentAchievments):
        return [stableID for (date, time, stableID) in sorted([(ac.fulfillmentDate.value, ac.fulfillmentTime.value, ac.stableID) for ac in self.__getCompletedAchievements()], reverse=True)[:numRecentAchievments]]

    def getAchievementTitles(self):
        return sorted(list(set([ac.getTitle() for ac in self.__getCompletedAchievements() if ac.hasTitle()])))

    def getAchievementIDByTitle(self, title):
        acID = None
        for ac in self.achievements.values():
            if ac.getTitle() == title:
                acID = ac.stableID

        return acID


# return  # was bare module-level return

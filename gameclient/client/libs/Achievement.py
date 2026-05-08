# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\Achievement.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.TextCatalog import TextCatalog
from client.libs.network.ProtocolDatatypes import StableID, Byte, Boolean, Date, Time, ProgressInt, DisplayOrder

class Achievement:
    Bronze = 1
    Silver = 2
    Gold = 3
    Diamond = 4
    Description = 'description'
    Title = 'title'
    Name = 'name'
    Category = 'category'

    def __init__(self, stableID, value, displayOrder, completed, isFullAchievement, fulfillmentDate, fulfillmentTime):
        self.stableID = stableID
        self.value = value
        self.displayOrder = displayOrder
        self.completed = completed
        self.isFullAchievement = isFullAchievement
        self.fulfillmentDate = fulfillmentDate
        self.fulfillmentTime = fulfillmentTime
        return

    def __getTextID(self, kind):
        return '%s.%s' % (str(self.stableID), kind)

    def getTitleID(self):
        return self.__getTextID(Achievement.Title)

    def getNameID(self):
        return self.__getTextID(Achievement.Name)

    def getDescriptionID(self):
        return self.__getTextID(Achievement.Description)

    def getCategoryID(self):
        return self.__getTextID(Achievement.Category)

    def getTitle(self):
        return TextCatalog.getAchievements(self.getTitleID())

    def hasTitle(self):
        if TextCatalog.hasAchievements(self.getTitleID()):
            if self.getTitle():
                return True
        return False

    def getName(self, client_language=None):
        return TextCatalog.getAchievements(self.getNameID(), client_language=client_language)

    def hasName(self):
        if TextCatalog.hasAchievements(self.getNameID()):
            if self.getName():
                return True
        return False

    def getDescription(self):
        return TextCatalog.getAchievements(self.getDescriptionID())

    def getCategory(self):
        return TextCatalog.getAchievements(self.getCategoryID())

    def getFormatedDateString(self):
        return self.fulfillmentDate.value.strftime('%x')

    def getFormatedTimeString(self):
        return self.fulfillmentTime.value.strftime('%X')

    def isCompleted(self):
        return self.completed

    def getValueAsName(self, client_language=None):
        return TextCatalog.getClienttext(self.__valueAsKeyForClientText(), client_language=client_language)

    def __valueAsKeyForClientText(self):
        if Achievement.Bronze == self.value:
            return 'achievementsValueBronze'
        elif Achievement.Silver == self.value:
            return 'achievementsValueSilver'
        elif Achievement.Gold == self.value:
            return 'achievementsValueGold'
        elif Achievement.Diamond == self.value:
            return 'achievementsValueDiamond'
        else:
            return 'default'
        return


class AchievementBool(Achievement):

    def __init__(self, stableID, value, displayOrder, isFullAchievement, fulfillmentDate, fulfillmentTime, completed):
        Achievement.__init__(self, stableID, value, displayOrder, completed, isFullAchievement, fulfillmentDate, fulfillmentTime)
        return

    def getAchievementType(self):
        return 'AchievementBool'


class AchievementProgress(Achievement):

    def __init__(self, stableID, value, displayOrder, isFullAchievement, fulfillmentDate, fulfillmentTime, completed, progress):
        Achievement.__init__(self, stableID, value, displayOrder, completed, isFullAchievement, fulfillmentDate, fulfillmentTime)
        self.progress = progress
        return

    def getAchievementType(self):
        return 'AchievementProgress'


class AchievementMeta(Achievement):

    def __init__(self, stableID, value, displayOrder, fulfillmentDate, fulfillmentTime, completed, subAchievements):
        Achievement.__init__(self, stableID, value, displayOrder, completed, Boolean(True), fulfillmentDate, fulfillmentTime)
        self.subAchievements = [achievementID for (achievementID,) in subAchievements]
        return

    def getAchievementType(self):
        return 'AchievementMeta'


def createAchievementClass(achievementID, value, displayOrder, completed, fullAchievement, date, time, criteria):
    if list(criteria.keys())[0]:
        return AchievementMeta(achievementID, value, displayOrder, date, time, completed, *criteria[True])
    else:
        (subtype,) = criteria[False]
        if list(subtype.keys())[0]:
            return AchievementProgress(achievementID, value, displayOrder, fullAchievement, date, time, completed, *subtype[True])
        else:
            return AchievementBool(achievementID, value, displayOrder, fullAchievement, date, time, completed)
    return


# return  # was bare module-level return

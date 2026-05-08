# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\FactionReputationColors.pyo
# Compiled at: 2009-12-01 03:22:30
from panda3d.core import Vec4, TextPropertiesManager, TextProperties
from proto.framework.Configurable import Configurable
from proto.framework.Singleton import Singleton
from client.libs.PlayerCharacterRegistry import getOwnPlayer

class FactionReputationColors(Singleton, Configurable):
    defaultColor = Vec4(1, 1, 1, 1)
    defaultPropertyName = 'FactionReputationColorDefault'
    reputationLevelHonored = 5
    reputationLevelHired = 4
    reputationLevelWanted = 3
    reputationLevelFriendly = 2
    reputationLevelNeutral = 1
    reputationLevelUnfriendly = 0

    def __init__(self, configPath):
        self.__colorTable = {}
        self.__propertyNameTable = {}
        Configurable.__init__(self, configPath)
        self.initialize()
        self.__registerColorsWithTextPropertiesManager()
        return

    def __registerColorsWithTextPropertiesManager(self):
        tpMgr = TextPropertiesManager.getGlobalPtr()
        if tpMgr:
            for (key, value) in list(self.__colorTable.items()):
                tp = TextProperties()
                tp.setTextColor(value)
                propertyName = 'FactionReputationColor%d' % key
                tpMgr.setProperties(propertyName, tp)
                self.__propertyNameTable[key] = propertyName

            tp = TextProperties()
            tp.setTextColor(FactionReputationColors.defaultColor)
            tpMgr.setProperties(FactionReputationColors.defaultPropertyName, tp)
        return

    def getColor(self, reputation):
        return self.__colorTable.get(reputation, FactionReputationColors.defaultColor)

    def getTextPropertyName(self, reputation):
        return self.__propertyNameTable.get(reputation, FactionReputationColors.defaultPropertyName)

    def setDefaultColor(self, value):
        FactionReputationColors.defaultColor = value
        return

    def loadReputationColorsData(self, data):
        self.__colorTable = dict([(int(key), value) for (key, value) in list(data.items())])
        return


def getReputationColor(reputation):
    frc = FactionReputationColors.getSingleton()
    if frc:
        return frc.getColor(reputation)
    else:
        return FactionReputationColors.defaultColor
    return


def getOwnReputationColorPropertyForNPC(npc):
    own = getOwnPlayer()
    if own and npc:
        frc = FactionReputationColors.getSingleton()
        if frc:
            npcFaction = npc.getFaction()
            factionReputationRanks = own.getFactionReputationRanks()
            rank = factionReputationRanks.get(npcFaction, None)
            if rank:
                return frc.getTextPropertyName(rank)
    return ''


# return  # was bare module-level return

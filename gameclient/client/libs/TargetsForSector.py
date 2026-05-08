# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\TargetsForSector.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.Configurable import Configurable

class TargetsForSector(Configurable):

    def __init__(self, configpath, sectorRegistry):
        self.sectorRegistry = sectorRegistry
        Configurable.__init__(self, configpath)
        self.initialize()
        self.outerSectorIDsWithNameSorted = self.__makeOuterSectorIDsWithNameSorted()
        return

    def destroy(self):
        self.sectorRegistry = None
        return

    def __makeOuterSectorIDsWithNameSorted(self):
        result = []
        for sectorID in self.outerSectorToTargets:
            result.append((sectorID, self.__sectorName(sectorID)))

        result.sort(key=lambda x: x[1])
        return result

    def loadData(self, section, data):
        if section == 'OuterSectorToTargets':
            self.outerSectorToTargets = self.__makeOuterSectorToTargets(data)
        elif section == 'SectorToOuterSector':
            self.sectorToOuterSector = self.__convertKeysToInt(data)
        elif section == 'StableIDtoSectorID':
            self.stableIDToSectorID = self.__convertKeysToInt(data)
        else:
            logging.error('Unknown sectrion %s in TargetsForSector' % section)
        return

    def __makeOuterSectorToTargets(self, data):
        result = self.__convertKeysToInt(data)
        for (outerSector, targets) in result.items():
            for each in targets:
                sectorID = each[0]
                stableID = each[1]
                each[0] = stableID
                each[1] = self.__sectorName(sectorID)

            targets.sort(key=lambda x: x[1])

        return result

    def __convertKeysToInt(self, data):
        result = {}
        for (key, value) in data.items():
            result[int(key)] = value

        return result

    def __sectorName(self, sectorID):
        sector = self.sectorRegistry.sectors[sectorID]
        return sector.getName()

    def getOuterSectorIDsWithNameSorted(self):
        return self.outerSectorIDsWithNameSorted

    def getOuterSectorIDToSelect(self):
        sector = self.sectorRegistry.getCurrentSector()
        if sector:
            sectorID = sector.getId()
            return self.sectorToOuterSector.get(sectorID, sectorID)
        else:
            return
        return

    def getTargetsForOuterSectorSorted(self, outerSectorID):
        return self.outerSectorToTargets.get(outerSectorID, [])

    def getSectorIDforStableID(self, stableID):
        return self.stableIDToSectorID.get(stableID)


# return  # was bare module-level return

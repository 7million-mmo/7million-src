# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gameobjects\Protection.pyo
# Compiled at: 2009-12-01 03:22:34
import logging
from proto.framework.TextCatalog import TextCatalog
from client.libs.network.ProtocolDatatypes import ObjectID
from client.libs.gui.gamegui.ColorCodeManager import ColorCodeManager
import client.libs.globalObjects as globalObjects

class Protection:

    def __init__(self):
        self.__protectors = []
        self.__protectees = []
        self.__protectorsNames = []
        self.__protecteesNames = []
        return

    def __getNamesFromObjectIDs(self, objectIDs):
        sr = globalObjects.sectorRegistry
        if sr:
            sector = sr.getCurrentSector()
            if sector:
                return [object for object in sector.getObjects(objectIDs)]
        logging.warning('SectorRegistry or currentSector not valid, returning empty name list')
        return []

    def setProtectors(self, protectors):
        self.__protectors = [protector for (protector,) in protectors]
        self.__protectorsNames = self.__getNamesFromObjectIDs(self.__protectors)
        return

    def getProtectors(self):
        return self.__protectors

    def setProtectees(self, protectees):
        self.__protectees = [protectee for (protectee,) in protectees]
        self.__protecteesNames = self.__getNamesFromObjectIDs(self.__protectees)
        return

    def getProtectees(self):
        return self.__protectees

    def hasProtectees(self):
        return len(self.__protectees) > 0

    def isProtected(self):
        return self.__protectors and self.__isActive(self.__protectors)

    def __isActive(self, pList):
        return len(pList) > 0

    def __isKnown(self, pList):
        return self.__isActive(pList) and pList.count(ObjectID(0)) == 0

    def __getListText(self, textResource, elementList, elementNames):
        if self.__isActive(elementList) and self.__isKnown(elementList):
            returnText = '\n' + TextCatalog.getClienttext(textResource, elements=(', ').join([element for element in elementNames]))
        else:
            returnText = ''
        return returnText

    def getProtectorsText(self):
        return self.__getListText('tooltipProtected', self.__protectors, self.__protectorsNames)

    def getProtecteesText(self):
        return self.__getListText('tooltipProtects', self.__protectees, self.__protecteesNames)

    def getProtectorsProtecteesExtraLineBreak(self):
        if self.isProtected() or self.hasProtectees():
            return '\n'
        else:
            return ''
        return

    def getColorFromCode(self, code):
        return ColorCodeManager.getColor(code)

    def getTooltipBorderColor(self):
        if self.isProtected():
            colorName = self.getColorFromCode('gameObjectDanger')
        else:
            colorName = self.getColorFromCode('gameObjectSafe')
        return colorName


# return  # was bare module-level return

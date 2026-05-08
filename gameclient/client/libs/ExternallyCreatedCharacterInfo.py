# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\ExternallyCreatedCharacterInfo.pyo
# Compiled at: 2009-12-01 03:22:38
from proto.framework.Configurable import Configurable, ConfigurableCache

class ExternallyCreatedCharacterInfo(Configurable):

    def __init__(self, configPath):
        self.__bodytype = 3
        self.__shirt = 0
        self.__name = ''
        self.__faction = 979
        self.__promoCode = ''
        self.__facialHair = 0
        self.__face = 0
        self.__hair = 0
        self.__item = 0
        self.__legs = 0
        self.__skinColor = 0
        self.__shoes = 0
        self.__money = 0
        self.__hasPromoCode = False
        self.__hasItem = False
        self.__hasCharacterInfo = False
        self.__hasMoney = False
        Configurable.__init__(self, configPath, overrideCache=ConfigurableCache())
        self.initialize()
        return

    def hasCharacterInfo(self):
        return self.__hasCharacterInfo

    def hasItem(self):
        return self.__hasItem

    def hasPromoCode(self):
        return self.__hasPromoCode

    def hasMoney(self):
        return self.__hasMoney

    def setBodytype(self, value):
        self.__bodytype = value
        return

    def getBodytype(self):
        return self.__bodytype

    def setShirt(self, value):
        self.__shirt = value
        return

    def getShirt(self):
        return self.__shirt

    def setName(self, value):
        self.__name = value
        return

    def getName(self):
        return self.__name

    def setFaction(self, value):
        self.__faction = value
        return

    def getFaction(self):
        return self.__faction

    def setPromoCode(self, value):
        self.__promoCode = value
        return

    def getPromoCode(self):
        return self.__promoCode

    def setFacialHair(self, value):
        self.__facialHair = value
        return

    def getFacialHair(self):
        return self.__facialHair

    def setFace(self, value):
        self.__face = value
        return

    def getFace(self):
        return self.__face

    def setHair(self, value):
        self.__hair = value
        return

    def getHair(self):
        return self.__hair

    def setItem(self, value):
        self.__item = value
        return

    def getItem(self):
        return self.__item

    def setLegs(self, value):
        self.__legs = value
        return

    def getLegs(self):
        return self.__legs

    def setSkinColor(self, value):
        self.__skinColor = value
        return

    def getSkinColor(self):
        return self.__skinColor

    def setShoes(self, value):
        self.__shoes = value
        return

    def getShoes(self):
        return self.__shoes

    def setMoney(self, value):
        self.__money = value
        return

    def getMoney(self):
        return self.__money

    def loadCharacterData(self, data):
        self.__hasCharacterInfo = True
        self.setName(data.get('name', ''))
        self.setFaction(data.get('faction', 979))
        self.setBodytype(data.get('bodytype', 0))
        self.setSkinColor(data.get('clothing1', 0))
        self.setFace(data.get('clothing2', 0))
        self.setHair(data.get('clothing3', 0))
        self.setFacialHair(data.get('clothing4', 0))
        self.setShirt(data.get('clothing5', 0))
        self.setLegs(data.get('clothing6', 0))
        self.setShoes(data.get('clothing7', 0))
        return

    def loadPromoCodeData(self, data):
        self.__hasPromoCode = True
        self.setPromoCode(data.get('promoCode', 0))
        return

    def loadItemData(self, data):
        self.__hasItem = True
        self.setItem(data.get('item', 0))
        return

    def loadMoneyData(self, data):
        self.__hasMoney = True
        self.setMoney(data.get('money', 0))
        return


# return  # was bare module-level return

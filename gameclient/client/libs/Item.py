# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\Item.pyo
# Compiled at: 2009-12-01 03:22:38
import logging, textwrap
from proto.framework.TextCatalog import TextCatalog
from proto.game.CooldownCounter import CooldownCounter
from proto.engine.Clothing import ClothingRegistry
from client.libs.Bag import Bag
from client.libs.Money import Money
from client.libs.network.ProtocolDatatypes import ObjectID, Short
from client.libs.network.Protocol import rarityCodeToString, bindingCodeToString, factionIDToString, slotIndexToString, clothRatingToString
from client.libs.network.Protocol import BS_BreakInNotYetStarted, BS_BreakInStarted, BS_BreakInFailed, BS_BreakInSolved, BS_BreakInSolvedCompletely
from client.libs.network.Protocol import IC_COOLNESS, IC_FACTIONLEVEL, IC_POPULARITY, IC_SKILL_LEVEL, IC_SUBSCRIPTION, IC_DUELLISTLEVEL, FT_LAWFORD, FT_CURAM, FT_STIMATO, FT_PIRATES, SI_Accessory1, SI_Accessory2
from client.libs.network.ProtocolDatatypes import Byte
from client.libs.AccountStateMessageHandler import AccountStateMessageHandler
from client.libs.PlayerCharacterRegistry import getOwnPlayer, getPlayerName
from client.libs.ObjectDictionary import ObjectDictionary
from client.libs.gui.gamegui.ColorCodeManager import ColorCodeManager
from client.libs.gui.gamegui.utilities import getRankName
from client.libs.gameobjects.GameObject import ObjectIDMixin
from client.libs.TextOutputDispatcher import TextOutputDispatcher
from client.libs.utilities import getSecondsAsFormatedTime

class ItemCommon():

    def __init__(self, stableID, price, coinPrice, requiredSkill, stacking, rarity, isQuestRelevant, binding, isBound, isLocked, isPlaceHolder, isNew, iconID, itemConditions):
        self.stableID = stableID
        self.price = price
        self.coinPrice = coinPrice
        self.requiredSkill = requiredSkill
        self.stacking = stacking
        self.rarity = rarity
        self.isQuestRelevant = isQuestRelevant
        self.binding = binding
        self.iconID = iconID
        self.bound = isBound
        self.locked = isLocked
        self.placeHolder = isPlaceHolder
        self.isNew = isNew
        self.itemConditions = dict([d for (d,) in itemConditions])
        return


class Item():
    relBuyPrice = None
    relSellPrice = None
    TooltipWrap = 30

    @staticmethod
    def getRelBuyPrice():
        return Item.relBuyPrice

    @staticmethod
    def setRelBuyPrice(relBuyPrice):
        Item.relBuyPrice = relBuyPrice
        return

    @staticmethod
    def getRelSellPrice():
        return Item.relSellPrice

    @staticmethod
    def setRelSellPrice(relSellPrice):
        Item.relSellPrice = relSellPrice
        return

    def __init__(self, itemCommonPart):
        self.stableID = itemCommonPart.stableID
        self.price = itemCommonPart.price
        self.coinPrice = itemCommonPart.coinPrice
        self.requiredSkill = itemCommonPart.requiredSkill
        self.stacking = itemCommonPart.stacking
        self.rarity = itemCommonPart.rarity
        self.isQuestRelevant = itemCommonPart.isQuestRelevant
        self.binding = itemCommonPart.binding
        self.iconID = itemCommonPart.iconID
        self.bound = itemCommonPart.bound
        self.locked = itemCommonPart.locked
        self.placeHolder = itemCommonPart.placeHolder
        self.isNew = itemCommonPart.isNew
        self.itemConditions = itemCommonPart.itemConditions
        self.vendorItem = False
        return

    def destroy(self):
        return

    def outputReceivedText(self):
        if self.isNew:
            TextOutputDispatcher.writeClienttext('chatPlayerReceived', item_name=self.getName())
        return

    def getClass(self):
        return 'Default'

    def getName(self):
        return TextCatalog.getItem(self.stableID)

    def getNameText(self):
        return '\x01' + self.getRarityString() + '\x01' + self.getName() + '\x02\n'

    def getTypeText(self):
        return ''

    def getTooltipText(self):
        return ''

    def __attachStringEscape(self, s):
        if len(s) > 0:
            s += '\n'
        return s

    def getQuestItemBindingText(self):
        questvalue = self.__attachStringEscape(TextCatalog.getClienttext('tooltipQuestRelevant' + str(self.isQuestRelevant)))
        if self.isBound():
            bindingValue = self.__attachStringEscape(TextCatalog.getClienttext('tooltipIsBound'))
        else:
            bindingValue = self.__attachStringEscape(TextCatalog.getClienttext('tooltip' + bindingCodeToString[self.binding]))
        return questvalue + bindingValue

    def getRequiredSkillText(self):
        logging.warning('Remove call to this function')
        return ''

    def isSkillLevelConditionMet(self):
        ownPlayer = getOwnPlayer()
        condExists = False
        condMet = True
        level = 0
        if IC_SKILL_LEVEL in self.itemConditions:
            condExists = True
            (level,) = self.itemConditions[IC_SKILL_LEVEL]
            if ownPlayer:
                ownSkillLevel = ownPlayer.getSkillLevel()
            else:
                ownSkillLevel = 0
            if ownSkillLevel < level:
                condMet = False
        return (
         condExists, condMet, level)

    def isCoolnessConditionMet(self):
        ownPlayer = getOwnPlayer()
        condExists = False
        condMet = True
        rank = 0
        if IC_COOLNESS in self.itemConditions:
            condExists = True
            (rank,) = self.itemConditions[IC_COOLNESS]
            if ownPlayer:
                ownCoolnessRank = ownPlayer.getCoolnessRank()
            else:
                ownCoolnessRank = 0
            if ownCoolnessRank < rank:
                condMet = False
        return (
         condExists, condMet, rank)

    def isPopularityConditionMet(self):
        ownPlayer = getOwnPlayer()
        condExists = False
        condMet = True
        rank = 0
        if IC_POPULARITY in self.itemConditions:
            condExists = True
            (rank,) = self.itemConditions[IC_POPULARITY]
            if ownPlayer:
                ownPopularity = ownPlayer.getPopularityRank()
            else:
                ownPopularity = 0
            if ownPopularity < rank:
                condMet = False
        return (
         condExists, condMet, rank)

    def isFactionLevelConditionMet(self):
        ownPlayer = getOwnPlayer()
        condExists = False
        condMet = True
        faction = 0
        rank = 0
        if IC_FACTIONLEVEL in self.itemConditions:
            condExists = True
            (faction, rank) = self.itemConditions[IC_FACTIONLEVEL]
            ownFactionReputationRank = 0
            if ownPlayer:
                factionReputationRanks = ownPlayer.getFactionReputationRanks()
                if factionReputationRanks and len(factionReputationRanks) > 0:
                    ownFactionReputationRank = factionReputationRanks[faction]
            if ownFactionReputationRank < rank:
                condMet = False
        return (
         condExists, condMet, faction, rank)

    def isSubscriptionConditionMet(self):
        condExists = False
        condMet = True
        if IC_SUBSCRIPTION in self.itemConditions:
            condExists = True
            asmh = AccountStateMessageHandler.getSingleton()
            if asmh and asmh.subscriptionStatus == 0:
                condMet = False
        return (
         condExists, condMet)

    def isDuellistConditionMet(self):
        ownPlayer = getOwnPlayer()
        condExists = False
        condMet = True
        rank = 0
        if IC_DUELLISTLEVEL in self.itemConditions:
            condExists = True
            (rank,) = self.itemConditions[IC_DUELLISTLEVEL]
            if ownPlayer:
                ownDuellistRank = ownPlayer.getDuellistRank()
            else:
                ownDuellistRank = 0
            if ownDuellistRank < rank:
                condMet = False
        return (
         condExists, condMet, rank)

    def getItemConditionsText(self):
        text = ''
        if self.itemConditions and len(self.itemConditions) > 0:
            (condExists, condMet, level) = self.isSkillLevelConditionMet()
            if condExists:
                if condMet:
                    textstyle = 'itemRequirementMet'
                else:
                    textstyle = 'itemRequirementNotMet'
                text = text + '\n' + '\x01' + textstyle + '\x01' + TextCatalog.getClienttext('tooltipItemConditionSkillLevel', decodeStringEscape=True, level=level) + '\x02'
            (condExists, condMet, rank) = self.isCoolnessConditionMet()
            if condExists:
                if condMet:
                    textstyle = 'itemRequirementMet'
                else:
                    textstyle = 'itemRequirementNotMet'
                text = text + '\n' + '\x01' + textstyle + '\x01' + TextCatalog.getClienttext('tooltipItemConditionCoolness', decodeStringEscape=True, rank=getRankName('Coolness', rank)) + '\x02'
            (condExists, condMet, rank) = self.isPopularityConditionMet()
            if condExists:
                if condMet:
                    textstyle = 'itemRequirementMet'
                else:
                    textstyle = 'itemRequirementNotMet'
                text = text + '\n' + '\x01' + textstyle + '\x01' + TextCatalog.getClienttext('tooltipItemConditionPopularity', decodeStringEscape=True, rank=getRankName('Popularity', rank)) + '\x02'
            (condExists, condMet, faction, rank) = self.isFactionLevelConditionMet()
            if condExists:
                if condMet:
                    textstyle = 'itemRequirementMet'
                else:
                    textstyle = 'itemRequirementNotMet'
                factionTextID = {FT_LAWFORD: 'tooltipFactionNameCURAM', FT_CURAM: 'tooltipFactionNameLAWFORD', FT_STIMATO: 'tooltipFactionNameSTIMATO', FT_PIRATES: 'tooltipFactionNamePIRATES'}.get(faction)
                factionName = TextCatalog.getClienttext(factionTextID)
                text = text + '\n' + '\x01' + textstyle + '\x01' + TextCatalog.getClienttext('tooltipItemConditionFactionReputation', decodeStringEscape=True, faction=factionName, rank=TextCatalog.getClienttext('characterWindowReputation%d' % rank)) + '\x02'
            (condExists, condMet) = self.isSubscriptionConditionMet()
            if condExists:
                if condMet:
                    textstyle = 'itemRequirementMet'
                else:
                    textstyle = 'itemRequirementNotMet'
                text = text + '\n' + '\x01' + textstyle + '\x01' + TextCatalog.getClienttext('tooltipItemConditionSubscription', decodeStringEscape=True) + '\x02'
            (condExists, condMet, rank) = self.isDuellistConditionMet()
            if condExists:
                if condMet:
                    textstyle = 'itemRequirementMet'
                else:
                    textstyle = 'itemRequirementNotMet'
                text = text + '\n' + '\x01' + textstyle + '\x01' + TextCatalog.getClienttext('tooltipItemConditionDuellist', decodeStringEscape=True, rank=getRankName('Duellist', rank)) + '\x02'
        if text:
            text = text + '\n'
        return text

    def areConditionsMet(self):
        if not self.itemConditions or len(self.itemConditions) <= 0 or self.itemConditions.get(Byte(0)) == ():
            return True
        return self.isSkillLevelConditionMet()[1] and self.isCoolnessConditionMet()[1] and self.isPopularityConditionMet()[1] and self.isFactionLevelConditionMet()[1] and self.isSubscriptionConditionMet()[1] and self.isDuellistConditionMet()[1]

    def getSellingPriceText(self):
        text = ''
        relBuyPrice = Item.getRelBuyPrice()
        relSellPrice = Item.getRelSellPrice()
        if relBuyPrice and relSellPrice and (self.price or self.coinPrice):
            if self.isVendorItem():
                text = TextCatalog.getClienttext('tooltipBuyItem', decodeStringEscape=True)
            else:
                text = TextCatalog.getClienttext('tooltipSellItem', decodeStringEscape=True)
        text = text + self.getPriceOnlyText()
        return text

    def getPriceOnlyText(self):
        text = ''
        relBuyPrice = Item.getRelBuyPrice()
        relSellPrice = Item.getRelSellPrice()
        if relBuyPrice and relSellPrice and (self.price or self.coinPrice):
            if self.coinPrice and self.isVendorItem():
                coinString = str(self.coinPrice)
                text = text + TextCatalog.getClienttext('moneyCoinsOnlyDisplayText', coins=coinString, decodeStringEscape=True)
            if self.price:
                if text:
                    text = text + ' '
                if self.isVendorItem():
                    price = int(self.price * relBuyPrice) // 100
                else:
                    price = int(self.price * relSellPrice) // 100
                (dollars, cents) = Money.calcDollarsCents(max(1, price))
                text = text + TextCatalog.getClienttext('moneyDisplayText', dollars=dollars, cents=cents, decodeStringEscape=True)
        return text

    def getFeedbackText(self):
        if hasattr(TextCatalog, 'getFeedbacksystem'):
            returnValue = '\n\n' + TextCatalog.getFeedbacksystem('feedBackLabelText', decodeStringEscape=True)
        else:
            returnValue = ''
        return returnValue

    def getStacking(self):
        return self.stacking

    def showTime(self):
        return False

    def getTimeAsString(self, timeInSeconds):
        return getSecondsAsFormatedTime(timeInSeconds)

    def getTime(self):
        return '0:00'

    def getCharges(self):
        return

    def getCooldown(self):
        return

    def isUsable(self):
        return not self.isPlaceHolder()

    def use(self, itemSlot):
        return

    def startCooldown(self, itemSlot, updateItemSlot=True):
        return

    def stopCooldown(self):
        return

    def setVendorItem(self, vendorItem):
        self.vendorItem = vendorItem
        return

    def isVendorItem(self):
        return self.vendorItem

    def isBound(self):
        return self.bound

    def isLocked(self):
        return self.locked

    def isPlaceHolder(self):
        return self.placeHolder

    def getRarityString(self):
        return rarityCodeToString.get(self.rarity, '')

    def getTooltipBorderColor(self):
        return ColorCodeManager.getColor(self.getRarityString())


class ClothItem(Item):

    def __init__(self, itemCommonPart, condition, conditionDecrease, resourceID, allowedSlots, ratings):
        Item.__init__(self, itemCommonPart)
        self.condition = condition
        self.conditionDecrease = conditionDecrease
        self.resourceID = resourceID
        self.allowedSlots = allowedSlots
        if self.allowedSlots.getBit(SI_Accessory1):
            registry = ClothingRegistry.getSingleton()
            if registry is not None:
                clothing = registry.get(self.resourceID, None)
                if clothing is not None:
                    if clothing.slot == 'acc2':
                        self.allowedSlots.setBit(SI_Accessory1, False)
                        self.allowedSlots.setBit(SI_Accessory2, True)
        self.ratings = {}
        for (ratingType, value) in ratings:
            self.ratings[clothRatingToString.get(ratingType, '')] = value

        return

    def getTypeText(self):
        slotName = ''
        if self.allowedSlots:
            for key in slotIndexToString:
                if self.allowedSlots.getBit(key):
                    slotName = TextCatalog.getClienttext(slotIndexToString.get(key, ''), decodeStringEscape=True) + '\n'

        return slotName

    def getTooltipText(self):
        return '\x01normal\x01' + self.getNameText() + self.getTypeText() + self.getQuestItemBindingText() + TextCatalog.getClienttext('tooltipPreviewInDressingRoom') + '\n' + TextCatalog.getClienttext('tooltipConditionTitle', condition=int(self.condition * 100)) + self.getRatingsText() + self.getItemConditionsText() + self.getSellingPriceText() + '\x02' + self.getFeedbackText()

    def getRatingsText(self):
        text = ''
        for (key, value) in self.ratings.items():
            if value:
                text = text + TextCatalog.getClienttext('tooltip%s' % key, rating=str(value)) + '\n'

        if text:
            text = '\n' + text
        return text


class ChequeItem(Item):

    def __init__(self, itemCommonPart):
        Item.__init__(self, itemCommonPart)
        return

    def getName(self):
        (dollars, cents) = Money.calcDollarsCents(self.price)
        return TextCatalog.getClienttext('moneyDisplayText', dollars=dollars, cents=cents, decodeStringEscape=True)

    def getNameText(self):
        return self.getName()

    def getTypeText(self):
        return '\x01' + self.getRarityString() + '\x01' + TextCatalog.getClienttext('tooltipChequeItemTypeName', decodeStringEscape=True) + '\x02\n'

    def getTooltipText(self):
        return '\x01normal\x01' + self.getTypeText() + self.getNameText() + self.getSellingPriceText() + '\x02' + self.getFeedbackText()


class HeartItem(Item):

    def __init__(self, itemCommonPart, gender, faction, giver):
        Item.__init__(self, itemCommonPart)
        self.gender = gender
        self.faction = faction
        self.giver = giver
        return

    def outputReceivedText(self):
        wasSent = False
        if self.giver:
            name = getPlayerName(self.giver)
            if name is not None and len(name) > 0:
                TextOutputDispatcher.writeClienttext('heartItemReceived', name=name)
                wasSent = True
        if not wasSent:
            Item.outputReceivedText(self)
        return

    def getSourceText(self):
        return TextCatalog.getClienttext('tooltipHeartItemGender%s' % self.gender, decodeStringEscape=True) + TextCatalog.getClienttext('tooltipHeartItemFaction%s' % factionIDToString.get(self.faction, ''), decodeStringEscape=True)

    def getTooltipText(self):
        return '\x01normal\x01' + self.getNameText() + self.getSourceText() + '\x02' + self.getFeedbackText()


class ToolItem(Item):

    class Effect:

        def __init__(self, name, parameters):
            self.name = name.value
            self.parameters = {}
            for (paramName, param) in parameters:
                self.parameters[paramName.value] = param

            splitName = self.name.split('.')
            if len(splitName) < 3:
                self.isValid = False
            else:
                self.isValid = True
                self.gameName = splitName[0]
                self.effectName = splitName[1]
            return

    def __init__(self, itemCommonPart, charges, cooldown, cooldownCurrent, effects):
        Item.__init__(self, itemCommonPart)
        self.charges = charges
        self.cooldownTime = cooldown
        self.cooldownCount = cooldownCurrent
        self.cooldownCounter = CooldownCounter()
        self.__cooldownOverCallback = None
        self.effects = {}
        for effect in effects:
            toolEffect = ToolItem.Effect(*effect)
            if toolEffect.isValid:
                if toolEffect.gameName in list(self.effects.keys()):
                    logging.error('more than one effect defined for game %s (effectName: %s)', toolEffect.gameName, toolEffect.name)
                if toolEffect.gameName == 'generic' and len(list(self.effects.keys())) > 0:
                    logging.error('there is only one generic effect allowed gameName:%s effectName:%s', toolEffect.gameName, toolEffect.name)
                self.effects[toolEffect.gameName] = toolEffect
            else:
                logging.error('error in effect %s', toolEffect.name)

        return

    def destroy(self):
        self.stopCooldown()
        Item.destroy(self)
        return

    def getClass(self):
        return 'Tool'

    def getEffectForGame(self, gameName):
        ret = self.effects.get(gameName, None)
        if ret is None:
            ret = self.effects.get('generic', None)
        return ret

    def getTypeText(self):
        return TextCatalog.getClienttext('tooltipToolItemTypeName', decodeStringEscape=True) + '\n'

    def getTooltipText(self):
        return '\x01normal\x01' + self.getNameText() + self.getTypeText() + self.getQuestItemBindingText() + TextCatalog.getClienttext('tooltipChargesTitle', charges=self.getCharges()) + '\n' + TextCatalog.getClienttext('tooltipCooldownTitle', time=self.getCooldownTime()) + self.getItemConditionsText() + '\n\x01toolDescription\x01' + textwrap.fill(TextCatalog.getTools(self.stableID), Item.TooltipWrap, break_long_words=False) + '\x02\n' + self.getSellingPriceText() + '\x02' + self.getFeedbackText()

    def getCooldown(self):
        return self.cooldownTime

    def getCooldownTime(self):
        return self.getTimeAsString(self.cooldownTime)

    def getCharges(self):
        return self.charges

    def showTime(self):
        return False

    def getTime(self):
        return self.getTimeAsString(self.cooldownCount)

    def __cooldownFunc(self, itemSlot):
        self.cooldownCount -= 1
        itemSlot.update()
        if self.cooldownCount == 0:
            self.stopCooldown()
            if self.__cooldownOverCallback:
                self.__cooldownOverCallback(itemSlot)
        return

    def use(self, itemSlot, usageDuration=None):
        if self.isUsable():
            self.charges -= 1
            if usageDuration:
                self.cooldownCount = usageDuration
                self.startShowUsageDuration(itemSlot)
            else:
                self.cooldownCount = self.cooldownTime
                self.startCooldown(itemSlot)
            return True
        else:
            return False
        return

    def stopCooldown(self):
        self.cooldownCounter.stop(ignoreCallback=True)
        return

    def startCooldown(self, itemSlot, updateItemSlot=True):
        self.__cooldownOverCallback = None
        if self.cooldownCount > 0 and not self.cooldownCounter.isRunning():
            self.cooldownCounter.loop(1.0, self.__cooldownFunc, itemSlot)
        if updateItemSlot:
            itemSlot.update()
        itemSlot.startCooldown(self.cooldownCount, self.cooldownTime)
        return

    def startShowUsageDuration(self, itemSlot):
        self.__cooldownOverCallback = self.__startCooldownAfterUsageDuration
        if self.cooldownCount > 0 and not self.cooldownCounter.isRunning():
            self.cooldownCounter.loop(1.0, self.__cooldownFunc, itemSlot)
        itemSlot.update()
        itemSlot.startItemUseCooldown(self.cooldownCount)
        return

    def __startCooldownAfterUsageDuration(self, itemSlot):
        self.__cooldownOverCallback = None
        self.cooldownCount = self.cooldownTime
        self.startCooldown(itemSlot)
        return

    def isUsable(self):
        return Item.isUsable(self) and self.charges > 0 and self.cooldownCount == 0


class ValuableItem(Item):

    def __init__(self, itemCommonPart):
        Item.__init__(self, itemCommonPart)
        return

    def getTypeText(self):
        return ''

    def getTooltipText(self):
        return '\x01normal\x01' + self.getNameText() + self.getTypeText() + self.getQuestItemBindingText() + self.getItemConditionsText() + self.getSellingPriceText() + '\x02' + self.getFeedbackText()


class PlanItem(Item, ObjectIDMixin):
    registry = ObjectDictionary()

    def __init__(self, itemCommonPart, objectID, timeLeft, status, groupExpPercent):
        Item.__init__(self, itemCommonPart)
        self.countdown = None
        self.timeLeft = timeLeft
        self.status = status
        self.groupExpPercent = groupExpPercent
        self.setObjectID(objectID)
        self.countDownStarted = False
        if objectID in PlanItem.registry:
            PlanItem.registry.pop(objectID).destroy()
        PlanItem.registry.addObject(self)
        return

    def destroy(self):
        if self.getObjectID() in PlanItem.registry:
            PlanItem.registry.pop(self.getObjectID())
        Item.destroy(self)
        return

    def getTypeText(self):
        return TextCatalog.getClienttext('tooltipPlanItemTypeName', decodeStringEscape=True) + '\n'

    def getTooltipText(self):
        return '\x01normal\x01' + self.getNameText() + self.getTypeText() + self.getQuestItemBindingText() + '\n' + TextCatalog.getClienttext('tooltipStatusTitle', state=self.getStatusText()) + '\n' + TextCatalog.getClienttext('tooltipCountdownTitle', time=self.getTime()) + self.getGroupExpText() + self.getItemConditionsText() + self.getSellingPriceText() + '\x02' + self.getFeedbackText()

    def getGroupExpText(self):
        if self.groupExpPercent > 0:
            return '\n' + TextCatalog.getClienttext('tooltipGroupExpDescription', groupExpPercent=self.groupExpPercent) + '\n'
        else:
            return ''
        return

    def getStatus(self):
        return self.status

    def getStatusText(self):
        mapping = {BS_BreakInNotYetStarted: 'breakinStateNotYetStarted', 
           BS_BreakInStarted: 'breakinStateStarted', 
           BS_BreakInFailed: 'breakinStateFailed', 
           BS_BreakInSolved: 'breakinStateSuccess', 
           BS_BreakInSolvedCompletely: 'breakinStateBigSuccess'}
        return TextCatalog.getClienttext(mapping.get(self.getStatus(), ''), decodeStringEscape=True)

    def breakInTimeLeft(self, objectID, timeLeft):
        self.timeLeft = timeLeft
        self.countDownStarted = True
        if self.timeLeft == 0:
            TextOutputDispatcher.writeClienttext('chatTimeForBreakinDone')
        messenger.send('item-update-objectID', [self.getObjectID()])
        return

    def breakInStatus(self, objectID, status):
        self.status = status
        statusDict = {BS_BreakInNotYetStarted: 'chatBreakinNotYetStarted', 
           BS_BreakInStarted: 'chatBreakinStarted', 
           BS_BreakInFailed: 'chatBreakinIsFailed', 
           BS_BreakInSolved: 'chatBreakinIsSuccess', 
           BS_BreakInSolvedCompletely: 'chatBreakinIsBigSuccess'}
        statusTextID = statusDict.get(self.status, None)
        if statusTextID:
            TextOutputDispatcher.writeClienttext(statusTextID)
            messenger.send('item-update-objectID', [self.getObjectID()])
        else:
            logging.error('PlanItem Got an unknown break-in status %d', status)
        return

    def showTime(self):
        return self.timeLeft > 0 and self.countDownStarted

    def getTime(self):
        return self.getTimeAsString(self.timeLeft)


class BagItem(Item, Bag):

    def __init__(self, itemCommonPart, slotCount):
        Item.__init__(self, itemCommonPart)
        Bag.__init__(self, slotCount)
        return

    def getClass(self):
        return 'Bag'

    def destroy(self):
        Item.destroy(self)
        Bag.destroy(self)
        return

    def getTypeText(self):
        return TextCatalog.getClienttext('tooltipBagItemTypeName', decodeStringEscape=True) + '\n'

    def getTooltipText(self):
        return '\x01normal\x01' + self.getNameText() + self.getTypeText() + self.getQuestItemBindingText() + TextCatalog.getClienttext('tooltipItemSlotsTitle', bag_size=self.getSlotCount()) + self.getItemConditionsText() + self.getSellingPriceText() + '\x02' + self.getFeedbackText()


class TicketItem(Item):

    def __init__(self, itemCommonPart):
        Item.__init__(self, itemCommonPart)
        return

    def getTooltipText(self):
        return '\x01normal\x01' + self.getNameText() + '\n' + TextCatalog.getClienttext('tooltipTicketDescription', decodeStringEscape=True) + self.getSellingPriceText() + '\x02' + self.getFeedbackText()


# return  # was bare module-level return

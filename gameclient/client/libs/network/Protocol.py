# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\network\Protocol.pyo
# Compiled at: 2009-12-01 03:22:32
from client.libs.network.ProtocolDatatypes import *
from client.libs.network.Packet import encodePacket
from functools import reduce
loginMsg = MessageID(-1)
updatePlayerMovementMsg = MessageID(-2)
chooseTitleMsg = MessageID(-3)
selectAvatarMsg = MessageID(-4)
logoutMsg = MessageID(-5)
globalChatMsg = MessageID(-6)
queryDynamicObjectPropertiesMsg = MessageID(-7)
updatePlayerJumpVelocityMsg = MessageID(-8)
activatePortalMsg = MessageID(-9)
executeObjectActionMsg = MessageID(-10)
invitePlayerToGroupMsg = MessageID(-11)
leaveGroupMsg = MessageID(-12)
moveItemMsg = MessageID(-14)
takeLootMsg = MessageID(-16)
closeLootWindowMsg = MessageID(-17)
leaseLoginMsg = MessageID(-18)
miniGameAbortMsg = MessageID(-13)
miniGameInitAckMsg = MessageID(-15)
miniGameInfoScreenAckMsg = MessageID(-19)
useToolbagItemMsg = MessageID(-20)
deleteAvatarMsg = MessageID(-21)
clientFinishedTutorialMsg = MessageID(-22)
kickPlayerFromGroupMsg = MessageID(-24)
miniGameStageAckMsg = MessageID(-25)
questAcceptedMsg = MessageID(-26)
cancelQuestMsg = MessageID(-27)
questCompletionMsg = MessageID(-28)
clientVersionMsg = MessageID(-29)
giveStarMsg = MessageID(-30)
giveHeartMsg = MessageID(-31)
challengeMsg = MessageID(-32)
cancelAgreementMsg = MessageID(-33)
acceptAgreementMsg = MessageID(-34)
chooseMinigameRequestMsg = MessageID(-35)
chooseCashRequestMsg = MessageID(-36)
groupChatMsg = MessageID(-37)
whisperChatMsg = MessageID(-38)
createNewCharacterMsg = MessageID(-39)
createAccountMsg = MessageID(-40)
revokeStarMsg = MessageID(-41)
buyItemMsg = MessageID(-42)
sellItemMsg = MessageID(-43)
initiateTradeMsg = MessageID(-44)
closeVendorMsg = MessageID(-45)
answerQueryMsg = MessageID(-46)
invitePlayerToGangMsg = MessageID(-49)
leaveGangMsg = MessageID(-50)
kickPlayerFromGangMsg = MessageID(-51)
gangChatMsg = MessageID(-52)
createGangMsg = MessageID(-53)
requestTrackedQuestMsg = MessageID(-54)
rejectOpenDialogMsg = MessageID(-55)
getAccountStateMsg = MessageID(-56)
useExistingAccountMsg = MessageID(-57)
beginEasyBuyMsg = MessageID(-58)
addToFriendsListMsg = MessageID(-59)
removeFromFriendsListMsg = MessageID(-60)
unstuckMsg = MessageID(-61)
getAccountingUrlMsg = MessageID(-62)
whoIsLookingMsg = MessageID(-63)
lookingForPlayersMsg = MessageID(-64)
tellIfClientAutoTracksQuestsMsg = MessageID(-65)
playerBusyMsg = MessageID(-66)
codeCrackerSwapRequestMsg = MessageID(-100)
codeCrackerRequestHintMsg = MessageID(-101)
lockCrackerClickMsg = MessageID(-300)
lockCrackerMoveColumnMsg = MessageID(-301)
securityHackerPlaceStoneMsg = MessageID(-400)
interfaceHackerPlaceStoneMsg = MessageID(-500)
electricityMoveChipMsg = MessageID(-600)
clientToServer = {loginMsg: [
            String, String], 
   updatePlayerMovementMsg: [
                           Float, 
                           Float, Float, Float, Heading], 
   chooseTitleMsg: [
                  StableID], 
   selectAvatarMsg: [
                   ObjectID, Boolean], 
   logoutMsg: [], globalChatMsg: [
                 Byte, String], 
   queryDynamicObjectPropertiesMsg: [
                                   ObjectID, Bitfield], 
   updatePlayerJumpVelocityMsg: [
                               Float, Position, Heading], 
   activatePortalMsg: [
                     ObjectID], 
   executeObjectActionMsg: [
                          ObjectID, Short], 
   invitePlayerToGroupMsg: [
                          ObjectID], 
   leaveGroupMsg: [], miniGameAbortMsg: [], moveItemMsg: [
               BagID, SlotID, Byte, BagID, SlotID], 
   miniGameInitAckMsg: [], takeLootMsg: [
               SlotID], 
   closeLootWindowMsg: [], leaseLoginMsg: [
                 String], 
   miniGameInfoScreenAckMsg: [], useToolbagItemMsg: [
                     Byte, Int], 
   deleteAvatarMsg: [
                   ObjectID], 
   kickPlayerFromGroupMsg: [
                          ObjectID], 
   miniGameStageAckMsg: [], questAcceptedMsg: [
                    QuestID], 
   cancelQuestMsg: [
                  QuestID], 
   questCompletionMsg: [
                      QuestID, StableID, ObjectID], 
   clientVersionMsg: [
                    Int, Int, Int], 
   giveStarMsg: [
               ObjectID], 
   giveHeartMsg: [
                ObjectID], 
   challengeMsg: [
                ObjectID], 
   cancelAgreementMsg: [], acceptAgreementMsg: [], chooseMinigameRequestMsg: [
                            Byte], 
   chooseCashRequestMsg: [
                        Int], 
   groupChatMsg: [
                String], 
   whisperChatMsg: [
                  ObjectID, String, String], 
   createNewCharacterMsg: [
                         String, 
                         StableID, Byte, Boolean, ResourceID, 
                         ResourceID, ResourceID, ResourceID, 
                         ResourceID, ResourceID, ResourceID, 
                         ResourceID, String, StableID, 
                         Int], 
   createAccountMsg: [
                    String, String, String], 
   revokeStarMsg: [
                 ObjectID], 
   buyItemMsg: [
              SlotID], 
   sellItemMsg: [
               BagID, SlotID], 
   initiateTradeMsg: [
                    ObjectID], 
   closeVendorMsg: [], answerQueryMsg: [
                  Int], 
   invitePlayerToGangMsg: [
                         ObjectID], 
   leaveGangMsg: [], kickPlayerFromGangMsg: [
                         ObjectID], 
   gangChatMsg: [
               String], 
   createGangMsg: [
                 String], 
   requestTrackedQuestMsg: [
                          QuestID], 
   rejectOpenDialogMsg: [
                       Serial], 
   getAccountStateMsg: [], useExistingAccountMsg: [
                         String, String], 
   beginEasyBuyMsg: [], addToFriendsListMsg: [
                       String], 
   removeFromFriendsListMsg: [
                            ObjectID], 
   unstuckMsg: [], getAccountingUrlMsg: [], codeCrackerSwapRequestMsg: [
                             Byte, Byte, MD5], 
   codeCrackerRequestHintMsg: [], lockCrackerClickMsg: [
                       Byte, MD5], 
   lockCrackerMoveColumnMsg: [
                            Byte, Byte, SignedByte, MD5], 
   securityHackerPlaceStoneMsg: [
                               Byte, Byte], 
   interfaceHackerPlaceStoneMsg: [
                                Byte, Byte, MD5], 
   electricityMoveChipMsg: [
                          Byte, Byte], 
   clientFinishedTutorialMsg: [], whoIsLookingMsg: [
                   Byte], 
   lookingForPlayersMsg: [
                        Byte, StableID, String], 
   tellIfClientAutoTracksQuestsMsg: [
                                   Boolean], 
   playerBusyMsg: []}
dynamicObjectProperties_characterType = 0
dynamicObjectProperties_transform = 1
dynamicObjectProperties_characterStats = 2
dynamicObjectProperties_characterEquipment = 3
dynamicObjectProperties_characterItems = 4
dynamicObjectProperties_characterTypeVal = 1 << dynamicObjectProperties_characterType
dynamicObjectProperties_transformVal = 1 << dynamicObjectProperties_transform
dynamicObjectProperties_characterStatsVal = 1 << dynamicObjectProperties_characterStats
dynamicObjectProperties_characterEquipmentVal = 1 << dynamicObjectProperties_characterEquipment
dynamicObjectProperties_characterItemsVal = 1 << dynamicObjectProperties_characterItems
NC_QuestGiverBit = 0
NC_OffersQuestBit = 1
NC_WillOfferQuestSoonBit = 2
NC_QuestCanBeReturnedBit = 3
NC_QuestCannotYetBeReturnedBit = 4
NC_OffersRepeatableQuestBit = 5
NC_RepeatableQuestCanBeReturnedBit = 6
NC_VendorBit = 7
NC_TrainerBit = 8
NC_OffersDailyQuestBit = 9
NC_DailyQuestCanBeReturnedBit = 10
NC_GuardBit = 11
NC_QuestGiverValue = 1 << NC_QuestGiverBit
NC_OffersQuestValue = 1 << NC_OffersQuestBit
NC_WillOfferQuestSoonValue = 1 << NC_WillOfferQuestSoonBit
NC_QuestCanBeReturnedValue = 1 << NC_QuestCanBeReturnedBit
NC_QuestCannotYetBeReturnedValue = 1 << NC_QuestCannotYetBeReturnedBit
NC_OffersRepeatableQuestValue = 1 << NC_OffersRepeatableQuestBit
NC_RepeatableQuestCanBeReturnedValue = 1 << NC_RepeatableQuestCanBeReturnedBit
NC_VendorValue = 1 << NC_VendorBit
NC_TrainerValue = 1 << NC_TrainerBit
NC_OffersDailyQuestValue = 1 << NC_OffersDailyQuestBit
NC_DailyQuestCanBeReturnedValue = 1 << NC_DailyQuestCanBeReturnedBit
NC_Guard = 1 << NC_GuardBit
BT_male_normal = 0
BT_male_muscular = 1
BT_male_small = 2
BT_female_normal = 3
BT_female_small = 4
BT_female_tall = 5

def _buildCodeDictionary(dict, prefix, d, removePrefix=True):
    g = globals()
    for item in d:
        if item.startswith(prefix):
            value = g.get(item, None)
            if type(value) == int:
                if removePrefix:
                    dict[value] = item[len(prefix):]
                else:
                    dict[value] = item

    return


def _buildStringDictionary(dict, prefix, d):
    g = globals()
    for item in d:
        if item.startswith(prefix):
            value = g.get(item, None)
            if type(value) == int:
                dict[item] = value

    return


bodyTypeToString = {}
_buildCodeDictionary(bodyTypeToString, 'BT_', dir())
OC_None = 0
OC_Player = 1
OC_NPC = 2
OC_Guard = 5
AC_None = 0
AC_StartMiniGame = 1
AC_ActivateNPC = 2
AC_OpenLootContainer = 3
AC_RemoveObstacle = 4
AC_OpenVendorContainer = 5
RC_Unique = 1
RC_Special = 2
RC_Common = 3
RC_Junk = 4
RC_Plan = 5
rarityCodeToString = {}
_buildCodeDictionary(rarityCodeToString, 'RC_', dir())
BC_NoBinding = 0
BC_BindOnPickup = 1
BC_BindOnEquip = 2
BC_BindOnUse = 3
bindingCodeToString = {}
_buildCodeDictionary(bindingCodeToString, 'BC_', dir())
BI_Player = 0
BI_MainBag = 1
BI_SecondaryBag = 2
BI_TertiaryBag = 3
BI_ToolBag = 4
BI_LootBag = 5
BI_InspectBag = 6
BI_OwnDuelBag = 7
BI_OtherDuelBag = 8
BI_OwnTradeBag = 9
BI_OtherTradeBag = 10
BI_VendorBag = 11
BISpecial_Delete = 99
bagIdToString = {}
_buildCodeDictionary(bagIdToString, 'BI_', dir())
BL_OwnDuelBagSlotCount = 1
BL_OtherDuelBagSlotCount = 1
BL_OwnTradeBagSlotCount = 5
BL_OtherTradeBagSlotCount = 5
SI_Head = 0
SI_Body = 1
SI_Pullover = 2
SI_Jacket = 3
SI_Hands = 4
SI_Legs = 5
SI_Socks = 6
SI_Shoes = 7
SI_Accessory1 = 8
SI_Accessory2 = 9
SI_MainBag = 10
SI_SecondaryBag = 11
SI_TertiaryBag = 12
SISpecial_ToolBag = 13
SISpecial_LootBag = 14
SISpecial_VendorBag = 15
slotIndexToString = {}
_buildCodeDictionary(slotIndexToString, 'SI_', dir())
numClothingSlotsOnPlayer = SI_MainBag
numSlotsOnPlayer = len(slotIndexToString)
BS_BreakInNotYetStarted = 0
BS_BreakInStarted = 1
BS_BreakInFailed = 2
BS_BreakInSolved = 3
BS_BreakInSolvedCompletely = 4
CC_SAY = (0, )
CC_YELL = (1, )
CC_GROUP = (2, )
CC_WHISPER = 3
FT_LAWFORD = 978
FT_CURAM = 977
FT_STIMATO = 979
FT_PIRATES = 54329
factionIDToString = {}
_buildCodeDictionary(factionIDToString, 'FT_', dir())
IT_NONE = 0
IT_CLOTH = 1
IT_PLAN = 2
IT_BAG = 3
IT_TOOL = 4
IT_VALUABLE = 5
IT_CHEQUE = 6
IT_HEART = 7
IT_TICKET = 8
IC_SKILL_LEVEL = 1
IC_COOLNESS = 2
IC_POPULARITY = 3
IC_FACTIONLEVEL = 4
IC_SUBSCRIPTION = 5
IC_DUELLISTLEVEL = 7
QS_Offered = 0
QS_InProgress = 1
QS_ReadyForCompletion = 2
MM_Loop = 0
MM_PingPong = 1
MT_Normal = 0
MT_Duel = 1
MT_Training = 2
MC_CodeCracker = 1
MC_SecurityHacker = 2
MC_LockCracker = 3
MC_InterfaceHacker = 4
MC_Electricity = 5
migameStringToCode = {}
_buildStringDictionary(migameStringToCode, 'MC_', dir())
migameCodeToString = {}
_buildCodeDictionary(migameCodeToString, 'MC_', dir(), False)
GR_Cancel = -1
GR_Defeat = 0
GR_Draw = 1
GR_Victory = 2
CS_ServerWarning = -1
CS_ServerInfo = -2
systemChatToString = {}
_buildCodeDictionary(systemChatToString, 'CS_', dir())
CT_Say = 0
CT_Yell = 1
CR_CodeCrackerRating = 0
CR_LockCrackerRating = 1
CR_SecurityHackerRating = 2
CR_InterfaceHackerRating = 3
CR_ElectricityRating = 4
CR_LeadershipRating = 5
CR_LuckyCharmRating = 6
CR_ToolMasterRating = 7
clothRatingToString = {}
_buildCodeDictionary(clothRatingToString, 'CR_', dir())
acknowledgedMsg = MessageID(1)
rejectedMsg = MessageID(2)
addDynamicObjectMsg = MessageID(3)
updateTransformMsg = MessageID(4)
updateMovementMsg = MessageID(5)
accountStateMsg = MessageID(6)
destroyDynamicObjectMsg = MessageID(7)
chatNotificationMsg = MessageID(8)
switchToServerMsg = MessageID(9)
updateCharacterStatisticsMsg = MessageID(10)
updateJumpVelocityMsg = MessageID(11)
enterSectorMsg = MessageID(12)
switchRepresentationMsg = MessageID(13)
cameraUpdateNotificationMsg = MessageID(14)
breakInTimeLeftMsg = MessageID(18)
availableAvatarsMsg = MessageID(19)
tutorialModeMsg = MessageID(20)
breakInStatusMsg = MessageID(21)
playerIdMsg = MessageID(22)
currentBreakInTimeLeftMsg = MessageID(23)
characterSetupMsg = MessageID(24)
equipmentMsg = MessageID(25)
placeNoneItemMsg = MessageID(26)
placeClothItemMsg = MessageID(27)
placePlanItemMsg = MessageID(28)
placeBagItemMsg = MessageID(29)
receivedNewItemsMsg = MessageID(30)
placeToolItemMsg = MessageID(32)
placeValuableItemMsg = MessageID(33)
exchangeBagItemsMsg = MessageID(34)
openLootContainerMsg = MessageID(35)
openToolContainerMsg = MessageID(36)
updateItemsQuestRelevanceMsg = MessageID(38)
placeHeartItemMsg = MessageID(39)
placeTicketItemMsg = MessageID(40)
paymentTransactionCancelMsg = MessageID(41)
minigameNotificationMsg = MessageID(42)
placeChequeItemMsg = MessageID(43)
chequeNotificationMsg = MessageID(44)
groupDescriptionMsg = MessageID(45)
idMappingMsg = MessageID(46)
miniGameScoreMsg = MessageID(15)
miniGameTimeLeftMsg = MessageID(16)
miniGameResultMsg = MessageID(17)
miniGameGoalItemMsg = MessageID(37)
miniGameProgressTextMsg = MessageID(49)
miniGameAlarmLevelManipulatorEffectAckMsg = MessageID(50)
miniGameScoreEnhancerEffectAckMsg = MessageID(51)
miniGameTimeBonusEffectAckMsg = MessageID(52)
miniGameMasterAlarmLevelManipulatorEffectAckMsg = MessageID(56)
miniGameLifeSaverEffectAckMsg = MessageID(57)
miniGameScoreEnhancerProgressMsg = MessageID(58)
miniGameOpponentProgressMsg = MessageID(103)
playerAlarmLevelNotificationMsg = MessageID(53)
systemChatMsg = MessageID(54)
abortLootMsg = MessageID(55)
accountingUrlMsg = MessageID(59)
worldObjectsNotificationMsg = MessageID(60)
miniGameStageCompleteMsg = MessageID(61)
questDescriptionMsg = MessageID(62)
questLogMsg = MessageID(63)
questFinishedMsg = MessageID(64)
questObjectiveItemProgressMsg = MessageID(65)
questObjectiveFlagProgressMsg = MessageID(66)
downloadPatchMsg = MessageID(67)
groupAlarmLevelNotificationMsg = MessageID(69)
npcCategoryNotificationMsg = MessageID(70)
startDuelMsg = MessageID(72)
offerReadyStateMsg = MessageID(73)
chooseMinigameNotificationMsg = MessageID(74)
chooseCashNotificationMsg = MessageID(75)
switchToChatServerMsg = MessageID(76)
cancelAgreementNotificationMsg = MessageID(77)
serverTimeMsg = MessageID(78)
heartsAvailableMsg = MessageID(79)
abortVendorMsg = MessageID(80)
startTradeMsg = MessageID(81)
closeTradeNotificationMsg = MessageID(82)
placeBagItemWithItemListMsg = MessageID(83)
groupChatNotificationMsg = MessageID(84)
whisperChatNotifiactionMsg = MessageID(85)
vendorDiscountMsg = MessageID(86)
queryUserMsg = MessageID(87)
closeQuestDialogMsg = MessageID(90)
closeQueryUserDialogMsg = MessageID(91)
updateSkillPointsMsg = MessageID(92)
updateDuellistPointsMsg = MessageID(93)
updatePopularityPointsMsg = MessageID(94)
updateCoolnessPointsMsg = MessageID(95)
updateLeadershipPointsMsg = MessageID(96)
updateFactionReputationPointsMsg = MessageID(97)
updatePersonalScoreMsg = MessageID(98)
newspaperPublishedMsg = MessageID(99)
codeCrackerInitMsg = MessageID(100)
codeCrackerBoardDeltaMsg = MessageID(101)
codeCrackerSwapRejectMsg = MessageID(102)
codeCrackerBlockingStoneMsg = MessageID(106)
codeCrackerInfoScreenMsg = MessageID(115)
codeCrackerHintEffectAckMsg = MessageID(120)
codeCrackerScramblerEffectAckMsg = MessageID(121)
codeCrackerShortCircuitEffectAckMsg = MessageID(122)
codeCrackerUnblockerEffectAckMsg = MessageID(124)
codeCrackerSwapperEffectAckMsg = MessageID(125)
lockCrackerInitMsg = MessageID(300)
lockCrackerPlaceSecurityNodeMsg = MessageID(301)
lockCrackerRemoveSecurityNodeMsg = MessageID(302)
lockCrackerBoardDeltaMsg = MessageID(303)
lockCrackerInfoScreenMsg = MessageID(305)
lockCrackerPinSaverEffectAckMsg = MessageID(306)
lockCrackerPinUpEffectAckMsg = MessageID(307)
lockCrackerReDyeEffectAckMsg = MessageID(308)
lockCrackerMutateAckMsg = MessageID(309)
securityHackerInitMsg = MessageID(400)
securityHackerRadarStateMsg = MessageID(401)
securityHackerJokerEffectAckMsg = MessageID(402)
securityHackerClueEffectAckMsg = MessageID(403)
securityHackerRadarEffectAckMsg = MessageID(404)
securityHackerInfoScreenMsg = MessageID(405)
interfaceHackerInitMsg = MessageID(500)
interfaceHackerDeltaMsg = MessageID(503)
interfaceHackerInfoScreenMsg = MessageID(505)
interfaceHackerRecolorEffectAckMsg = MessageID(506)
interfaceHackerScramblerEffectAckMsg = MessageID(507)
interfaceHackerDeepScanEffectAckMsg = MessageID(508)
electricityInitMsg = MessageID(600)
electricityInfoScreenMsg = MessageID(601)
electricityChipCurrentMsg = MessageID(602)
electricityDeadEndMsg = MessageID(603)
electricityMoveChipRejectMsg = MessageID(604)
electricityTurnerEffectAckMsg = MessageID(605)
electricityRemoveFuseEffectAckMsg = MessageID(606)
electricitySlowdownEffectAckMsg = MessageID(607)
updateSkillLevelMsg = MessageID(700)
updateDuellistRankMsg = MessageID(701)
updatePopularityRankMsg = MessageID(702)
updateCoolnessRankMsg = MessageID(703)
updateLeadershipRankMsg = MessageID(704)
updateFactionReputationRankMsg = MessageID(705)
gangDescriptionMsg = MessageID(706)
gangChatNotificationMsg = MessageID(707)
gangInitiateCreationMsg = MessageID(708)
currentTargetCoordinatesMsg = MessageID(709)
noTargetCoordinatesMsg = MessageID(710)
ackTrackedQuestMsg = MessageID(711)
rejectTrackedQuestMsg = MessageID(712)
achievementStatesLogMsg = MessageID(713)
updatedAchievementStatesMsg = MessageID(714)
achievementNotificationMsg = MessageID(715)
friendsListMsg = MessageID(717)
addedToFriendsListMsg = MessageID(718)
visitedHubsMsg = MessageID(719)
playersFoundMsg = MessageID(720)
playersLookingMsg = MessageID(721)
askIfClientAutoTracksQuestsMsg = MessageID(722)
playerBusyNotificationMsg = MessageID(723)
_placeItemHeader = [
 Serial, BagID, SlotID]
ItemConditions = [
 {(Byte(0)): [], (Byte(IC_SKILL_LEVEL)): [
                           Byte], 
    (Byte(IC_COOLNESS)): [
                        Byte], 
    (Byte(IC_POPULARITY)): [
                          Byte], 
    (Byte(IC_FACTIONLEVEL)): [
                            StableID, Byte], 
    (Byte(IC_SUBSCRIPTION)): [], (Byte(IC_DUELLISTLEVEL)): [
                             Byte]}]
_itemCommonPart = [
 StableID, Price, CoinPrice, RequiredSkill, Stacking, Rarity, IsQuestRelevant, 
 Binding, IsBound, IsLocked, IsPlaceHolder, IsNew, IconID, ItemConditions]
itemCommonLength = len(_itemCommonPart)
_clothItemSpecific = [
 Condition, ConditionDecrease, ResourceID, Bitfield, [Byte, Int]]
_planItemSpecific = [ObjectID, Short, Byte, Byte]
_bagItemSpecific = [Byte]
_toolItemSpecific = [Charges, Cooldown, Cooldown, [String, [String, Float]]]
_valuableItemSpecific = []
_chequeItemSpecific = []
_heartItemSpecific = [Byte, Int, ObjectID]
_clothItem = _itemCommonPart + _clothItemSpecific
_planItem = _itemCommonPart + _planItemSpecific
_bagItem = _itemCommonPart + _bagItemSpecific
_toolItem = _itemCommonPart + _toolItemSpecific
_valuableItem = _itemCommonPart + _valuableItemSpecific
_chequeItem = _itemCommonPart + _chequeItemSpecific
_heartItem = _itemCommonPart + _heartItemSpecific
_ticketItem = _itemCommonPart

def buildItemChoiceList(suffix):
    return {(Byte(IT_NONE)): suffix, 
       (Byte(IT_CLOTH)): (_clothItem + suffix), 
       (Byte(IT_PLAN)): (_planItem + suffix), 
       (Byte(IT_BAG)): (_bagItem + suffix), 
       (Byte(IT_TOOL)): (_toolItem + suffix), 
       (Byte(IT_VALUABLE)): (_valuableItem + suffix), 
       (Byte(IT_CHEQUE)): (_chequeItem + suffix), 
       (Byte(IT_HEART)): (_heartItem + suffix), 
       (Byte(IT_TICKET)): (_ticketItem + suffix)}


itemChoice = buildItemChoiceList([])
itemChoiceProgress = buildItemChoiceList([ProgressByte])
questDescription = [
 QuestID,
 StableID,
 [
  itemChoice],
 [
  itemChoiceProgress],
 [
  StableID, ProgressInt],
 [
  itemChoice],
 [
  itemChoice],
 [
  StableID, Int],
 Price,
 Byte,
 Boolean,
 Boolean,
 Byte,
 Boolean,
 Byte]
tournamentRankEntry = [
 Int,
 Int,
 String]
tournamentDescription = [
 TournamentID,
 StableID,
 ResourceID,
 Byte,
 Byte,
 [
  Byte, Byte],
 [
  itemChoice],
 Date,
 Time,
 Date,
 Time,
 Byte,
 [
  itemChoice],
 [
  tournamentRankEntry],
 Int,
 Byte]
subAchievements = [
 [
  StableID]]
achievementCriteria = [
 {(Boolean(True)): [ProgressInt], (Boolean(False)): [
                     Boolean]}]
achievement = [
 StableID,
 Byte,
 DisplayOrder,
 Boolean,
 Boolean,
 Date,
 Time,
 {(Boolean(True)): subAchievements, (Boolean(False)): achievementCriteria}]
infoscreenCommon = [
 Boolean, Short, Byte, Byte, Int]
pcStatistics = [
 String, [StableID, Byte, ProgressInt], Byte, ProgressInt, Byte, ProgressInt, Byte, ProgressInt, Byte, ProgressInt, Byte, StableID]
npcStatistics = [StableID, StringID]
serverToClient = {acknowledgedMsg: [
                   Serial], 
   rejectedMsg: [
               Serial, StringID, String], 
   addDynamicObjectMsg: [
                       ObjectID, Byte, Transform, Boolean], 
   updateTransformMsg: [
                      ObjectID, Transform], 
   updateMovementMsg: [
                     ObjectID, Float, 
                     Float, Float, Float, Heading], 
   accountStateMsg: [
                   Long, Byte, Byte, Byte], 
   destroyDynamicObjectMsg: [
                           ObjectID, Boolean], 
   chatNotificationMsg: [
                       ObjectID, Byte, String], 
   switchToServerMsg: [
                     String, Int, String], 
   updateCharacterStatisticsMsg: [
                                ObjectID, Byte, StableID, {(Boolean(True)): pcStatistics, (Boolean(False)): npcStatistics}], 
   updateJumpVelocityMsg: [
                         ObjectID, Float, Position, Heading], 
   enterSectorMsg: [
                  Serial, ObjectID, Position, Heading, Boolean, [ObjectID, ObjectID], [Vector2], [Short, Short], Boolean], 
   switchRepresentationMsg: [
                           ObjectID, Byte], 
   cameraUpdateNotificationMsg: [
                               ObjectID, Float], 
   miniGameScoreMsg: [
                    Int], 
   miniGameTimeLeftMsg: [
                       Short], 
   miniGameResultMsg: [
                     SignedByte, Short, 
                     Short, Int, Short, Int, Byte, Int, 
                     Byte, Byte, Boolean, Int], 
   breakInTimeLeftMsg: [
                      ObjectID, Short], 
   availableAvatarsMsg: [
                       [
                        ObjectID, 
                        Byte, String, StableID, StableID, 
                        Byte, Boolean, ResourceID, ResourceID, 
                        ResourceID, ResourceID, ResourceID, 
                        ResourceID, ResourceID, ResourceID, 
                        ResourceID, ResourceID, ResourceID, 
                        ResourceID, ResourceID, ResourceID, 
                        ResourceID]], 
   tutorialModeMsg: [
                   Boolean], 
   breakInStatusMsg: [
                    ObjectID, Byte], 
   playerIdMsg: [
               ObjectID], 
   currentBreakInTimeLeftMsg: [
                             Short], 
   characterSetupMsg: [
                     ObjectID, CharacterType, 
                     FaceID, SkinID, HairID, BeardID, SideburnsID], 
   equipmentMsg: [
                ObjectID, HeadEquip, ShirtEquip, 
                PulloverEquip, JacketEquip, HandsEquip, LegsEquip, 
                SocksEquip, ShoesEquip, Accessory1Equip, Accessory2Equip], 
   placeNoneItemMsg: _placeItemHeader, 
   placeClothItemMsg: (_placeItemHeader + _clothItem), 
   placePlanItemMsg: (_placeItemHeader + _planItem), 
   placeBagItemMsg: (_placeItemHeader + _bagItem), 
   placeToolItemMsg: (_placeItemHeader + _toolItem), 
   placeValuableItemMsg: (_placeItemHeader + _valuableItem), 
   placeChequeItemMsg: (_placeItemHeader + _chequeItem), 
   placeHeartItemMsg: (_placeItemHeader + _heartItem), 
   placeTicketItemMsg: (_placeItemHeader + _ticketItem), 
   receivedNewItemsMsg: [
                       [
                        BagID, SlotID]], 
   chequeNotificationMsg: [
                         Serial, Price], 
   exchangeBagItemsMsg: [
                       Serial, BagID, 
                       SlotID, BagID, SlotID], 
   openLootContainerMsg: [
                        Byte], 
   openToolContainerMsg: [
                        Byte], 
   miniGameGoalItemMsg: [
                       Short], 
   updateItemsQuestRelevanceMsg: [
                                [
                                 BagID, Bitfield]], 
   groupDescriptionMsg: [
                       Serial, [ObjectID]], 
   playerAlarmLevelNotificationMsg: [
                                   ObjectID, Float], 
   updatePersonalScoreMsg: [
                          ObjectID, [Byte, Short, Byte, Short, Int, Int]], 
   systemChatMsg: [
                 ObjectID, StringID, [String, StableID]], 
   abortLootMsg: [], paymentTransactionCancelMsg: [
                               StableID, StringID], 
   minigameNotificationMsg: [
                           ObjectID, Boolean], 
   idMappingMsg: [
                [
                 Int, ObjectID]], 
   worldObjectsNotificationMsg: [
                               [
                                ObjectID, Byte, StableID, [ObjectID], [ObjectID], [ObjectID]],
                               [
                                ObjectID, Byte, StableID, [ObjectID], [StableID]],
                               [
                                ObjectID, Byte, StableID, [ObjectID]],
                               [
                                ObjectID, Byte, [ObjectID], Byte, Float, Float, Float, Float, Float]], 
   miniGameProgressTextMsg: [
                           StringID], 
   miniGameAlarmLevelManipulatorEffectAckMsg: [
                                             Serial, Byte], 
   miniGameScoreEnhancerEffectAckMsg: [
                                     Serial, Int], 
   miniGameTimeBonusEffectAckMsg: [
                                 Serial, Short], 
   miniGameMasterAlarmLevelManipulatorEffectAckMsg: [
                                                   Serial, Byte], 
   miniGameLifeSaverEffectAckMsg: [
                                 Serial, Byte, [ObjectID]], 
   miniGameScoreEnhancerProgressMsg: [
                                    Short, Short, Short], 
   miniGameStageCompleteMsg: [
                            Byte], 
   questDescriptionMsg: [
                       ObjectID, questDescription], 
   questLogMsg: [
               questDescription], 
   questFinishedMsg: [
                    QuestID, Boolean], 
   questObjectiveItemProgressMsg: [
                                 QuestID, StableID, ProgressByte], 
   questObjectiveFlagProgressMsg: [
                                 QuestID, StableID, ProgressInt], 
   downloadPatchMsg: [
                    String], 
   groupAlarmLevelNotificationMsg: [
                                  Float], 
   npcCategoryNotificationMsg: [
                              ObjectID, Bitfield], 
   startDuelMsg: [
                Serial, ObjectID, ObjectID], 
   offerReadyStateMsg: [
                      Boolean, Boolean], 
   chooseMinigameNotificationMsg: [
                                 Byte], 
   chooseCashNotificationMsg: [
                             Int], 
   switchToChatServerMsg: [
                         String, Int, String], 
   cancelAgreementNotificationMsg: [], serverTimeMsg: [
                 Byte, Byte], 
   heartsAvailableMsg: [
                      Int], 
   abortVendorMsg: [
                  Serial], 
   startTradeMsg: [
                 Serial, ObjectID, ObjectID], 
   closeTradeNotificationMsg: [], placeBagItemWithItemListMsg: (_placeItemHeader + _itemCommonPart + [[itemChoice]]), 
   groupChatNotificationMsg: [
                            ObjectID, String, String], 
   whisperChatNotifiactionMsg: [
                              ObjectID, String, String], 
   vendorDiscountMsg: [
                     Short, Short], 
   queryUserMsg: [
                ObjectID, Int, StableID, StableID, [Int], String], 
   closeQuestDialogMsg: [], closeQueryUserDialogMsg: [], updateSkillPointsMsg: [
                        Int, ProgressInt, Boolean], 
   updateDuellistPointsMsg: [
                           Int, ProgressInt], 
   updatePopularityPointsMsg: [
                             Int, ProgressInt], 
   updateCoolnessPointsMsg: [
                           Int, ProgressInt, ObjectID], 
   updateLeadershipPointsMsg: [
                             Int, ProgressInt], 
   updateFactionReputationPointsMsg: [
                                    Int, ProgressInt, StableID], 
   newspaperPublishedMsg: [
                         Int, String, MD5], 
   accountingUrlMsg: [
                    Serial, String], 
   codeCrackerInitMsg: [
                      Byte, Byte, Byte, 
                      Byte, Array], 
   codeCrackerBoardDeltaMsg: [
                            [
                             ArrayVL, 
                             ArrayVL, Int, Byte, 
                             Float], MD5], 
   codeCrackerSwapRejectMsg: [
                            MD5], 
   miniGameOpponentProgressMsg: [
                               ProgressByte], 
   codeCrackerBlockingStoneMsg: [
                               Byte], 
   codeCrackerInfoScreenMsg: (infoscreenCommon + [Int, Byte, Boolean]), 
   codeCrackerHintEffectAckMsg: [
                               Serial, Array], 
   codeCrackerScramblerEffectAckMsg: [
                                    Serial, Array], 
   codeCrackerShortCircuitEffectAckMsg: [
                                       Serial, Array], 
   codeCrackerUnblockerEffectAckMsg: [
                                    Serial, Array], 
   codeCrackerSwapperEffectAckMsg: [
                                  Serial, Byte, Byte], 
   lockCrackerInitMsg: [
                      Byte, Byte, Array], 
   lockCrackerPlaceSecurityNodeMsg: [
                                   Byte], 
   lockCrackerRemoveSecurityNodeMsg: [
                                    Byte], 
   lockCrackerBoardDeltaMsg: [
                            Byte, Byte, Array], 
   lockCrackerInfoScreenMsg: (infoscreenCommon + [Byte, Byte, Byte]), 
   lockCrackerPinSaverEffectAckMsg: [
                                   Serial, Byte, [Byte, Byte], MD5], 
   lockCrackerPinUpEffectAckMsg: [
                                Serial, Byte, MD5], 
   lockCrackerReDyeEffectAckMsg: [
                                Serial, Byte, Byte, MD5], 
   lockCrackerMutateAckMsg: [
                           MD5], 
   securityHackerInitMsg: [
                         Byte, Array], 
   securityHackerRadarStateMsg: [
                               Boolean], 
   securityHackerJokerEffectAckMsg: [
                                   Serial, Byte, Byte, Byte], 
   securityHackerClueEffectAckMsg: [
                                  Serial, Byte, Array], 
   securityHackerRadarEffectAckMsg: [
                                   Serial], 
   securityHackerInfoScreenMsg: (infoscreenCommon + [Byte, Byte, Byte]), 
   interfaceHackerInitMsg: [
                          Byte, 
                          Byte, ArrayVL, Float, Byte, 
                          Byte, ArrayVL, Byte, ArrayVL], 
   interfaceHackerInfoScreenMsg: (infoscreenCommon + [Byte, Int]), 
   interfaceHackerDeltaMsg: [
                           [
                            ArrayVL, 
                            ArrayVL, ArrayVL, Int, 
                            Byte], Float, Byte, Byte, ArrayVL, MD5], 
   interfaceHackerRecolorEffectAckMsg: [
                                      Serial, Array], 
   interfaceHackerScramblerEffectAckMsg: [
                                        Serial, Array], 
   interfaceHackerDeepScanEffectAckMsg: [
                                       Serial, Array], 
   electricityInitMsg: [
                      Byte, Byte, Array], 
   electricityInfoScreenMsg: (infoscreenCommon + [Byte, Byte, Short, Short, Byte]), 
   electricityChipCurrentMsg: [
                             Byte, Byte, Short], 
   electricityDeadEndMsg: [], electricityMoveChipRejectMsg: [
                                Array], 
   electricityTurnerEffectAckMsg: [
                                 Serial, Byte, Byte], 
   electricityRemoveFuseEffectAckMsg: [
                                     Serial], 
   electricitySlowdownEffectAckMsg: [
                                   Serial, 
                                   Short, Short, 
                                   Short, Short], 
   updateSkillLevelMsg: [
                       ObjectID, SignedByte, Byte], 
   updateDuellistRankMsg: [
                         ObjectID, SignedByte, Byte], 
   updatePopularityRankMsg: [
                           ObjectID, SignedByte, Byte], 
   updateCoolnessRankMsg: [
                         ObjectID, SignedByte, Byte], 
   updateLeadershipRankMsg: [
                           ObjectID, SignedByte, Byte], 
   updateFactionReputationRankMsg: [
                                  ObjectID, SignedByte, Byte, StableID], 
   gangDescriptionMsg: [
                      Serial, String, [ObjectID]], 
   gangChatNotificationMsg: [
                           ObjectID, String, String], 
   gangInitiateCreationMsg: [], currentTargetCoordinatesMsg: [
                               Vector2], 
   noTargetCoordinatesMsg: [], ackTrackedQuestMsg: [
                      QuestID], 
   rejectTrackedQuestMsg: [
                         QuestID], 
   achievementStatesLogMsg: [
                           achievement], 
   updatedAchievementStatesMsg: [
                               achievement], 
   achievementNotificationMsg: [
                              ObjectID, StableID], 
   friendsListMsg: [
                  Serial, [ObjectID, String, StableID, Byte, ObjectID, Boolean]], 
   addedToFriendsListMsg: [
                         String], 
   visitedHubsMsg: [
                  Boolean, Boolean, Boolean, 
                  Boolean, Boolean, Boolean, Boolean, Boolean, 
                  Boolean, Boolean, Boolean, Boolean], 
   playersFoundMsg: [
                   Serial, [ObjectID, String, Byte, String]], 
   playersLookingMsg: [
                     Serial, [ObjectID, String, Byte, StableID, String]], 
   askIfClientAutoTracksQuestsMsg: [], playerBusyNotificationMsg: []}
allowedAnswersToQuestions = {loginMsg: [
            rejectedMsg, enterSectorMsg], 
   activatePortalMsg: [
                     rejectedMsg, enterSectorMsg], 
   executeObjectActionMsg: [
                          rejectedMsg, acknowledgedMsg, placeBagItemWithItemListMsg], 
   invitePlayerToGroupMsg: [
                          rejectedMsg, groupDescriptionMsg], 
   leaveGroupMsg: [
                 rejectedMsg, groupDescriptionMsg], 
   kickPlayerFromGroupMsg: [
                          rejectedMsg, groupDescriptionMsg], 
   moveItemMsg: [
               rejectedMsg, exchangeBagItemsMsg, placeNoneItemMsg, 
               placeClothItemMsg, placePlanItemMsg, placeBagItemMsg, 
               placeToolItemMsg, placeValuableItemMsg, placeHeartItemMsg, 
               placeTicketItemMsg], 
   buyItemMsg: [
              rejectedMsg, placeClothItemMsg, placePlanItemMsg, 
              placeBagItemMsg, placeToolItemMsg, placeValuableItemMsg, 
              placeHeartItemMsg, placeTicketItemMsg], 
   takeLootMsg: [
               rejectedMsg, placeClothItemMsg, placePlanItemMsg, 
               placeBagItemMsg, placeToolItemMsg, placeValuableItemMsg, 
               chequeNotificationMsg], 
   useToolbagItemMsg: [
                     rejectedMsg, miniGameAlarmLevelManipulatorEffectAckMsg, 
                     miniGameScoreEnhancerEffectAckMsg, miniGameTimeBonusEffectAckMsg, 
                     miniGameMasterAlarmLevelManipulatorEffectAckMsg, 
                     miniGameLifeSaverEffectAckMsg, codeCrackerHintEffectAckMsg, 
                     codeCrackerScramblerEffectAckMsg, codeCrackerShortCircuitEffectAckMsg, 
                     codeCrackerUnblockerEffectAckMsg, codeCrackerSwapperEffectAckMsg, 
                     interfaceHackerRecolorEffectAckMsg, interfaceHackerScramblerEffectAckMsg, 
                     interfaceHackerDeepScanEffectAckMsg, 
                     securityHackerJokerEffectAckMsg, securityHackerClueEffectAckMsg, 
                     securityHackerRadarEffectAckMsg, electricityTurnerEffectAckMsg, 
                     electricityRemoveFuseEffectAckMsg, electricitySlowdownEffectAckMsg, 
                     lockCrackerPinSaverEffectAckMsg, lockCrackerPinUpEffectAckMsg, 
                     lockCrackerReDyeEffectAckMsg], 
   questAcceptedMsg: [
                    rejectedMsg, acknowledgedMsg], 
   questCompletionMsg: [
                      rejectedMsg, acknowledgedMsg], 
   createAccountMsg: [
                    rejectedMsg, acknowledgedMsg], 
   useExistingAccountMsg: [
                         rejectedMsg, acknowledgedMsg], 
   challengeMsg: [
                rejectedMsg, startDuelMsg], 
   initiateTradeMsg: [
                    rejectedMsg, startTradeMsg], 
   challengeMsg: [
                rejectedMsg, startDuelMsg], 
   chooseMinigameRequestMsg: [
                            rejectedMsg, acknowledgedMsg], 
   chooseCashRequestMsg: [
                        rejectedMsg, acknowledgedMsg], 
   closeVendorMsg: [
                  rejectedMsg, abortVendorMsg], 
   createGangMsg: [
                 rejectedMsg, acknowledgedMsg], 
   cancelQuestMsg: [
                  rejectedMsg, acknowledgedMsg], 
   beginEasyBuyMsg: [
                   rejectedMsg, acknowledgedMsg, placeBagItemWithItemListMsg], 
   getAccountingUrlMsg: [
                       rejectedMsg, accountingUrlMsg], 
   whoIsLookingMsg: [
                   rejectedMsg, playersLookingMsg], 
   lookingForPlayersMsg: [
                        rejectedMsg, playersFoundMsg]}
answerMessages = set()
list(map(answerMessages.add, reduce(list.__add__, list(allowedAnswersToQuestions.values()))))
messageIdToString = {}
messageStringToId = {}
d = dir()
g = globals()
for item in d:
    if item.endswith('Msg'):
        value = g.get(item, None)
        if type(value) == MessageID:
            messageIdToString[value] = item
            messageStringToId[item] = value

def createPacket(messageID, datagram, *args):
    return encodePacket(clientToServer, messageID, datagram, *args)


def _createIncomingPacket(messageID, datagram, *args):
    return encodePacket(serverToClient, messageID, datagram, *args)


# return  # was bare module-level return

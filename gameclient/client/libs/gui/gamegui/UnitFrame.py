# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\UnitFrame.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from panda3d.core import Vec3, Vec4, NodePath
from panda3d.core import TextNode, Texture
from panda3d.core import TextureStage, TextureAttrib, DepthWriteAttrib, TransparencyAttrib
from direct.interval.IntervalGlobal import Func, Sequence
from direct.gui.DirectGui import DirectLabel
import direct.gui.DirectGuiGlobals as DGG
from direct.interval.IntervalGlobal import LerpPosInterval
from proto.gui.Button import Button
from proto.gui.Frame import Frame
from proto.gui.Label import Label
from proto.gui.HorizontalGroup import HorizontalGroup
from proto.engine.Font import Font
from proto.engine.TextureModel import TextureModel
from client.libs.gui.gamegui.AlarmLevelWidget import AlarmLevelWidgetClone
from client.libs.MiniGames import MiniGames
from client.libs.gui.GuiFactory import GuiFactory
from client.libs.gui.gamegui.AttributeStateIcon import AttributeStateIconClone
from client.libs.gui.gamegui.CharacterPortraitWidget import CharacterPortraitWidget
from client.libs.network.Protocol import factionIDToString, migameCodeToString
from client.libs.PlayerGroup import PlayerGroup
import client.libs.globalObjects as globalObjects

class UnitFrame(Button):

    def __init__(self, character, configDict, sortOrder=10, font=None, duration=1.0):
        self.character = character
        self.configDict = configDict
        self.coolnessIndicators = None
        self.popularityIndicators = None
        self.leadershipIndicators = None
        self.factionLogos = None
        self.attributesHG = None
        self.sortOrder = sortOrder
        self.alarmLevelShown = False
        fontIni = self.configDict.get('font', None)
        if fontIni:
            self.font = Font(fontIni).getTextFont()
        else:
            self.font = font
        self.fontSize = self.configDict.get('fontSize', 1)
        self.fontColor = self.configDict.get('fontColor', Vec4(0, 0, 0, 0))
        self.nameTrim = self.configDict.get('nameTrim', 100)
        self.alarmLevel = None
        self.miniGameIndicator = None
        self.skillLabel = None
        self.nameLabel = None
        self.duration = duration
        self.startPos = Vec3(0, 0, 0)
        self.startTarget = None
        self.startColor = Vec4(1, 1, 1, 1)
        self.resetAlarmlevel = False
        self.interval = None
        self.geom = None
        self.maskTexture = None
        self.maskTs = None
        self.defaultPortraits = None
        self.__setupMaskTexture()
        self._createPortrait()
        self._setupGeom()
        Button.__init__(self, geom=self.geom, relief=None, sortOrder=self.sortOrder, pressEffect=0)
        self.initialiseoptions(UnitFrame)
        self._createSkillLabel()
        self._createNameLabel()
        self.detachNode()
        return

    def _setupGeom(self):
        self.geom = NodePath('')
        backgroundPos = None
        backGroundTexture = self.configDict.get('backgroundTexture', None)
        baseTexture = self._getBaseTexture()
        backgroundPos = self.configDict.get('backgroundPos', None)
        if backGroundTexture:
            backGroundTexture = backGroundTexture.instanceTo(self.geom)
            if backgroundPos:
                backGroundTexture.setPos(backgroundPos)
        if self.defaultPortraits:
            self.defaultPortraits.reparentTo(self.geom)
            if backgroundPos:
                self.defaultPortraits.setPos(backgroundPos)
        if baseTexture:
            baseTexture = baseTexture.instanceTo(self.geom)
        return

    def _getBaseTexture(self):
        baseTexture = None
        playerGroup = PlayerGroup.getSingleton()
        if playerGroup is not None and self.character is not None and playerGroup.leader() == self.character.getObjectID() and len(playerGroup.members()) > 1:
            baseTexture = self.configDict.get('baseTextureLeader', None)
        else:
            baseTexture = self.configDict.get('baseTexture', None)
        return baseTexture

    def __setupMaskTexture(self):
        self.maskTexture = self.configDict.get('maskTexture', None)
        if self.maskTexture:
            self.maskTs = TextureStage('ts')
        else:
            logging.warning('%s._setupMaskTexture texture not loaded', self.__class__.__name__)
        return

    def destroy(self):
        self.__destroyInterval()
        self.character = None
        self.configDict = None
        if self.alarmLevel is not None:
            self.alarmLevel.destroy()
            self.alarmLevel = None
        if self.attributesHG is not None:
            self.attributesHG.destroy()
            self.attributesHG = None
        Button.destroy(self)
        return

    def _getCharacterSkill(self):
        skillText = None
        if self.character is not None:
            skillText = str(self.character.getSkillLevel())
        return skillText

    def _createSkillLabel(self):
        skillText = self._getCharacterSkill()
        if self.font:
            configSkillPos = self.configDict.get('skillPos', Vec3(0, 0, 0))
            self.skillLabel = DirectLabel(text=skillText, frameColor=(0, 0, 0, 0), text_align=TextNode.ACenter, text_font=self.font, text_scale=(float(self.fontSize), -float(self.fontSize)), text_fg=self.fontColor, textMayChange=0, relief=None)
            self.skillLabel.reparentTo(self)
            self.skillLabel.setPos(configSkillPos)
        return

    def _getCharacterName(self):
        if self.character is not None:
            nameText = self.character.getName()
        else:
            nameText = None
        return nameText

    def _createNameLabel(self):
        nameText = self._getCharacterName()
        if self.font:
            configNamePos = self.configDict.get('namePos', Vec3(0, 0, 0))
            configNameAlign = TextNode.ALeft
            guiFactory = GuiFactory.getSingleton()
            if guiFactory:
                configNameAlign = guiFactory.constants.get(self.configDict.get('nameAlign', 'TextNode.ALeft'), configNameAlign)
            else:
                logging.warning('UnitFrame._createNameLabel gui factory not loaded')
            self.nameLabel = Label(text=nameText, pos=configNamePos, frameColor=(0,
                                                                                 0,
                                                                                 0,
                                                                                 0), text_align=configNameAlign, text_font=self.font, text_scale=(float(self.fontSize), -float(self.fontSize)), text_fg=self.fontColor, text_trim=self.nameTrim, textMayChange=0, relief=None)
            self.nameLabel.reparentTo(self)
        else:
            logging.warning('UnitFrame._createNameLabel font not loaded')
        return

    def _createFactionLogo(self):
        if self.character is not None:
            faction = factionIDToString.get(self.character.getFaction(), '')
        else:
            faction = None
        logoFrameTexture = self.configDict.get('logoFrameTexture', None)
        logoPos = self.configDict.get('logoPos', Vec3(0, 0, 0))
        if logoFrameTexture:
            logoFrameTexture.instanceTo(self)
            logoFrameTextureFrame.setPos(logoPos)
        if self.factionLogos is not None:
            self.factionLogos.update(faction)
            self.factionLogos.reparentTo(self)
            self.factionLogos.setPos(logoPos)
        return

    def _createAttributeIndicators(self):
        if self.character is not None:
            popRank = self.character.getPopularityRank()
            coolRank = self.character.getCoolnessRank()
            leadRank = self.character.getLeadershipRank()
        else:
            popRank = None
            coolRank = None
            leadRank = None
        ranksPos = self.configDict.get('ranksPos', Vec3(0, 0, 0))
        if self.popularityIndicators:
            self.popularityIndicators.update(popRank)
        if self.coolnessIndicators:
            self.coolnessIndicators.update(coolRank)
        if self.leadershipIndicators:
            self.leadershipIndicators.update(leadRank)
        self.attributesHG = HorizontalGroup(0.0, 2.0, [self.popularityIndicators, self.coolnessIndicators, self.leadershipIndicators])
        self.attributesHG.setAlign(HorizontalGroup.ABottom)
        if self.configDict.get('alignAttributesRight', False):
            hgDimensions = self.attributesHG.getDimensions()
            ranksPos = ranksPos - Vec3(hgDimensions[0], 0, 0)
        self.attributesHG.setPos(ranksPos)
        self.attributesHG.reparentTo(self)
        return

    def _createAlarmLevelIndicator(self):
        self.alarmLevel = self.configDict.get('alarmLevel', None)
        if self.alarmLevel is not None:
            self.alarmLevel = AlarmLevelWidgetClone(self.alarmLevel)
            self.alarmLevel.setPos(self.configDict.get('alarmLevelPos', Vec3(0, 0, 0)))
            self.alarmLevel.reparentTo(self)
        self.updateAlarmLevel()
        return

    def _createMiniGameIndicator(self):
        if self.character is not None:
            playedMiniGame = self.character.getPlayingMinigameType()
        else:
            playedMiniGame = None
        miniGamePos = self.configDict.get('miniGamePos', Vec3(0, 0, 0))
        self.miniGameIndicator = self.configDict.get('minigameLogos', None)
        if self.miniGameIndicator:
            self.miniGameIndicator = AttributeStateIconClone(self.miniGameIndicator)
            self.miniGameIndicator.update('Minigame_%s' % playedMiniGame)
            self.miniGameIndicator.reparentTo(self)
            if miniGamePos:
                self.miniGameIndicator.setPos(miniGamePos)
        return

    def _createPortrait(self):
        self.defaultPortraits = self.configDict.get('defaultPortraits', None)
        if self.defaultPortraits is not None:
            self.defaultPortraits = CharacterPortraitWidget(name='', configPath=self.defaultPortraits, suppressMouse=1, state=DGG.DISABLED)
            defaultPortraitsScale = self.configDict.get('portraitScale', None)
            if defaultPortraitsScale:
                self.defaultPortraits.setScale(defaultPortraitsScale)
            self.updatePortrait()
        return

    def update(self, character):
        self.character = character
        self.updatePortrait()
        self.updateSkill()
        self.updateAlarmLevel()
        self.updateMiniGameIndicator()
        if self.nameLabel:
            self.nameLabel.destroy()
        self._createNameLabel()
        return

    def updateSkill(self):
        if self.skillLabel:
            self.skillLabel.destroy()
        self._createSkillLabel()
        return

    def _updateFaction(self):
        if self.character is not None and self.factionLogos:
            self.factionLogos.update(factionIDToString.get(self.character.getFaction(), ''))
        return

    def _updateAttributes(self):
        if self.character is not None:
            self.popularityIndicators.update(self.character.getPopularityRank())
            self.coolnessIndicators.update(self.character.getCoolnessRank())
            self.leadershipIndicators.update(self.character.getLeadershipRank())
            self.attributesHG.update()
        return

    def updateAlarmLevel(self):
        if self.character is not None and self.alarmLevel is not None:
            self.alarmLevel.update(self.character.getAlarmLevel())
        return

    def updateMiniGameIndicator(self):
        if self.character is not None and self.miniGameIndicator is not None:
            self.miniGameIndicator.update('Minigame_%s' % self.character.getPlayingMinigameType())
        return

    def updatePortrait(self):
        if self.character is not None and self.defaultPortraits is not None:
            self.defaultPortraits.update(self.character)
            self._setupMask(self.defaultPortraits)
            if self.geom:
                self['geom'] = self.geom
        return

    def _setupMask(self, geom):
        if self.maskTexture and self.maskTs:
            geom.setTexture(self.maskTs, self.maskTexture)
        return

    def showAlarmLevel(self, show):
        if show:
            if self.alarmLevel is not None:
                self.alarmLevel.show()
            if self.miniGameIndicator is not None:
                self.miniGameIndicator.show()
            self.alarmLevelShown = True
        elif self.alarmLevel is not None:
            self.alarmLevel.hide()
        if self.miniGameIndicator is not None:
            self.miniGameIndicator.hide()
        self.alarmLevelShown = False
        return

    def __destroyInterval(self):
        if self.interval:
            self.interval.finish()
            self.interval = None
        return

    def __playInterval(self, interval):
        self.__destroyInterval()
        self.interval = interval
        self.interval.start()
        return

    def dock(self, targetPos, targetParent, showAlarmLevel=None):
        self.startTarget = self.getParent()
        startPos = targetParent.getRelativePoint(self.getParent(), self.getPos())
        self.setPos(startPos)
        self.reparentTo(globalObjects.getCenter())
        self.resetAlarmlevel = False
        if showAlarmLevel is not None and self.alarmLevelShown != showAlarmLevel:
            self.resetAlarmlevel = True
            self.showAlarmLevel(showAlarmLevel)
        self.startPos = startPos
        self.__playInterval(LerpPosInterval(self, self.duration, targetPos, blendType='easeInOut'))
        return

    def undock(self):
        interval = LerpPosInterval(self, self.duration, self.startPos, blendType='easeInOut')
        interval = Sequence(interval, Func(self.__undockIntervalFinish))
        self.__playInterval(interval)
        return

    def __undockIntervalFinish(self):
        if self.startTarget is not None and not self.getParent().isEmpty():
            startPos = self.startTarget.getRelativePoint(self.getParent(), self.getPos())
            self.setPos(startPos)
            self.reparentTo(self.startTarget)
        self.startTarget = None
        if self.resetAlarmlevel:
            self.showAlarmLevel(not self.alarmLevelShown)
            self.resetAlarmlevel = False
        return

    def setClickHandler(self, func, param):
        self['command'] = func
        self['extraArgs'] = [param]
        return


class PlayerUnitFrame(UnitFrame):

    def __init__(self, character, configDict, sortOrder=10, font=None, duration=1.0, coolnessIndicators=None, popularityIndicators=None, leadershipIndicators=None, factionLogos=None):
        UnitFrame.__init__(self, character, configDict, sortOrder, font, duration)
        if coolnessIndicators:
            self.coolnessIndicators = AttributeStateIconClone(coolnessIndicators)
        if popularityIndicators:
            self.popularityIndicators = AttributeStateIconClone(popularityIndicators)
        if leadershipIndicators:
            self.leadershipIndicators = AttributeStateIconClone(leadershipIndicators)
        if factionLogos:
            self.factionLogos = AttributeStateIconClone(factionLogos)
        self._createFactionLogo()
        self._createAttributeIndicators()
        self._createAlarmLevelIndicator()
        self._createMiniGameIndicator()
        self.initialiseoptions(PlayerUnitFrame)
        return

    def update(self, character):
        UnitFrame.update(self, character)
        self._updateFaction()
        self._updateAttributes()
        return

    def _createMiniGameIndicator(self):
        return


class TargetUnitFrame(UnitFrame):

    def __init__(self, character, configDict, sortOrder=10, font=None, duration=1.0, coolnessIndicators=None, popularityIndicators=None, leadershipIndicators=None, factionLogos=None):
        UnitFrame.__init__(self, character, configDict, sortOrder, font, duration)
        if coolnessIndicators:
            self.coolnessIndicators = AttributeStateIconClone(coolnessIndicators)
        if popularityIndicators:
            self.popularityIndicators = AttributeStateIconClone(popularityIndicators)
        if leadershipIndicators:
            self.leadershipIndicators = AttributeStateIconClone(leadershipIndicators)
        if factionLogos:
            self.factionLogos = AttributeStateIconClone(factionLogos)
        self._createFactionLogo()
        if self.character is None or self.character is not None and self.character.getCharacterClass() != 'npc':
            self._createAttributeIndicators()
            self._createAlarmLevelIndicator()
            self._createMiniGameIndicator()
        self.initialiseoptions(TargetUnitFrame)
        return

    def update(self, character):
        UnitFrame.update(self, character)
        self._updateFaction()
        if self.character and self.character.getCharacterClass() != 'npc':
            self._updateAttributes()
        return


class GroupUnitFrame(UnitFrame):

    def __init__(self, character, configDict, sortOrder=10, font=None, duration=1.0):
        UnitFrame.__init__(self, character, configDict, sortOrder, font, duration)
        self._createAlarmLevelIndicator()
        self._createMiniGameIndicator()
        self.initialiseoptions(GroupUnitFrame)
        return


class MiniGameUnitFrame(UnitFrame):

    def __init__(self, character, configDict, sortOrder=10, font=None, duration=1.0):
        self.defaultPortraitID = None
        self.skillLevel = None
        UnitFrame.__init__(self, character, configDict, sortOrder, font, duration)
        self.initialiseoptions(MiniGameUnitFrame)
        return

    def _getCharacterName(self):
        ret = ''
        if self.character is not None:
            trigger = self.character.getPlayingMinigameTrigger()
            if trigger is not None:
                minigames = MiniGames.getSingleton()
                minigameType = trigger.getMiniGameType()
                if minigames is not None and minigameType:
                    ret = minigames.getMinigameLocalizedName(minigameType)
        return ret

    def _getCharacterSkill(self):
        if self.skillLevel is None:
            return ''
        return str(self.skillLevel)

    def _createPortrait(self):
        UnitFrame._createPortrait(self)
        if self.defaultPortraits is not None:
            self.defaultPortraitID = self.defaultPortraits.initialValue
        return

    def updatePortrait(self):
        if self.character and self.defaultPortraits:
            minigameTypeStringCode = self.defaultPortraitID
            trigger = self.character.getPlayingMinigameTrigger()
            if trigger is not None:
                minigameTypeStringCode = migameCodeToString.get(trigger.getMiniGameType(), minigameTypeStringCode)
            self.defaultPortraits.update(minigameTypeStringCode)
            self._setupMask(self.defaultPortraits)
        return

    def update(self, skillLevel=None):
        if skillLevel is not None:
            self.skillLevel = skillLevel
        UnitFrame.update(self, self.character)
        if self.geom:
            self['geom'] = self.geom
        return


# return  # was bare module-level return

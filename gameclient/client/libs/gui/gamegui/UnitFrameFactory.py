# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\UnitFrameFactory.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from panda3d.core import Vec3, Vec4, NodePath
from panda3d.core import TextNode, Texture
from direct.actor.Actor import Actor
from direct.gui.DirectGui import DirectLabel
import direct.gui.DirectGuiGlobals as DGG
from proto.gui.Button import Button
from proto.gui.Frame import Frame
from proto.gui.HorizontalGroup import HorizontalGroup
from proto.gui.OrderedGeom import OrderedGeom
from proto.engine.Font import Font
from proto.framework.Configurable import Configurable
from client.libs.gui.gamegui.UnitFrame import PlayerUnitFrame, TargetUnitFrame, GroupUnitFrame, MiniGameUnitFrame
from client.libs.gui.gamegui.AttributeStateIcon import AttributeStateIcon, AttributeStateIconClone
from client.libs.gui.gamegui.AlarmLevelWidget import AlarmLevelWidget
import client.libs.globalObjects as globalObjects

class UnitFrameFactory(Configurable):
    ALeft = 0
    ARight = 1

    def __init__(self, configPath):
        self.PCUnitFrameConfig = {}
        self.TargetUnitFrameConfig = {}
        self.GroupUnitFrameConfig = {}
        self.minigameTriggerUnitFrameConfig = {}
        self.sortOrder = 10
        self.font = None
        self.factionLogos = None
        self.leaderShipIcons = None
        self.coolnessIcons = None
        self.popularityIcons = None
        self.dockingDuration = 1.0
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def destroy(self):
        for alarmLevel in [self.PCUnitFrameConfig.get('alarmLevel'), self.TargetUnitFrameConfig.get('alarmLevel'), self.GroupUnitFrameConfig.get('alarmLevel'), self.minigameTriggerUnitFrameConfig.get('alarmLevel')]:
            if alarmLevel is not None:
                alarmLevel.destroy()

        self.PCUnitFrameConfig = {}
        self.TargetUnitFrameConfig = {}
        self.GroupUnitFrameConfig = {}
        self.minigameTriggerUnitFrameConfig = {}
        self.sortOrder = 10
        self.font = None
        self.factionLogos = None
        self.leaderShipIcons = None
        self.coolnessIcons = None
        self.popularityIcons = None
        return

    def createPlayerUnitFrame(self, character):
        unitFrame = PlayerUnitFrame(character, self.PCUnitFrameConfig, self.sortOrder, self.font, self.dockingDuration, self.coolnessIcons, self.popularityIcons, self.leaderShipIcons, self.factionLogos)
        self.checkIfInstance(unitFrame)
        return unitFrame

    def createTargetUnitFrame(self, character):
        unitFrame = TargetUnitFrame(character, self.TargetUnitFrameConfig, self.sortOrder, self.font, self.dockingDuration, self.coolnessIcons, self.popularityIcons, self.leaderShipIcons, self.factionLogos)
        self.checkIfInstance(unitFrame)
        return unitFrame

    def createGroupUnitFrame(self, character):
        unitFrame = GroupUnitFrame(character, self.GroupUnitFrameConfig, self.sortOrder, self.font, self.dockingDuration)
        self.checkIfInstance(unitFrame)
        return unitFrame

    def createMiniGameUnitFrame(self, character):
        unitFrame = MiniGameUnitFrame(character, self.minigameTriggerUnitFrameConfig, self.sortOrder, self.font, self.dockingDuration)
        self.checkIfInstance(unitFrame)
        return unitFrame

    def checkIfInstance(self, unitFrame):
        show = False
        if globalObjects.sectorRegistry:
            sector = globalObjects.sectorRegistry.getCurrentSector()
            if sector:
                show = sector.isInstance()
        unitFrame.showAlarmLevel(show)
        return

    def setSortOrder(self, data):
        self.sortOrder = data
        return

    def setFont(self, data):
        self.font = Font(data).getTextFont()
        return

    def setFactionLogos(self, data):
        self.factionLogos = AttributeStateIcon(name='', configPath=data, suppressMouse=1, state=DGG.DISABLED)
        self.factionLogos.detachNode()
        return

    def setLeaderShipIcons(self, data):
        self.leaderShipIcons = AttributeStateIcon(name='', configPath=data, suppressMouse=1, state=DGG.DISABLED)
        self.leaderShipIcons.detachNode()
        return

    def setCoolnessIcons(self, data):
        self.coolnessIcons = AttributeStateIcon(name='', configPath=data, suppressMouse=1, state=DGG.DISABLED)
        self.coolnessIcons.detachNode()
        return

    def setPopularityIcons(self, data):
        self.popularityIcons = AttributeStateIcon(name='', configPath=data, suppressMouse=1, state=DGG.DISABLED)
        self.popularityIcons.detachNode()
        return

    def setDockingDuration(self, data):
        self.dockingDuration = data
        return

    def loadPCUnitFrameData(self, data):
        self.PCUnitFrameConfig = self.preloadUnitFrameGeoms(data)
        return

    def loadTargetUnitFrameData(self, data):
        self.TargetUnitFrameConfig = self.preloadUnitFrameGeoms(data)
        return

    def loadGroupUnitFrameData(self, data):
        self.GroupUnitFrameConfig = self.preloadUnitFrameGeoms(data)
        return

    def loadMiniGameUnitFrameData(self, data):
        self.minigameTriggerUnitFrameConfig = self.preloadUnitFrameGeoms(data)
        return

    def preloadUnitFrameGeoms(self, data):
        for textGeomName in ['baseTexture', 'baseTextureLeader', 'backgroundTexture', 'logoFrameTexture']:
            textGeom = data.get(textGeomName, None)
            if textGeom is not None:
                data[textGeomName] = OrderedGeom(textGeom).geom

        for attributeStateIconName in ['minigameLogos']:
            attributeStateIcon = data.get(attributeStateIconName, None)
            if attributeStateIcon:
                data[attributeStateIconName] = AttributeStateIcon(name='', configPath=attributeStateIcon, suppressMouse=1, state=DGG.DISABLED)
                data[attributeStateIconName].detachNode()

        maskTexture = data.get('maskTexture', None)
        if maskTexture:
            try:
                maskTexture = loader.loadTexture(maskTexture, maskTexture)
            except IOError:
                maskTexture = None

        if maskTexture:
            maskTexture.setMagfilter(Texture.FTLinear)
            maskTexture.setMinfilter(Texture.FTLinearMipmapLinear)
            data['maskTexture'] = maskTexture
        else:
            logging.warning("%s.preloadUnitFrameGeoms texture '%s' not available", self.__class__.__name__, data.get('maskTexture'))
        alarmLevel = data.get('alarmLevel', None)
        if alarmLevel:
            data['alarmLevel'] = AlarmLevelWidget('', alarmLevel, relief=None, suppressMouse=1, state=DGG.DISABLED)
            data['alarmLevel'].detachNode()
        return data


# return  # was bare module-level return

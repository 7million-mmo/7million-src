# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\MiniMap.pyo
# Compiled at: 2009-12-01 03:22:30
import logging, os, webbrowser
from panda3d.core import TextureAttrib, TextureStage, Texture, TransparencyAttrib, NodePath
from panda3d.core import PNMPainter, PNMBrush, PNMImage, PNMImageHeader, Filename, Vec2, Vec3, Vec4D, Vec4, Mat3
from direct.gui.DirectGui import DirectFrame
from proto.engine.StaticModel import StaticModel
from proto.engine.TextureModel import TextureModel
from proto.engine.Customizable import assignTextureToGeomNode, getTextureFromGeomNode
from proto.engine.StreamingWorldManager import StreamingWorldManager
from proto.framework.Configurable import Configurable
from proto.framework.Singleton import Singleton
from proto.framework.Runnable import Runnable
from proto.framework.fileUtilities import fixedJoin, pathExists
from proto.framework.Service import Service, handle
from client.libs.NewspaperLogic import NewspaperLogic
from client.libs.PlayerCharacterRegistry import PlayerCharacterRegistry, getOwnPlayer
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.NpcCategoryMessageHandler import NpcCategoryMessageHandler
from client.libs.network.Protocol import groupAlarmLevelNotificationMsg, breakInTimeLeftMsg, currentBreakInTimeLeftMsg, serverTimeMsg
from client.libs.network.Protocol import NC_TrainerValue, NC_VendorValue, NC_OffersQuestValue, NC_QuestCanBeReturnedValue, NC_OffersRepeatableQuestValue, NC_RepeatableQuestCanBeReturnedValue, NC_Guard
from client.libs.network.Protocol import beginEasyBuyMsg, getAccountingUrlMsg, accountingUrlMsg, rejectedMsg
from client.libs.network.Message import MessageOut
from client.libs.utilities import getCorrectedPath
from client.libs.network.Handler import Handler
from client.libs.network.ProtocolDatatypes import Bitfield
from client.libs.DialogManager import DialogManager
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName, finishAllPendingIntervals
from client.libs.TutorialLogic import isTutorialEnabled
from client.libs.TextOutputDispatcher import TextOutputDispatcher
import client.libs.globalObjects as globalObjects

def _convertVec3ToVec2(v3):
    return Vec2(v3[0], v3[1])


def _convertVec2ToVec3(v2):
    return Vec3(v2[0], v2[1], 0)


class _SubImage:

    def __init__(self, image, pos):
        self.image = image
        self.idx = StreamingWorldManager.getWorldCoords(_convertVec2ToVec3(pos))
        self.pos = _convertVec3ToVec2(StreamingWorldManager.getWorldMin(self.idx))
        self.posRightTop = _convertVec3ToVec2(StreamingWorldManager.getWorldMax(self.idx))
        return


class _ImageDatabase:

    def __init__(self):
        self.images = {}
        self.xsorted = []
        self.ysorted = []
        return

    def append(self, image):
        self.images[(image.idx[0], image.idx[1])] = image
        return

    def getImages(self, minPoint, maxPoint):
        minIndex = StreamingWorldManager.getWorldCoords(_convertVec2ToVec3(minPoint))
        maxIndex = StreamingWorldManager.getWorldCoords(_convertVec2ToVec3(maxPoint))
        return [self.images[idx] for idx in [(x, y) for x in range(int(minIndex[0]), int(maxIndex[0]) + 1) for y in range(int(minIndex[1]), int(maxIndex[1]) + 1)] if idx in self.images]


class _MapSettings(Configurable):

    def __init__(self, configPath):
        self.maps = _ImageDatabase()
        self.mapsData = {}
        self.pixelsPerUnit = 4
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def initialize(self):
        Configurable.initialize(self)
        self.initializeMaps(self.mapsData)
        return

    def setPixelsPerUnit(self, units):
        self.pixelsPerUnit = units
        return

    def getPixelsPerUnit(self):
        return self.pixelsPerUnit

    def loadMapsData(self, data):
        self.mapsData = data
        return

    def initializeMaps(self, data):
        for (mapName, mapPos) in list(data.items()):
            filename = fixedJoin(os.path.dirname(self.path), mapName + '.png')
            loaded = False
            if pathExists(filename):
                f = Filename(filename)
                f.setBinary()
                mapImage = PNMImage()
                loaded = mapImage.read(f)
                logging.info('loading Texture %s %s %s', mapName, filename, mapPos)
                if loaded:
                    self.maps.append(_SubImage(mapImage, mapPos))
            if not loaded:
                logging.warning('could not load Texture %s', filename)

        return


class MiniMap(Runnable, Service, Configurable, GuiBuilder, Singleton):

    def __init__(self, configPath, messageDispatcher, answerDispatcher):
        GuiBuilder.__init__(self)
        Singleton.__init__(self)
        Service.__init__(self, 'Minimap')
        Runnable.__init__(self)
        self.deactivate()
        self.windowLayout = None
        self.mapIniFileName = None
        self.mapGeom = None
        self.mapSettings = _MapSettings(None)
        self.hidden = False
        self.mapZoom = 1.0
        self.mapGeomOffset = Vec3(0, 0, 0)
        self.offset = Vec2(0, 0)
        self.mapSize = Vec3(1, 0, 1)
        self.mapCenterOnScreen = Vec3(0, 0, 0)
        self.defaultMapTexture = None
        self.mapImage = None
        self.mapTextureSize = None
        self.mapTexture = None
        self.cullBias = 1.0
        self.wayPointColor = Vec4D(1, 0, 0, 1)
        self.wayPointThickness = 3
        self.playersNodePath = None
        self.vendorsNodePath = None
        self.questorsNodePath = None
        self.questorsReturnNodePath = None
        self.camerasNodePath = None
        self.blinkingPointsNodePath = None
        self.blinkingPointsIntervalMaker = None
        self.blinkingPointsInterval = None
        self.playerPointNode = None
        self.playerPointColor = Vec4(1, 1, 1, 1)
        self.ownPlayerPointColor = Vec4(1, 1, 1, 1)
        self.trainerPointColor = Vec4(1, 1, 1, 1)
        self.vendorPointColor = Vec4(0, 1, 0, 1)
        self.questorPointColor = Vec4(1, 1, 1, 1)
        self.questorReturnPointColor = Vec4(1, 1, 1, 1)
        self.pointTexture = None
        self.pointBounds = None
        self.playerPointTexture = None
        self.playerPointBounds = None
        self.playerPointHeading = True
        self.vendorPointTexture = None
        self.vendorPointBounds = None
        self.vendorPointHeading = True
        self.questorPointTexture = None
        self.questorPointBounds = None
        self.questorPointHeading = True
        self.questorReturnPointTexture = None
        self.questorReturnPointBounds = None
        self.questorReturnPointHeading = True
        self.cameraPointTexture = None
        self.cameraPointBounds = None
        self.cameraPointHeading = True
        self.newspaperButton = None
        self.flashNewspaperIntervalMaker = None
        self.flashNewspaperInterval = None
        Configurable.__init__(self, configPath)
        self.initialize()
        self.matrixFromWorldToTexture = None
        self.matrixFromWorldToMiniMap = None
        self.matrixMiniMapTextureTranslation = None
        self.__initMatrices()
        self.waypointCoordinates = None
        self.waypointConnections = None
        self.buildGuiElements(self.windowLayout)
        self.newspaperButton = self.getElementByName('newspaperButton')
        self.hide()
        messageDispatcher.registerHandler(groupAlarmLevelNotificationMsg, Handler(self.groupAlarmLevelNotification))
        messageDispatcher.registerHandler(currentBreakInTimeLeftMsg, Handler(self.currentBreakInTimeLeft))
        messageDispatcher.registerHandler(serverTimeMsg, Handler(self.serverTimeSynchronization))
        answerDispatcher.registerAnswerHandler(getAccountingUrlMsg, Handler(self.onAccountingUrlMsg))
        self.cameras = None
        self.cameraPositions = []
        self.miniGameTriggerPositions = []
        return

    def destroy(self):
        Runnable.deactivate(self)
        if self.blinkingPointsInterval is not None:
            self.blinkingPointsInterval.finish()
            self.blinkingPointsInterval = None
        if self.flashNewspaperInterval is not None:
            self.flashNewspaperInterval.finish()
            self.flashNewspaperInterval = None
        finishAllPendingIntervals(self)
        GuiBuilder.destroy(self)
        for node in [self.mapGeom, self.playersNodePath, self.vendorsNodePath, self.questorsNodePath, self.questorsReturnNodePath, self.camerasNodePath, self.blinkingPointsNodePath, self.playerPointNode, self.playerPointTexture, self.vendorPointTexture, self.questorPointTexture, self.questorReturnPointTexture, self.cameraPointTexture]:
            if node:
                node.removeNode()

        self.pointTexture = None
        self.playerPointTexture = None
        self.vendorPointTexture = None
        self.questorPointTexture = None
        self.questorReturnPointTexture = None
        self.cameraPointTexture = None
        self.pointTextureSizes = {}
        self.mapGeom = None
        self.playersNodePath = None
        self.vendorsNodePath = None
        self.questorsNodePath = None
        self.questorsReturnNodePath = None
        self.camerasNodePath = None
        self.blinkingPointsNodePath = None
        self.waypointCoordinates = None
        self.waypointConnections = None
        Service.destroy(self)
        return

    def deactivate(self):
        Runnable.deactivate(self)
        Service.deactivate(self)
        return

    def activate(self):
        Runnable.activate(self)
        Service.activate(self)
        return

    def __initMatrices(self):
        self.matrixFromWorldToTexture = Mat3.identMat()
        self.matrixFromWorldToMiniMap = Mat3.identMat()
        self.matrixMiniMapTextureTranslation = Mat3.identMat()
        return

    def initialize(self):
        Configurable.initialize(self)
        if self.mapGeom:
            self.mapGeom.setPos(self.mapGeomOffset)
            offsetScreenV3 = self.mapGeomOffset + self.mapSize * 0.5
            self.mapCenterOnScreen = Vec2(offsetScreenV3[0], offsetScreenV3[2])
        self.mapRaduiusSquared = self.mapSize[0] * self.mapSize[0] * 0.25 * self.cullBias
        self.playersNodePath = NodePath('playersMiniMappoints')
        self.playersNodePath.reparentTo(globalObjects.getTopRight())
        self.vendorsNodePath = NodePath('vendorsMiniMappoints')
        self.vendorsNodePath.reparentTo(globalObjects.getTopRight())
        self.questorsNodePath = NodePath('questorsMiniMappoints')
        self.questorsNodePath.reparentTo(globalObjects.getTopRight())
        self.questorsReturnNodePath = NodePath('questorsReturnMiniMappoints')
        self.questorsReturnNodePath.reparentTo(globalObjects.getTopRight())
        self.camerasNodePath = NodePath('camerasMiniMappoints')
        self.camerasNodePath.reparentTo(globalObjects.getTopRight())
        self.blinkingPointsNodePath = NodePath('blinkingMiniMappoints')
        self.blinkingPointsNodePath.reparentTo(globalObjects.getTopRight())
        if self.blinkingPointsIntervalMaker:
            self.blinkingPointsInterval = self.blinkingPointsIntervalMaker.interval(self.blinkingPointsNodePath)
            self.blinkingPointsInterval.loop()
        if self.playerPointTexture:
            self.playerPointNode = NodePath('')
            self.playerPointNode.reparentTo(globalObjects.getTopRight())
            self.playerPointTexture.instanceTo(self.playerPointNode)
            self.playerPointNode.setColor(self.ownPlayerPointColor)
            if self.mapGeom:
                self.playerPointNode.setPos(Vec3(self.mapCenterOnScreen[0], 0, self.mapCenterOnScreen[1]))
        return

    def hide(self):
        self.hidden = True
        for element in [self.mapGeom, self.playersNodePath, self.questorsNodePath, self.questorsReturnNodePath, self.vendorsNodePath, self.camerasNodePath, self.blinkingPointsNodePath, self.playerPointNode] + self.getRootElements():
            if element:
                element.hide()

        return

    def show(self):
        self.hidden = False
        for element in [self.mapGeom, self.playersNodePath, self.questorsNodePath, self.questorsReturnNodePath, self.vendorsNodePath, self.camerasNodePath, self.blinkingPointsNodePath, self.playerPointNode] + self.getRootElements():
            if element is not None:
                element.show()

        self.updateTutorialStatus(isTutorialEnabled())
        return

    def __extractCenter(self, entity):
        pos = entity.getPos()
        if entity.getModel():
            if entity.getNumChildren() > 0:
                bounds = entity.getChild(0).getBounds()
                if not bounds.isEmpty():
                    pos += bounds.getCenter()
                else:
                    logging.warning('empty / not streamed in yet model encountered: %s', str(entity))
        return Vec2(pos.getX(), pos.getY())

    def __extractPositions(self, source):
        if source:
            return [s for s in source]
        else:
            return []
        return

    def setCamerasInfo(self, cameras):
        self.cameras = cameras
        if cameras:
            self.cameraPositions = self.__extractPositions(cameras)
        else:
            self.cameraPositions = []
        return

    def setMiniGamesInfo(self, minigames):
        if minigames:
            self.miniGameTriggerPositions = self.__extractPositions([m for m in minigames if m.isNotSolved()])
        else:
            self.miniGameTriggerPositions = []
        return

    def updateTutorialStatus(self, isTutorialEnabled):
        if not self.hidden:
            for elementName in ['newspaperButton', 'cityMapButton', 'easyBuyButton', 'dscButton']:
                element = self.getElementByName(elementName)
                if element:
                    if isTutorialEnabled:
                        element.hide()
                    else:
                        element.show()

        return

    @handle('newspaperStateChange')
    def __updateNewspaperButton(self):
        if self.flashNewspaperInterval is not None:
            self.flashNewspaperInterval.finish()
            self.flashNewspaperInterval = None
        if self.newspaperButton is not None:
            visible = False
            newspaperLogic = NewspaperLogic.getSingleton()
            if newspaperLogic and newspaperLogic.isNewspaperAvailable():
                visible = True
            if visible:
                self.newspaperButton.show()
                if newspaperLogic and not newspaperLogic.isNewspaperRead():
                    if self.flashNewspaperIntervalMaker:
                        self.flashNewspaperInterval = self.flashNewspaperIntervalMaker.interval(self.newspaperButton)
                        self.flashNewspaperInterval.loop()
            else:
                self.newspaperButton.hide()
        return

    def setSectorInfo(self, levelDir, isInstance, sectorName, waypointCoordinates, waypointConnections):
        self.setCamerasInfo(None)
        self.setMiniGamesInfo(None)
        self.mapSettings = _MapSettings(None)
        self.setSectorName(sectorName)
        self.show()
        self.__updateNewspaperButton()
        self.waypointCoordinates = waypointCoordinates
        self.waypointConnections = waypointConnections
        self.isInstance = isInstance
        self.activate()
        if self.mapIniFileName:
            self.setMiniMapTexture(levelDir)
        else:
            self.deactivate()
            self.setMiniMapTexture('')
            if self.mapGeom:
                self.mapGeom.setTexPos(TextureStage.getDefault(), 0.5, 0.5, 0)
                self.mapGeom.setTexScale(TextureStage.getDefault(), 1, 1)
            self.playersNodePath.hide()
            self.questorsNodePath.hide()
            self.questorsReturnNodePath.hide()
            self.vendorsNodePath.hide()
            self.camerasNodePath.hide()
            self.blinkingPointsNodePath.hide()
            self.playerPointNode.hide()
        clockWidget = self.getElementByName('clock')
        if clockWidget:
            clockWidget.setIsInstance(isInstance)
        alarmLevelWidget = self.getElementByName('alarmLevel')
        if alarmLevelWidget:
            if isInstance:
                alarmLevelWidget.show()
            else:
                alarmLevelWidget.hide()
        return

    def setSectorName(self, sectorName):
        if sectorName == None:
            sectorName = ''
        sectorNameElement = self.getElementByName('sectorName')
        if sectorNameElement:
            sectorNameElement.trimText(sectorName)
        return

    def updateTransformationMatrices(self):
        pixelsPerUnit = float(self.mapSettings.getPixelsPerUnit())
        scale = Vec2(pixelsPerUnit, -pixelsPerUnit)
        self.matrixFromWorldToTexture = Mat3.translateMat(self.offset) * Mat3.scaleMat(scale)
        scale = Vec2(pixelsPerUnit / self.mapTextureSize[0], pixelsPerUnit / self.mapTextureSize[1])
        offset = Vec2(self.offset[0], self.offset[1] - pixelsPerUnit / self.mapTextureSize[1])
        self.matrixMiniMapTextureTranslation = Mat3.translateMat(offset) * Mat3.scaleMat(scale)
        return

    def prepareTexture(self):
        self.mapImage.clear(int(self.mapTextureSize[0]), int(self.mapTextureSize[1]))
        oldOffset = self.offset
        pixelsPerUnit = float(self.mapSettings.getPixelsPerUnit())
        player = getOwnPlayer()
        if player:
            playerPos3D = player.getPos()
            playerPos2D = Vec2(playerPos3D[0], playerPos3D[1])
            self.offset = Vec2(self.mapTextureSize[0] * 0.5 / pixelsPerUnit, -self.mapTextureSize[1] * 0.5 / pixelsPerUnit) - playerPos2D
        else:
            self.offset = Vec2(0, 0)
        self.updateTransformationMatrices()
        pos1 = Vec2(0, -self.mapTextureSize[1] / pixelsPerUnit) - self.offset
        pos2 = Vec2(self.mapTextureSize[0] / pixelsPerUnit, 0) - self.offset
        for subImage in self.mapSettings.maps.getImages(pos1, pos2):
            pLeftBottom = self.matrixFromWorldToTexture.xformPoint(subImage.pos)
            pRightTop = self.matrixFromWorldToTexture.xformPoint(subImage.posRightTop)
            pLeftTop = Vec2(pLeftBottom[0], pRightTop[1])
            pRightBottom = Vec2(pRightTop[0], pLeftBottom[1])
            if pLeftTop[0] >= 0 or pLeftTop[1] >= 0 or pRightBottom[0] < self.mapTextureSize[0] or pRightBottom[1] < self.mapTextureSize[1]:
                start = Vec2(0, 0)
                pLeftTopBefore = pLeftTop
                if pLeftTop[0] < 0 and pLeftTop[1] < 0:
                    pLeftTop = Vec2(0, 0)
                elif pLeftTop[0] < 0:
                    pLeftTop = Vec2(0, pLeftTop[1])
                elif pLeftTop[1] < 0:
                    pLeftTop = Vec2(pLeftTop[1], 0)
                if pRightBottom[0] > self.mapTextureSize[0] - 1 and pRightBottom[1] > self.mapTextureSize[1] - 1:
                    pRightBottom = Vec2(self.mapTextureSize[0] - 1, self.mapTextureSize[1] - 1)
                elif pRightBottom[0] > self.mapTextureSize[0] - 1:
                    pRightBottom = Vec2(self.mapTextureSize[0] - 1, pRightBottom[1])
                elif pRightBottom[1] > self.mapTextureSize[1] - 1:
                    pRightBottom = Vec2(pRightBottom[0], self.mapTextureSize[1] - 1)
                startOffset = pLeftTop - pLeftTopBefore
                size = pRightBottom - pLeftTop
                self.mapImage.copySubImage(subImage.image, int(pLeftTop[0] + 0.5), int(pLeftTop[1] + 0.5), int(startOffset[0] + 0.5), int(startOffset[1] + 0.5), int(size[0] + 0.5), int(size[1] + 0.5))

        self.paintWayPointsIntoTexture(self.waypointCoordinates, self.waypointConnections)
        self.mapTexture = Texture()
        self.mapTexture.load(self.mapImage)
        return

    def paintWayPointsIntoTexture(self, waypointCoordinates, waypointConnections):
        painter = PNMPainter(self.mapImage)
        wpc = self.wayPointColor
        brush = PNMBrush.makeSpot(Vec4(float(wpc[0]), float(wpc[1]), float(wpc[2]), float(wpc[3])), self.wayPointThickness, True)
        painter.setPen(brush)
        for (idxFrom, idxTo) in self.waypointConnections:
            pFrom = self.matrixFromWorldToTexture.xformPoint(self.waypointCoordinates[idxFrom])
            pTo = self.matrixFromWorldToTexture.xformPoint(self.waypointCoordinates[idxTo])
            painter.drawLine(pFrom[0], pFrom[1], pTo[0], pTo[1])

        return

    def __assignTexture(self, texture):
        if texture and self.mapGeom:
            geomNodes = self.mapGeom.findAllMatches('**/+GeomNode')
            if len(geomNodes):
                assignTextureToGeomNode(geomNodes[0].node(), texture)
        return

    def setMiniMapTexture(self, levelDir):
        if levelDir:
            optimizedLevelDir = fixedJoin(levelDir, '__optimized__')
            if pathExists(optimizedLevelDir):
                levelDir = optimizedLevelDir
            iniFileName = fixedJoin(levelDir, self.mapIniFileName)
            self.mapSettings = _MapSettings(iniFileName)
            if len(self.mapSettings.maps.images) > 0:
                self.prepareTexture()
            else:
                logging.warning('MiniMap: could not load any Textures from %s', iniFileName)
                self.mapTexture = None
        else:
            logging.warning('MiniMap: no leveldir specified.')
            self.mapSettings = _MapSettings(None)
            self.mapTexture = None
        if self.mapGeom:
            if self.mapTexture:
                self.__assignTexture(self.mapTexture)
            elif self.defaultMapTexture:
                self.__assignTexture(self.defaultMapTexture)
            scale = Vec2(self.mapSize[0] / self.mapTextureSize[0], self.mapSize[2] / self.mapTextureSize[1])
            scale *= self.mapZoom
            self.mapGeom.setTexScale(TextureStage.getDefault(), scale[0], scale[1])
            self.mapGeom.setTransparency(TransparencyAttrib.MNone, 1)
        return

    def updateTextureMatrix(self):
        player = getOwnPlayer()
        if player:
            playerPos3D = player.getPos()
            playerPos2D = Vec2(playerPos3D[0], playerPos3D[1])
            texPos = self.matrixFromWorldToTexture.xformPoint(playerPos2D)
            needRecalc = False
            if texPos[0] < self.mapSize[0] * 0.5:
                needRecalc = True
            elif texPos[0] > self.mapTextureSize[0] - self.mapSize[0] * 0.5:
                needRecalc = True
            if texPos[1] < self.mapSize[2] * 0.5:
                needRecalc = True
            elif texPos[1] > self.mapTextureSize[1] - self.mapSize[2] * 0.5:
                needRecalc = True
            if needRecalc:
                self.prepareTexture()
                self.__assignTexture(self.mapTexture)
            if self.mapGeom:
                mapPos = self.matrixMiniMapTextureTranslation.xformPoint(playerPos2D)
                self.mapGeom.setTexPos(TextureStage.getDefault(), mapPos[0], mapPos[1], 0)
            pixelsPerUnit = float(self.mapSettings.getPixelsPerUnit())
            scale = Vec2(pixelsPerUnit / self.mapZoom, -pixelsPerUnit / self.mapZoom)
            self.matrixFromWorldToMiniMap = Mat3.translateMat(-playerPos2D) * Mat3.scaleMat(scale) * Mat3.translateMat(self.mapCenterOnScreen)
        return

    def updatePoints(self, points, pointsNodePath, textureModel, bounds):
        if self.pointTexture and pointsNodePath:
            currentpointsInScene = pointsNodePath.getNumChildren()
            curpointNodeIdx = 0
            pointIdx = 0
            while pointIdx < len(points):
                posOnMiniMap = self.matrixFromWorldToMiniMap.xformPoint(points[pointIdx][0])
                visible = Vec2(posOnMiniMap - self.mapCenterOnScreen).lengthSquared() < self.mapRaduiusSquared
                heading = points[pointIdx][1]
                if bounds is not None and visible:
                    rotateMat = Mat3.rotateMat(-heading)
                    if visible:
                        visible = (rotateMat.xformPoint(Vec2(bounds[0][0], bounds[0][2])) + posOnMiniMap - self.mapCenterOnScreen).lengthSquared() < self.mapRaduiusSquared
                    if visible:
                        visible = (rotateMat.xformPoint(Vec2(bounds[0][0], bounds[1][2])) + posOnMiniMap - self.mapCenterOnScreen).lengthSquared() < self.mapRaduiusSquared
                    if visible:
                        visible = (rotateMat.xformPoint(Vec2(bounds[1][0], bounds[0][2])) + posOnMiniMap - self.mapCenterOnScreen).lengthSquared() < self.mapRaduiusSquared
                    if visible:
                        visible = (rotateMat.xformPoint(Vec2(bounds[1][0], bounds[1][2])) + posOnMiniMap - self.mapCenterOnScreen).lengthSquared() < self.mapRaduiusSquared
                if visible:
                    if curpointNodeIdx >= currentpointsInScene:
                        pointNode = NodePath('')
                        pointNode.reparentTo(pointsNodePath)
                        textureModel.instanceTo(pointNode)
                        currentpointsInScene = currentpointsInScene + 1
                    else:
                        pointNode = pointsNodePath.getChild(curpointNodeIdx)
                    pointNode.setPos(Vec3(posOnMiniMap[0], 0, posOnMiniMap[1]))
                    pointNode.setR(heading)
                    pointNode.setColor(points[pointIdx][2])
                    curpointNodeIdx = curpointNodeIdx + 1
                pointIdx = pointIdx + 1

            while curpointNodeIdx < currentpointsInScene:
                pointNode = pointsNodePath.getChild(curpointNodeIdx)
                pointNode.removeNode()
                currentpointsInScene = currentpointsInScene - 1

        return

    def tick(self, dt):
        ownPlayer = getOwnPlayer()
        if ownPlayer:
            self.playerPointNode.setR(ownPlayer.getH())
            self.updateTextureMatrix()
            camerasToDraw = []
            if self.cameras:
                for elem in zip(self.cameras, self.cameraPositions):
                    camModel = elem[0].getModel()
                    if camModel and not camModel.isEmpty() and elem[0].isActive():
                        heading = 0
                        if self.cameraPointHeading:
                            heading = elem[0].getH() + camModel.getH()
                        camerasToDraw.append((elem[1][0], heading, elem[0].getTooltipBorderColor()))

            playerPointsToDraw = []
            questorPointsToDraw = []
            questorReturnPointsToDraw = []
            vendorPointsToDraw = []
            pr = PlayerCharacterRegistry.getSingleton()
            npcCategoryMessageHandler = NpcCategoryMessageHandler.getSingleton()
            if pr is not None and npcCategoryMessageHandler is not None:
                for character in list(pr.values()):
                    if character != ownPlayer:
                        playerPos = character.getPos()
                        playerHeading = character.getH()
                        playerColor = self.__getCharacterColor(character)
                        categoryBits = character.getCategoryBits()
                        if not isinstance(categoryBits, Bitfield):
                            categoryBits = Bitfield(categoryBits)
                        (modelType, color) = npcCategoryMessageHandler.computeModelAndColor(categoryBits, 1, 2, 3)
                        if modelType == 1:
                            heading = 0
                            if self.questorPointHeading:
                                heading = playerHeading
                            questorPointsToDraw.append((Vec2(playerPos[0], playerPos[1]), heading, color))
                        elif modelType == 2:
                            heading = 0
                            if self.questorReturnPointHeading:
                                heading = playerHeading
                            questorReturnPointsToDraw.append((Vec2(playerPos[0], playerPos[1]), heading, color))
                        elif modelType == 3:
                            heading = 0
                            if self.vendorPointHeading:
                                heading = playerHeading
                            vendorPointsToDraw.append((Vec2(playerPos[0], playerPos[1]), heading, playerColor))
                        elif self.isInstance and character.isRendered():
                            heading = 0
                            if self.playerPointHeading:
                                heading = playerHeading
                            playerPointsToDraw.append((Vec2(playerPos[0], playerPos[1]), heading, playerColor))

            self.updatePoints(camerasToDraw, self.camerasNodePath, self.cameraPointTexture, self.cameraPointBounds)
            self.updatePoints(playerPointsToDraw, self.playersNodePath, self.playerPointTexture, self.playerPointBounds)
            self.updatePoints(questorPointsToDraw, self.questorsNodePath, self.questorPointTexture, self.questorPointBounds)
            self.updatePoints(questorReturnPointsToDraw, self.questorsReturnNodePath, self.questorReturnPointTexture, self.questorReturnPointBounds)
            self.updatePoints(vendorPointsToDraw, self.vendorsNodePath, self.vendorPointTexture, self.vendorPointBounds)
            self.updatePoints(self.miniGameTriggerPositions, self.blinkingPointsNodePath, self.pointTexture, self.pointBounds)
        return

    def __getCharacterColor(self, character):
        categoryBits = character.getCategoryBits()
        if categoryBits & (NC_OffersQuestValue | NC_QuestCanBeReturnedValue | NC_OffersRepeatableQuestValue | NC_RepeatableQuestCanBeReturnedValue):
            return self.questorPointColor
        elif categoryBits & NC_VendorValue:
            return self.vendorPointColor
        elif categoryBits & NC_TrainerValue:
            return self.trainerPointColor
        elif categoryBits & NC_Guard:
            return self.guardPointColor
        else:
            return self.playerPointColor
        return

    def updateAlarmLevel(self, level):
        alarmLevel = self.getElementByName('alarmLevel')
        if alarmLevel:
            alarmLevel.update(level)
        return

    def newspaperButtonClickHandler(self):
        newspaperLogic = NewspaperLogic.getSingleton()
        if newspaperLogic is not None:
            newspaperLogic.showNewspaperDialog()
        return

    def easyBuyButtonClickHandler(self):
        allowOpen = True
        dialogManager = DialogManager.getSingleton()
        if dialogManager is not None:
            allowOpen = dialogManager.isOpenDialogRequestAllowedForObject(dialogManager.vendorMessageHandler.easyBuyVendor.ID)
        if allowOpen:
            MessageOut(beginEasyBuyMsg)
        return

    def cityMapButtonClickHandler(self):
        messenger.send('showCityMap')
        return

    def dscButtonClickHandler(self):
        MessageOut(getAccountingUrlMsg)
        return

    def groupAlarmLevelNotification(self, level):
        self.updateAlarmLevel(level)
        return

    def currentBreakInTimeLeft(self, timeLeft):
        self.updateCountDown(timeLeft)
        return

    def updateCountDown(self, time):
        clockWidget = self.getElementByName('clock')
        if clockWidget:
            clockWidget.updateCountdown(time)
        return

    def serverTimeSynchronization(self, hours, minutes):
        clockWidget = self.getElementByName('clock')
        if clockWidget:
            clockWidget.synchronizeServerTime(hours, minutes)
        return

    def setWindowLayout(self, data):
        self.windowLayout = data
        return

    def setMapIniFileName(self, data):
        self.mapIniFileName = data
        return

    def setMapGeomFile(self, data):
        self.mapGeom = StaticModel(data)
        (minPoint, maxPoint) = self.mapGeom.getTightBounds()
        self.mapSize = maxPoint - minPoint
        self.mapGeom.reparentTo(globalObjects.getTopRight())
        self.defaultMapTexture = self.mapGeom.findTexture('*')
        return

    def setTrainerPointColor(self, r, g, b, a):
        self.trainerPointColor = Vec4(r, g, b, a)
        return

    def setVendorPointColor(self, r, g, b, a):
        self.vendorPointColor = Vec4(r, g, b, a)
        return

    def setQuestorPointColor(self, r, g, b, a):
        self.questorPointColor = Vec4(r, g, b, a)
        return

    def setGuardPointColor(self, r, g, b, a):
        self.guardPointColor = Vec4(r, g, b, a)
        return

    def setMapGeomFileOffset(self, data):
        self.mapGeomOffset = data
        return

    def setMapZoom(self, data):
        self.mapZoom = data
        return

    def setWayPointColor(self, r, g, b, a):
        self.wayPointColor = Vec4D(r, g, b, a)
        return

    def setWayPointThickness(self, data):
        self.wayPointThickness = data
        return

    def setPlayerPointColor(self, r, g, b, a):
        self.playerPointColor = Vec4(r, g, b, a)
        return

    def setOwnPlayerPointColor(self, r, g, b, a):
        self.ownPlayerPointColor = Vec4(r, g, b, a)
        return

    def setPointTexture(self, data):
        self.pointTexture = TextureModel(data)
        self.pointBounds = self.pointTexture.getTightBounds()
        return

    def setPlayerPointTexture(self, data):
        self.playerPointTexture = TextureModel(data)
        self.playerPointBounds = self.playerPointTexture.getTightBounds()
        return

    def setVendorPointTexture(self, data):
        self.vendorPointTexture = TextureModel(data)
        self.vendorPointBounds = self.vendorPointTexture.getTightBounds()
        return

    def setVendorPointHeading(self, data):
        self.vendorPointHeading = data
        return

    def setQuestorPointTexture(self, data):
        self.questorPointTexture = TextureModel(data)
        self.questorPointBounds = self.questorPointTexture.getTightBounds()
        return

    def setQuestorPointHeading(self, data):
        self.questorPointHeading = data
        return

    def setQuestorReturnPointTexture(self, data):
        self.questorReturnPointTexture = TextureModel(data)
        self.questorReturnPointBounds = self.questorReturnPointTexture.getTightBounds()
        return

    def setQuestorReturnPointHeading(self, data):
        self.questorReturnPointHeading = data
        return

    def setCameraPointTexture(self, data):
        self.cameraPointTexture = TextureModel(data)
        self.cameraPointBounds = self.cameraPointTexture.getTightBounds()
        return

    def setCameraPointHeading(self, data):
        self.cameraPointHeading = data
        return

    def setMapTextureSize(self, data):
        self.mapTextureSize = data
        self.mapImage = PNMImage(int(self.mapTextureSize[0]), int(self.mapTextureSize[1]))
        return

    def loadBlinkingPointsIntervalData(self, data):
        self.blinkingPointsIntervalMaker = SimpleInterval(buildIntervalName(self, 'blinking'), data)
        return

    def loadFlashNewspaperAnimationIntervalData(self, data):
        self.flashNewspaperIntervalMaker = SimpleInterval(buildIntervalName(self, 'flashNewspaper'), data)
        return

    def setCullBias(self, data):
        self.cullBias = data
        return

    def onAccountingUrlMsg(self, question, answer):
        if answer.getID() == rejectedMsg:
            TextOutputDispatcher.writeScript(answer.getData()[1])
        elif answer.getID() == 59:
            try:
                webbrowser.open(answer.getData()[1].value)
            except:
                logging.error('could not open browser window for dsc')

        else:
            logging.error('Got an unexpected answer %r for %r', question.getID(), answer.getID())
        return


# return  # was bare module-level return

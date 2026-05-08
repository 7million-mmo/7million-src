# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\CityMapDialog.pyo
# Compiled at: 2009-12-01 03:22:27
from panda3d.core import Vec3, Vec4, NodePath
from proto.framework.Configurable import Configurable
from proto.framework.TextCatalog import TextCatalog
from proto.framework.Service import Service, handle
from proto.engine.TextureModel import TextureModel
from proto.gui.GuiElement import GuiElement
from client.libs.gui.gamegui.DialogFactory import DialogFactory
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.PlayerCharacterRegistry import getOwnPlayer
from client.libs.network.Handler import Handler
from client.libs.network.Protocol import visitedHubsMsg
import client.libs.globalObjects as globalObjects

class CityMapLogic(Service):

    def __init__(self, messageDispatcher):
        Service.__init__(self, 'CityMap')
        self.activate()
        self.__hasBeenVisited = [False] * 12
        if messageDispatcher:
            messageDispatcher.registerHandler(visitedHubsMsg, Handler(self.__updateVisitedHubsHandler))
        self.cityMapController = None
        return

    def destroy(self):
        self.cityMapController = None
        Service.destroy(self)
        return

    def __updateVisitedHubsHandler(self, *args):
        del self.__hasBeenVisited[:]
        self.__hasBeenVisited.extend(list(args))
        return

    @handle('showCityMap')
    def showCityMapDialog(self):
        playerPointNode = NodePath('')
        model = CityMapModel(self.__hasBeenVisited, playerPointNode)
        self.cityMapController = CityMapController(model, playerPointNode)
        return

    @handle('startLoading')
    def closeCityMapDialog(self):
        if self.cityMapController is not None:
            self.cityMapController.onCloseButtonClicked()
            self.cityMapController = None
        return


class CityMapModel:

    def __init__(self, hasBeenVisited, playerPointNode):
        self.__selection = -1
        self.__hasBeenVisited = hasBeenVisited
        self.__observers = []
        config = CityMapConfig()
        config.setupPlayerNode(playerPointNode)
        self.__hubDescriptions = self.__makeSortedHubDescriptions(config)
        self.__sectionToHubDescription = config.getSectionToHubDescription()
        return

    def __makeSortedHubDescriptions(self, config):
        sortedDescs = sorted(config.getHubDescriptions(), key=lambda desc: desc.hubName)
        return [config.getDescriptionParadiseCity()] + sortedDescs

    def addObserver(self, observer):
        self.__observers.append(observer)
        return

    def isOverviewMap(self):
        return 0 == self.__selection

    def changeHub(self, configSection):
        selection = self.__findSelectionForConfigSection(configSection)
        self.changeSelection(selection)
        return

    def __findSelectionForConfigSection(self, configSection):
        hubDescription = self.__sectionToHubDescription[configSection]
        return self.__hubDescriptions.index(hubDescription)

    def changeSelection(self, selection):
        if selection != self.__selection:
            self.__selection = selection
            self.__notifyObservers()
        return

    def __notifyObservers(self):
        options = self.__options()
        hubDesc = self.__hubDescriptions[self.__selection]
        layout = self.__layout(hubDesc)
        for observer in self.__observers:
            observer.update(layout, hubDesc.topLeft, hubDesc.bottomRight, options, self.__selection)

        return

    def __layout(self, hubDesc):
        if self.__isUnvisitedHubMap(hubDesc):
            return hubDesc.unknownLayout
        else:
            return hubDesc.exploredLayout
        return

    def __isUnvisitedHubMap(self, hubDesc):
        return self.__selection > 0 and not self.__hasBeenVisited[hubDesc.messageIndex]

    def __options(self):
        return [each for each in self.__hubDescriptions]


class CityMapController:

    def __init__(self, model, playerPointNode):
        self.__model = model
        self.__view = None
        self.__playerPointNode = playerPointNode
        self.__model.addObserver(self)
        self.__model.changeSelection(0)
        return

    def update(self, layout, topLeft, bottomRight, options, selection):
        if layout:
            if self.__view:
                self.__view.unshadeAndDestroy()
            self.__playerPointNode.detachNode()
            self.__view = CityMapView(self, layout, options, selection, self.__playerPointNode, topLeft, bottomRight)
        return

    def onSelectionChanged(self, selection):
        self.__model.changeSelection(selection)
        return

    def onCloseButtonClicked(self):
        if self.__view is not None:
            self.__view.unshadeAndDestroy()
            self.__view = None
        if self.__playerPointNode is not None:
            self.__playerPointNode.removeNode()
            self.__playerPointNode = None
        self.__model = None
        return

    def onHubAreaLeftClick(self, configSection):
        if self.__model.isOverviewMap():
            self.__model.changeHub(configSection)
        return

    def onHubAreaRightClick(self):
        if not self.__model.isOverviewMap():
            self.__model.changeSelection(0)
        return


class CityMapView(GuiBuilder):

    def __init__(self, controller, layout, options, selection, playerPointNode, topLeft, bottomRight):
        GuiBuilder.__init__(self)
        self.__controller = controller
        self.__topLeft = topLeft
        self.__bottomRight = bottomRight
        self.__shadeWindow()
        self.buildGuiElements(layout)
        self.__moveToFront()
        self.__setOptionsForHubSelector(options, selection)
        self.__drawPlayerPoint(playerPointNode, getOwnPlayer())
        GuiElement.setTooltipShowMask(8)
        return

    def destroy(self):
        GuiBuilder.destroy(self)
        GuiElement.setTooltipShowMask(-1)
        return

    def __shadeWindow(self):
        df = DialogFactory.getSingleton()
        if df:
            df.shadeWindow()
        return

    def __setOptionsForHubSelector(self, options, selection):
        hubSelector = self.getElementByName('hubSelector')
        if hubSelector:
            hubSelector.setOptions(options, selectIndex=selection)
        return

    def __moveToFront(self):
        for root in self.getRootElements():
            if root:
                root.setBin('gui-popup', 0)

        return

    def __drawPlayerPoint(self, playerPointNode, ownPlayer):
        if not self.__canShowPlayerForCitymap():
            return
        mapFrame = self.getElementByName('mapFrame')
        if ownPlayer and mapFrame:
            playerPos = self.__screenPosOfPlayer(ownPlayer)
            if self.__isOnScreen(playerPos):
                worldDiag = self.__bottomRight - self.__topLeft
                if worldDiag[0] and worldDiag[2]:
                    mapOffset = self.__mapOffset(mapFrame, worldDiag, playerPos)
                    playerPointNode.reparentTo(mapFrame)
                    playerPointNode.setPos(mapOffset)
                    playerPointNode.setR(ownPlayer.getH())
        return

    def __canShowPlayerForCitymap(self):
        if globalObjects.sectorRegistry:
            sector = globalObjects.sectorRegistry.getCurrentSector()
            if hasattr(sector, 'canShowPlayerForCitymap'):
                return sector.canShowPlayerForCitymap()
        return True

    def __screenPosOfPlayer(self, ownPlayer):
        playerPos = ownPlayer.getPos()
        return Vec3(playerPos[0], 0, playerPos[1])

    def __isOnScreen(self, playerPos):
        return self.__isOnScreenCoord(playerPos, 0) and self.__isOnScreenCoord(playerPos, 2)

    def __isOnScreenCoord(self, playerPos, coord):
        return self.__isBetween(playerPos[coord], self.__topLeft[coord], self.__bottomRight[coord])

    def __isBetween(self, x, a, b):
        if a > b:
            ta = a
            a = b
            b = ta
        return x >= a and x <= b

    def __mapOffset(self, mapFrame, worldDiag, playerPos):
        mapDiag = self.__mapDiag(mapFrame)
        scaleX = mapDiag[0] / worldDiag[0]
        scaleZ = mapDiag[2] / worldDiag[2]
        worldOffset = playerPos - self.__topLeft
        return Vec3(worldOffset[0] * scaleX, 0, worldOffset[2] * scaleZ)

    def __mapDiag(self, mapFrame):
        mapBounds = mapFrame['geom'].getTightBounds()
        return mapBounds[1] - mapBounds[0]

    def unshadeAndDestroy(self):
        self.__unShadeWindow()
        self.destroy()
        return

    def __unShadeWindow(self):
        df = DialogFactory.getSingleton()
        if df:
            df.unShadeWindow()
        return

    def hubSelectorOptionSelectHandler(self, data, element):
        self.__controller.onSelectionChanged(data)
        return

    def closeButtonClickHandler(self):
        self.__controller.onCloseButtonClicked()
        return

    def hubAreaPressHandler(self, configSection, mouseWatcher):
        self.__controller.onHubAreaLeftClick(configSection)
        return

    def hubAreaRightPressHandler(self, unused, mouseWatcher):
        self.__controller.onHubAreaRightClick()
        return


class CityMapConfig(Configurable):

    def __init__(self):
        self.__hubDescriptions = []
        self.__sectionToHubDescription = {}
        self.__layout = None
        self.__hubName = ''
        self.__topLeft = Vec3(0, 0, 0)
        self.__bottomRight = Vec3(0, 0, 0)
        self.__playerPointColor = Vec4(1, 1, 1, 1)
        self.__playerPointTexture = None
        Configurable.__init__(self, 'data/config/dialogs/cityMap.ini')
        self.initialize()
        return

    def getHubDescriptions(self):
        return self.__hubDescriptions

    def getDescriptionParadiseCity(self):
        return HubDescription({'exploredLayout': (self.__layout), 'unknownLayout': (self.__layout), 'topLeft': (self.__topLeft), 'bottomRight': (self.__bottomRight), 'hubName': (self.__hubName)})

    def getSectionToHubDescription(self):
        return self.__sectionToHubDescription

    def setupPlayerNode(self, playerPointNode):
        if self.__playerPointTexture is not None:
            self.__pingAnim.instanceTo(playerPointNode)
            self.__playerPointTexture.instanceTo(playerPointNode)
            playerPointNode.setColor(self.__playerPointColor)
        return

    def loadData(self, section, data):
        hubDescription = HubDescription(data)
        self.__hubDescriptions.append(hubDescription)
        self.__sectionToHubDescription[section] = hubDescription
        return

    def setLayout(self, value):
        self.__layout = value
        return

    def setHubName(self, value):
        self.__hubName = value
        return

    def setTopLeft(self, value):
        self.__topLeft = value
        return

    def setBottomRight(self, value):
        self.__bottomRight = value
        return

    def setPlayerPointColor(self, r, g, b, a):
        self.__playerPointColor = Vec4(r, g, b, a)
        return

    def setPlayerPointTexture(self, data):
        self.__playerPointTexture = TextureModel(data)
        return

    def setPingAnim(self, data):
        self.__pingAnim = TextureModel(data)
        return


class HubDescription(object):

    def __init__(self, dictionary):
        self.exploredLayout = None
        self.unknownLayout = None
        self.topLeft = Vec3(0, 0, 0)
        self.bottomRight = Vec3(0, 0, 0)
        self.hubName = ''
        self.messageIndex = None
        self.__dict__.update(dictionary)
        self.hubName = self.__translateHubName()
        return

    def __translateHubName(self):
        if hasattr(TextCatalog, 'getClienttext'):
            return TextCatalog.getClienttext(self.hubName)
        else:
            return self.hubName
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\CharacterSelectionScreen.pyo
# Compiled at: 2009-12-01 03:22:27
import logging, random
from panda3d.core import Vec3, Vec4, NodePath
from panda3d.core import GeomVertexFormat, GeomVertexData, GeomVertexWriter
from panda3d.core import Geom, GeomLines, GeomNode
import direct.gui.DirectGuiGlobals as DGG
from proto.framework.Configurable import Configurable
from proto.framework.Service import Service, handle
from proto.framework.TextCatalog import TextCatalog
from proto.framework.IndentedFileParser import parse, buildChildLists, ParserNode, copyNodeList
from proto.framework.utilities import utf8Capitalize
from proto.engine.BlobShadow import BlobShadow
from proto.engine.Clothing import ClothingRegistry
from proto.engine.Customizable import Customizable
from client.libs.BackgroundLoaderPriorities import BackgroundLoaderPriorities
from client.libs.SectorRegistry import getSectorNameFromID
from client.libs.gui.dialogs.StartScreen import StartScreen
from client.libs.gui.dialogs.CharacterDeleteDialog import CharacterDeleteDialog
from client.libs.gui.dialogs.BgViewerScreen import BgViewerScreen
from client.libs.gui.dialogs.DownloadScreen import DownloadScreen
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.DuplicateGuiElementsMixin import DuplicateGuiElementsMixin
from client.libs.gui.CreateScrollableListMixin import CreateScrollableListMixin
from client.libs.CustomizableAvatarFactory import CustomizableAvatarFactory
from client.libs.network.Protocol import bodyTypeToString, FT_LAWFORD, FT_CURAM, FT_STIMATO, availableAvatarsMsg
from client.libs.network.ProtocolDatatypes import String
from client.libs.utilities import getCorrectedPath
from client.libs.TutorialLogic import TutorialLogic
import client.libs.globalObjects as globalObjects

class CharacterSelectionInfo:

    def __init__(self, id, skillLevel, name, currentSector, faction, bodytype, hasFinishedTutorial, *args):
        self.id = id
        self.name = name
        if type(name) == String:
            self.name = name.value
        self.name = utf8Capitalize(self.name)
        self.currentSector = currentSector
        self.skillLevel = skillLevel
        self.faction = faction
        self.bodytype = bodytype
        self.hasFinishedTutorial = hasFinishedTutorial
        self.features = args
        return


class CharacterSelectionScreen(StartScreen, DuplicateGuiElementsMixin, CreateScrollableListMixin, Service):

    def __init__(self, configPath, network, loginHandler, exitCallback, successCallback, characterCreateCallback, deleteCallback, characters, cityName, bgViewerScreen, maxUserLevelCallback=None, **_unused):
        self.network = network
        self.loginHandler = loginHandler
        self.exitCallback = exitCallback
        self.successCallback = successCallback
        self.characterCreateCallback = characterCreateCallback
        self.deleteCallback = deleteCallback
        self.cityName = cityName
        self.setClothesIni(None)
        self.loadFactionDescriptionsData({})
        self.maxCharacters = None
        self.selectionInfo = {}
        self.selectedIndex = None
        self.bgViewerScreen = bgViewerScreen
        self.downloadScreen = None
        self.selectionColors = [((0, 0, 0, 0), (0.86, 0.59, 0.24, 1.0), (1, 1, 1, 1)),
         (
          (1, 0.54, 0.1, 1), (0, 0, 0, 1), (1, 1, 1, 1)),
         (
          (0.1, 0.39, 1, 1), (0.86, 0.59, 0.24, 1), (1, 1, 1, 1))]
        self.setVerticalLineOffset(15)
        self.characters = characters
        Service.__init__(self, 'CharacterSelectionScreen')
        StartScreen.__init__(self, configPath)
        Customizable.textureCache.setLoadAsync(False)
        ClothingRegistry.instantiateSingleton(self.clothesIni)
        self.__avatar = None
        self.avatarRot = 0
        self.lines = None
        self.faction = 0
        self.factionButtons = [
         'lawford', 'curam', 'stimato']
        self.factionName = None
        self.getElementByName('worldName')['text'] = self.cityName
        self.lastSelectedFaction = FT_LAWFORD
        self.updateCharacterListAfterDeletion()
        self.deleteDialog = CharacterDeleteDialog(self.deleteHandler)
        self.activate()
        return

    def buildGuiElements(self, windowLayout):
        self.nodes = buildChildLists(parse(windowLayout, True))
        self.nodes = buildChildLists(self.nodes)
        (templateIdxStart, self.templateNodes) = self.extractTemplate(self.nodes, 'characterSelectionTemplate')
        if self.templateNodes:
            self.templateNodes[0].parent = None
        self.buildGuiElementsFromChildList(self.nodes, {})
        return

    def destroy(self):
        self.templateNodes = None
        self.selectionInfo = {}
        self.__destroyLines()
        if self.bgViewerScreen is not None:
            self.bgViewerScreen.deactivate(self.__avatar)
            self.bgViewerScreen = None
        if self.__avatar is not None:
            self.__avatar.destroy()
            self.__avatar = None
        if self.deleteDialog is not None:
            self.deleteDialog.destroy()
            self.deleteDialog = None
        self.__closeDownloadScreen()
        StartScreen.destroy(self)
        Service.destroy(self)
        self.currentCharacter = None
        self.network = None
        self.loginHandler = None
        self.exitCallback = None
        self.successCallback = None
        self.characterCreateCallback = None
        self.deleteCallback = None
        self.cityName = None
        return

    def __destroyLines(self):
        if self.lines:
            self.lines.removeNode()
            self.lines = None
        return

    def posAvatar(self, faction):
        if self.__avatar:
            self.__avatar.setPos(self.characterPos.get(faction, Vec3(0, 0, 0)))
            self.__avatar.setH(self.characterRot.get(faction, 15.0))
        return

    def selectFaction(self, factionName):
        self.factionName = factionName
        self.bgViewerScreen.switchScene(factionName, self.__avatar)
        self.posAvatar(factionName)
        return

    def __closeDownloadScreen(self):
        if self.downloadScreen is not None:
            self.downloadScreen.destroy()
            self.downloadScreen = None
        return

    def enterCityClickHandler(self):
        if self.currentCharacter is not None:
            self.__wantEnterGame()
        return

    def __wantEnterGame(self):
        backgroundLoader = BackgroundLoaderPriorities.getSingleton()
        if backgroundLoader is not None:
            sectorName = self.__requestDownload()
            if sectorName is not None:
                if not backgroundLoader.fileCompleted(sectorName):
                    self.downloadScreen = DownloadScreen('data/config/dialogs/DownloadScreen.ini', downloadID=sectorName, cancelCallback=self.__closeDownloadScreen)
                    return
            else:
                self.msgBox(TextCatalog.getClienttext('downloadErrorMsg', decodeStringEscape=True), shadeScreen=True)
                return
        self.__doEnterGame()
        return

    @handle('download-completed')
    def __downloadCompleted(self, filename):
        if self.currentCharacter is not None:
            sectorName = getSectorNameFromID(self.currentCharacter.currentSector)
            if sectorName == filename:
                self.__closeDownloadScreen()
                backgroundLoader = BackgroundLoaderPriorities.getSingleton()
                if backgroundLoader is not None:
                    if backgroundLoader.fileCompleted(sectorName):
                        self.__doEnterGame()
        return

    def __doEnterGame(self):
        characterId = self.currentCharacter.id
        characterName = self.currentCharacter.name
        characterFaction = self.currentCharacter.faction
        characterHasFinishedTutorial = self.currentCharacter.hasFinishedTutorial
        (success, result, msgBoxTxt, msgBoxButtons, msgBoxParams) = self.loginHandler.doLoginThroughAvatarSelection(characterId, not characterHasFinishedTutorial)
        if success:
            successCallback = self.successCallback
            self.destroy()
            tutorialLogic = TutorialLogic.getSingleton()
            if tutorialLogic:
                tutorialLogic.setTutorialMode(not characterHasFinishedTutorial, False)
            successCallback(result.getData()[0], characterName, characterFaction)
        elif msgBoxButtons:
            self.msgBoxEx(msgBoxTxt, msgBoxButtons, msgBoxParams, shadeScreen=True)
        else:
            self.msgBox(msgBoxTxt, shadeScreen=True)
        return

    def backButtonClickHandler(self):
        if self.network:
            self.network.disconnect()
        exitCallback = self.exitCallback
        self.destroy()
        exitCallback(logout=True)
        return

    def __getSelectedClothing(self):
        if self.__avatar:
            equipDict = self.__avatar.slotUsage
            for (key, value) in list(equipDict.items()):
                if value == -1:
                    equipDict[key] = 0

        else:
            equipDict = {}
        return (
         equipDict.get('face', 0), equipDict.get('skin', 0), equipDict.get('hair', 0), equipDict.get('beard', 0), equipDict.get('sideburns', 0), equipDict.get('body', 0), equipDict.get('legs', 0), equipDict.get('shoes', 0))

    def updateCharacterList(self):
        CreateScrollableListMixin.createScrollableList(self, 'characterSelectionScrollWindow', 'characterSelectionVGroup')
        return

    def updateCharacterListAfterDeletion(self):
        self.updateCharacterList()
        if self.characters:
            self.characterNameClickHandler(0)
        elif self.__avatar is not None:
            self.__avatar.destroy()
            self.__avatar = None
        self.__selectCharacter(None)
        self.__displayAvatar()
        self.__updateCharacterLabel()
        return

    def createScrollElements(self, scrolledFrameSize):
        self.selectionInfo = {}
        characterList = []
        constants = {'self': self}
        if self.characters:
            for (i, char) in enumerate(self.characters):
                guiBuilder = GuiBuilder()
                copyNodes = copyNodeList(self.templateNodes)
                for node in copyNodes:
                    nodeName = node.args.get('name', None)
                    if nodeName == 'characterName':
                        node.args['text'] = char.name
                    elif nodeName == 'characterInfo':
                        node.args['textParams'] = {'characterFaction': (TextCatalog.getClienttext(self.factionDescriptions.get(self.getFactionID(char.faction) + 'Title', ''))), 'characterLevel': (char.skillLevel)}

                guiBuilder.buildGuiElementsFromChildList(copyNodes, constants)
                characterList.extend(guiBuilder.getRootElements())
                window = guiBuilder.getElementByName('characterSelectionTemplate')
                nameLabel = guiBuilder.getElementByName('characterName')
                descriptionLabel = guiBuilder.getElementByName('characterInfo')
                if window is not None:
                    self.selectionInfo[i] = (
                     window, nameLabel, descriptionLabel)
                    # 'suppressMouse' is a DirectGui INITOPT and cannot be
                    # changed after construction; the layout already sets it
                    # to 0, so we just (re)assert the state here.
                    window.frame['state'] = DGG.NORMAL
                    window.frame.bind(DGG.WITHIN, self.highlightCharacterNameInList, [i, True])
                    window.frame.bind(DGG.WITHOUT, self.highlightCharacterNameInList, [i, False])
                    window.frame.bind(DGG.B1PRESS, self.characterNameClickHandler, [i])

        createCharacterButton = self.getElementByName('createCharacter')
        if createCharacterButton is not None:
            if self.maxCharacters is not None and self.characters is not None and len(self.characters) >= self.maxCharacters:
                createCharacterButton.hide()
            else:
                createCharacterButton.show()
        deleteCharacterButton = self.getElementByName('deleteCharacter')
        if deleteCharacterButton is not None:
            if self.characters is None or len(self.characters) < 1:
                deleteCharacterButton.hide()
            else:
                deleteCharacterButton.show()
        return characterList

    def highlightCharacterNameInList(self, index, flag, *args):
        for (i, (window, label, description)) in self.selectionInfo.items():
            highlightType = 0
            if i == index and flag:
                highlightType = 2
            elif i == self.selectedIndex:
                highlightType = 1
            (frameColor, labelColor, descriptionColor) = self.selectionColors[highlightType]
            if window is not None and getattr(window, 'frame', None) is not None:
                window.frame.setColor(frameColor)
            if label is not None:
                label['text_fg'] = labelColor
            if description is not None:
                description['text_fg'] = descriptionColor

        return

    def getFactionID(self, faction):
        return {FT_LAWFORD: 'lawford', FT_CURAM: 'curam', FT_STIMATO: 'stimato'}.get(faction, 'ERROR_FACTION_NOT_FOUND')

    def visuallySelectCharacter(self, nodes, index):
        (templateIdxStart, templateNodes) = self.extractTemplate(nodes, 'characterSelectionTemplate')
        if templateIdxStart >= 0:
            for templateNode in templateNodes:
                node = ParserNode(templateNode)
                if node.args['name'] == 'characterSelectionTemplate':
                    node.args['text_fg'] = Vec4(0, 0, 0, 1)

        return

    def __selectCharacter(self, character):
        self.currentCharacter = character
        if character:
            self.faction = self.currentCharacter.faction
            self.lastSelectedFaction = self.faction
        else:
            self.faction = self.lastSelectedFaction
        self.factionID = self.getFactionID(self.faction)
        self.selectFaction(self.factionID)
        self.__requestDownload()
        return

    def __requestDownload(self):
        sectorName = None
        if self.currentCharacter is not None:
            sectorName = getSectorNameFromID(self.currentCharacter.currentSector)
        backgroundLoader = BackgroundLoaderPriorities.getSingleton()
        if backgroundLoader is not None and sectorName is not None:
            backgroundLoader.startDownloading(self.factionID.capitalize())
            backgroundLoader.startDownloading(sectorName)
        return sectorName

    def __displayAvatar(self):
        if self.__avatar:
            self.bgViewerScreen.deactivateLights(self.__avatar)
            self.__avatar.destroy()
        if self.currentCharacter:
            model = bodyTypeToString.get(int(self.currentCharacter.bodytype), None)
            if model:
                factory = CustomizableAvatarFactory.getSingleton()
                if factory:
                    self.__avatar = CustomizableAvatarFactory.getSingleton().create(model, 'pc')
                    if self.__avatar:
                        self.__avatar.hide()
                        self.__avatar.reparentTo(render)
                        self.posAvatar(self.factionID)
                        self.__avatar.activate()
                        BlobShadow(self.__avatar, 'data/textures/characters/charactershadow.png', scaleX=2.3, scaleY=2.8)
                        self.bgViewerScreen.activateLights(self.__avatar)
                        self.__avatar.dressSet(self.currentCharacter.features, self.dressingCallback)
        return

    def dressingCallback(self, customizeable):
        self.__avatar.show()
        return

    def __updateCharacterLabel(self):
        charNameLabel = self.getElementByName('charNameLabel')
        if charNameLabel:
            if self.currentCharacter:
                charNameLabel['text'] = self.currentCharacter.name
            else:
                charNameLabel['text'] = ''
        return

    def characterNameClickHandler(self, characterIndex, *args):
        self.selectedIndex = characterIndex
        self.highlightCharacterNameInList(0, False)
        self.__selectCharacter(self.characters[characterIndex])
        self.__displayAvatar()
        self.__updateCharacterLabel()
        self.visuallySelectCharacter(self.nodes, characterIndex)
        return

    def createCharacterClickHandler(self):
        self.characterCreateCallback()
        return

    def deleteCharacterClickHandler(self):
        if self.currentCharacter:
            self.deleteDialog.unstash(self.currentCharacter.name)
        return

    def deleteHandler(self):
        if self.currentCharacter is not None:
            characterId = self.currentCharacter.id
            (success, result, msgBoxTxt, msgBoxButtons, msgBoxParams) = self.loginHandler.deleteAvatar(characterId)
            if success:
                if result.getID() == availableAvatarsMsg:
                    (chars,) = result.getData()
                    self.characters = [charInfo for charInfo in chars]
                    self.updateCharacterListAfterDeletion()
                    if self.deleteCallback is not None:
                        self.deleteCallback(chars)
            elif msgBoxButtons:
                self.msgBoxEx(msgBoxTxt, msgBoxButtons, msgBoxParams, shadeScreen=True)
            else:
                self.msgBox(msgBoxTxt, shadeScreen=True)
        return

    def setClothesIni(self, configPath):
        self.clothesIni = configPath
        return

    def setVerticalLineOffset(self, data):
        self.verticalLineOffset = data
        return

    def setMaxCharacters(self, maxCharacters):
        self.maxCharacters = maxCharacters
        return

    def setUnselectedCharacterName(self, background, name, description):
        self.selectionColors[0] = (background, name, description)
        return

    def setSelectedCharacterName(self, background, name, description):
        self.selectionColors[1] = (background, name, description)
        return

    def setMouseOverCharacterName(self, background, name, description):
        self.selectionColors[2] = (background, name, description)
        return

    def loadData(self, section, data):
        sectionparts = section.split('_')
        if len(sectionparts) == 3:
            targetDict = getattr(self, sectionparts[0] + sectionparts[1], None)
            if type(targetDict) == type({}):
                if sectionparts[0] == 'hair':
                    targetDict[sectionparts[2]] = (
                     data.get('hair', []), zip(data.get('beard', []), data.get('sideburns', [])))
                elif sectionparts[0] == 'skin':
                    targetDict[sectionparts[2]] = (
                     data.get('skin', []), data.get('face', []))
            else:
                logging.warning("Section '%s' does not map to a known dictionary", section)
        else:
            logging.warning('Section name can not be split to map to a dictionary name: %s', section)
        return

    def loadFactionDescriptionsData(self, data):
        self.factionDescriptions = data
        return

    def loadCharacterPosData(self, data):
        self.characterPos = data
        return

    def loadCharacterRotData(self, data):
        self.characterRot = data
        return


# return  # was bare module-level return

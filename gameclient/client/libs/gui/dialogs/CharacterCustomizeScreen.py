# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\CharacterCustomizeScreen.pyo
# Compiled at: 2009-12-01 03:22:27
import logging, random, sys
from panda3d.core import Vec3, Vec4, NodePath
from panda3d.core import GeomVertexFormat, GeomVertexData, GeomVertexWriter
from panda3d.core import Geom, GeomLines, GeomNode
import direct.gui.DirectGuiGlobals as DGG
from direct.interval.LerpInterval import LerpHprInterval
from proto.framework.Configurable import Configurable
from proto.framework.Service import Service, handle
from proto.framework.TextCatalog import TextCatalog
from proto.engine.BlobShadow import BlobShadow
from proto.engine.AnimatedModel import AnimatedModel
from proto.engine.CustomizableModel import CustomizableModel
from proto.engine.Clothing import ClothingRegistry
from proto.engine.LightSet import LightSet
from proto.engine.Customizable import Customizable
from proto.gui.Button import Button
from client.libs.BackgroundLoaderPriorities import BackgroundLoaderPriorities
from client.libs.gui.dialogs.StartScreen import StartScreen
from client.libs.gui.dialogs.CanSelectWorld import CanSelectWorld
from client.libs.gui.dialogs.DownloadScreen import DownloadScreen
from client.libs.CustomizableAvatarFactory import CustomizableAvatarFactory
from client.libs.network.Protocol import bodyTypeToString, FT_LAWFORD, FT_CURAM, FT_STIMATO, BT_male_small, BT_male_normal, BT_male_muscular, BT_female_small, BT_female_normal, BT_female_tall
from client.libs.TutorialLogic import TutorialLogic
import client.libs.globalObjects as globalObjects

class CharacterCustomizeScreen(StartScreen, CanSelectWorld, Service):

    def __init__(self, configPath, network, serverListRequestHandler, loginHandler, isLoggedOn, exitCallback, successCallback, bgViewerScreen, showAssignedDialog=False, externallyCreatedCharacterInfo=None):
        self.loginHandler = loginHandler
        self.isLoggedOn = isLoggedOn
        self.network = network
        self.exitCallback = exitCallback
        self.successCallback = successCallback
        self.bgViewerScreen = bgViewerScreen
        self.downloadScreen = None
        self.setClothesIni(None)
        self.setFemaleModels([])
        self.setMaleModels([])
        self.loadMaleData({})
        self.loadFemaleData({})
        self.loadFactionDescriptionsData({})
        self.models = []
        self.modelPointer = 0
        self.hairMale = {}
        self.hairFemale = {}
        self.skinMale = {}
        self.skinFemale = {}
        self.setRotateDuration(2.0)
        self.setVerticalLineOffset(15)
        self.characterPos = {}
        self.characterRot = {}
        Service.__init__(self, 'CharacterCustomizeScreen')
        StartScreen.__init__(self, configPath)
        ClothingRegistry.instantiateSingleton(self.clothesIni)
        Customizable.textureCache.setLoadAsync(False)
        self.__avatar = None
        self.avatarRot = 0
        self.characterCustomized = False
        self.lines = None
        self.faction = 0
        self.bodyItems = []
        self.legsItems = []
        self.shoesItems = []
        self.bodyPointer = 0
        self.legsPointer = 0
        self.shoesPointer = 0
        self.skinColors = []
        self.skinItems = []
        self.faceItems = []
        self.skinColorPointer = 0
        self.skinPointer = 0
        self.facePointer = 0
        self.hairColors = []
        self.hairItems = []
        self.facialHairItems = []
        self.hairColorPointer = 0
        self.hairPointer = 0
        self.facialHairPointer = 0
        self.factionButtons = [
         'lawford', 'curam', 'stimato']
        self.genderButtons = ['female', 'male']
        self.maleButtons = ['maleSmall', 'maleNormal', 'maleTall']
        self.femaleButtons = ['femaleSmall', 'femaleNormal', 'femaleTall']
        self.genderDict = {}
        self.genderSkinDict = {}
        self.genderHairDict = {}
        self.factionName = None
        self.promoCode = ''
        self.givenItem = 0
        self.givenMoney = 0
        self.__setInfoFromExternallyCreatedCharacter(externallyCreatedCharacterInfo)
        if externallyCreatedCharacterInfo is None or externallyCreatedCharacterInfo is not None and not externallyCreatedCharacterInfo.hasCharacterInfo():
            factionFunctions = [self.lawfordClickHandler, self.curamClickHandler, self.stimatoClickHandler]
            genderFunctions = [self.setMale, self.setFemale]
            for functionList in [factionFunctions, genderFunctions]:
                function = functionList[self.randomIndexOfList(functionList)]
                function()

            self.randomDress()
        turnLeft = self.getElementByName('turnLeft')
        turnRight = self.getElementByName('turnRight')
        if turnLeft:
            turnLeft.bind(DGG.B1PRESS, self.turnLeftPressHandler)
            turnLeft.bind(DGG.B1RELEASE, self.turnLeftReleaseHandler)
        if turnRight:
            turnRight.bind(DGG.B1PRESS, self.turnRightPressHandler)
            turnRight.bind(DGG.B1RELEASE, self.turnRightReleaseHandler)
        self.rotateInterval = None
        CanSelectWorld.__init__(self, serverListRequestHandler)
        if showAssignedDialog:
            self.msgBoxEx(TextCatalog.getClienttext('customizeCharacterAssignedTitle', world=self.serverListRequestHandler.getSelectedServer().getName()), [
             'customizeCharacterAssignedChange', 'customizeCharacterAssignedAccept'], [
             self.changeAssignedClickHandler, self.closeMsgBox], shadeScreen=True)
        self.activate()
        self.wantsTutorial = False
        if externallyCreatedCharacterInfo and externallyCreatedCharacterInfo.hasCharacterInfo():
            self.enterGameClickHandler()
        return

    def destroy(self):
        CanSelectWorld.destroy(self)
        self.__destroyInterval()
        self.__destroyLines()
        if self.__avatar is not None:
            self.bgViewerScreen.deactivateLights(self.__avatar)
            self.__avatar.destroy()
            self.__avatar = None
        if self.bgViewerScreen is not None:
            self.bgViewerScreen.deactivate(self.__avatar)
            self.bgViewerScreen = None
        self.__closeDownloadScreen()
        StartScreen.destroy(self)
        Service.destroy(self)
        self.exitCallback = None
        self.successCallback = None
        self.loginHandler = None
        self.network = None
        return

    def __setInfoFromExternallyCreatedCharacter(self, externallyCreatedCharacterInfo):
        if externallyCreatedCharacterInfo:
            if externallyCreatedCharacterInfo.hasCharacterInfo:
                {FT_LAWFORD: (self.lawfordClickHandler), FT_CURAM: (self.curamClickHandler), 
                   FT_STIMATO: (self.stimatoClickHandler)}[externallyCreatedCharacterInfo.getFaction()]()
                if externallyCreatedCharacterInfo.getBodytype() < 3:
                    self.setMale()
                else:
                    self.setFemale()
                {BT_male_small: (self.maleSmallClickHandler), BT_male_normal: (self.maleNormalClickHandler), 
                   BT_male_muscular: (self.maleTallClickHandler), 
                   BT_female_small: (self.femaleSmallClickHandler), 
                   BT_female_normal: (self.femaleNormalClickHandler), 
                   BT_female_tall: (self.femaleTallClickHandler)}[externallyCreatedCharacterInfo.getBodytype()]()
                self.bodyPointer = externallyCreatedCharacterInfo.getShirt()
                self.legsPointer = externallyCreatedCharacterInfo.getLegs()
                self.shoesPointer = externallyCreatedCharacterInfo.getShoes()
                self.skinPointer = 0
                self.facePointer = externallyCreatedCharacterInfo.getFace()
                self.hairPointer = externallyCreatedCharacterInfo.getHair()
                self.facialHairPointer = externallyCreatedCharacterInfo.getFacialHair()
                self.skinColorPointer = externallyCreatedCharacterInfo.getSkinColor()
                self.reapplySkin()
                self.reapplyHair()
                characterNameElement = self.getElementByName('characterName')
                if characterNameElement:
                    characterNameElement.set(externallyCreatedCharacterInfo.getName())
            if externallyCreatedCharacterInfo.hasPromoCode():
                self.promoCode = externallyCreatedCharacterInfo.getPromoCode()
            if externallyCreatedCharacterInfo.hasItem():
                self.givenItem = externallyCreatedCharacterInfo.getItem()
            if externallyCreatedCharacterInfo.hasMoney():
                self.givenMoney = externallyCreatedCharacterInfo.getMoney()
        return

    def __closeDownloadScreen(self):
        if self.downloadScreen is not None:
            self.downloadScreen.destroy()
            self.downloadScreen = None
        return

    def showHideReparentElements(self, show, hide, reparent):
        for elementName in show:
            element = self.getElementByName(elementName)
            if element:
                element.show()

        for elementName in hide:
            element = self.getElementByName(elementName)
            if element:
                element.hide()

        for elementName in reparent:
            element = self.getElementByName(elementName)
            if element:
                element.reparentTo(globalObjects.getTopRight())

        return

    def hide(self):
        StartScreen.hide(self)
        self.bgViewerScreen.hide()
        return

    def show(self):
        StartScreen.show(self)
        self.bgViewerScreen.show()
        return

    def selectSubLists(self, dict, colorlist, colorpointer):
        firstlist = []
        secondlist = []
        if len(colorlist) > colorpointer:
            listTuple = dict.get(colorlist[colorpointer], [])
            if len(listTuple) == 2:
                firstlist = self.createClothTupleListFromIdList(listTuple[0])
                secondlist = self.createClothTupleListFromIdList(listTuple[1])
        return (
         firstlist, secondlist)

    def createClothTupleListFromIdList(self, sourceList):
        targetList = []
        cr = ClothingRegistry.getSingleton()
        if cr is not None:
            for itemTuple in sourceList:
                if type(itemTuple) != type(tuple()):
                    itemTuple = (
                     itemTuple,)
                targetList.append(tuple([item for item in itemTuple]))

        else:
            logging.error('ClothingRegistry not instantiated yet')
        return targetList

    def selectButton(self, buttonGroup, buttonToSelect):
        for button in buttonGroup:
            element = self.getElementByName(button)
            if element:
                element.select(buttonToSelect == button)

        return

    def disableElements(self):
        disList = StartScreen.disableElements(self)
        return disList

    def randomIndexOfList(self, elementList):
        return random.randint(0, max(0, len(elementList) - 1))

    def initialDress(self, itemList, pointer):
        if pointer >= len(itemList):
            pointer = 0
        item = None
        if len(itemList) > pointer:
            item = itemList[pointer]
        return (
         pointer, item)

    def addToIndex(self, itemList, index, offset):
        if len(itemList) > 0:
            newindex = (index + offset) % len(itemList)
        else:
            newindex = index
        return newindex

    def __destroyInterval(self):
        if self.rotateInterval:
            heading = self.__avatar.getH()
            self.rotateInterval.finish()
            self.rotateInterval = None
            self.__avatar.setH(heading)
        return

    def __destroyLines(self):
        if self.lines:
            self.lines.removeNode()
            self.lines = None
        return

    def createAvatar(self, pointer):
        model = None
        if len(self.models) > pointer:
            self.modelPointer = pointer
            model = bodyTypeToString.get(self.models[self.modelPointer], None)
        else:
            self.modelPointer = 0
        if model:
            factory = CustomizableAvatarFactory.getSingleton()
            if factory:
                if self.__avatar is not None:
                    self.bgViewerScreen.deactivateLights(self.__avatar)
                    self.__avatar.destroy()
                self.__avatar = CustomizableAvatarFactory.getSingleton().create(model, 'pc')
                if self.__avatar:
                    self.__avatar.reparentTo(render)
                    self.posAvatar(self.factionName)
                    self.__avatar.activate()
                    BlobShadow(self.__avatar, 'data/textures/characters/charactershadow.png', scaleX=2.3, scaleY=2.8)
                    self.bgViewerScreen.activateLights(self.__avatar)
        return

    def setMale(self):
        self.showHideReparentElements(['maleGroup', 'facialHairScroller'], ['femaleGroup'], ['customizeGroup'])
        self.selectButton(self.genderButtons, 'male')
        self.genderDict = self.maleData
        self.genderSkinDict = self.skinMale
        self.genderHairDict = self.hairMale
        self.models = self.maleModels
        self.createAvatar(self.modelPointer)
        self.fillClothLists()
        return

    def setFemale(self):
        self.showHideReparentElements(['femaleGroup'], ['maleGroup', 'facialHairScroller'], ['customizeGroup'])
        self.selectButton(self.genderButtons, 'female')
        self.genderDict = self.femaleData
        self.genderSkinDict = self.skinFemale
        self.genderHairDict = self.hairFemale
        self.models = self.femaleModels
        self.createAvatar(self.modelPointer)
        self.fillClothLists()
        return

    def fillClothLists(self):
        self.bodyItems = []
        self.legsItems = []
        self.shoesItems = []
        cr = ClothingRegistry.getSingleton()
        if cr is not None:
            for cloth in [item for item in self.genderDict.get(self.factionName, [])]:
                if cloth:
                    # ``maleData``/``femaleData`` may contain raw resource IDs
                    # (ints) instead of pre-resolved Clothing objects. Look them
                    # up in the registry on the fly.
                    if isinstance(cloth, int):
                        cloth = cr.get(cloth)
                        if cloth is None:
                            continue
                    for (clothItemList, slotname) in [(self.bodyItems, 'body'), (self.legsItems, 'legs'), (self.shoesItems, 'shoes')]:
                        if cloth.slot == slotname:
                            clothItemList.append((cloth,))

        else:
            logging.error('ClothingRegistry not yet instantiated')
        (self.skinColors, self.skinColorPointer) = self.fillColorList(self.genderSkinDict, self.skinColorPointer)
        self.selectSkinLists()
        (self.hairColors, self.hairColorPointer) = self.fillColorList(self.genderHairDict, self.hairColorPointer)
        self.selectHairLists()
        self.completeInitialDress()
        return

    def fillColorList(self, genderDict, colorPointer):
        colorList = []
        for (skinColor, listTuple) in genderDict.items():
            colorList.append(skinColor)

        if colorPointer >= len(colorList):
            colorPointer = 0
        colorList.sort()
        return (colorList, colorPointer)

    def selectSkinLists(self):
        (self.skinItems, self.faceItems) = self.selectSubLists(self.genderSkinDict, self.skinColors, self.skinColorPointer)
        return

    def selectHairLists(self):
        (self.hairItems, self.facialHairItems) = self.selectSubLists(self.genderHairDict, self.hairColors, self.hairColorPointer)
        return

    def reapplySkin(self):
        self.selectSkinLists()
        self.completeInitialDress()
        return

    def reapplyHair(self):
        self.selectHairLists()
        self.completeInitialDress()
        return

    def completeInitialDress(self):
        (self.bodyPointer, bodyItem) = self.initialDress(self.bodyItems, self.bodyPointer)
        (self.legsPointer, legItem) = self.initialDress(self.legsItems, self.legsPointer)
        (self.shoesPointer, shoeItem) = self.initialDress(self.shoesItems, self.shoesPointer)
        (self.skinPointer, skinItem) = self.initialDress(self.skinItems, self.skinPointer)
        (self.facePointer, faceItem) = self.initialDress(self.faceItems, self.facePointer)
        (self.hairPointer, hairItem) = self.initialDress(self.hairItems, self.hairPointer)
        (self.facialHairPointer, facialHairItem) = self.initialDress(self.facialHairItems, self.facialHairPointer)
        self.dressAvatar([bodyItem, legItem, shoeItem, skinItem, faceItem, hairItem, facialHairItem])
        return

    def __showAvatar(self, *args):
        self.__avatar.show()
        self.characterCustomized = True
        return

    def randomDress(self):
        modelFunctions = [self.maleSmallClickHandler, self.maleNormalClickHandler, self.maleTallClickHandler, self.femaleSmallClickHandler, self.femaleNormalClickHandler, self.femaleTallClickHandler]
        modelFunction = modelFunctions[self.randomIndexOfList(modelFunctions)]
        modelFunction()
        self.skinColorPointer = self.randomIndexOfList(self.skinColors)
        self.reapplySkin()
        self.hairColorPointer = self.randomIndexOfList(self.hairColors)
        self.reapplyHair()
        self.bodyPointer = self.randomIndexOfList(self.bodyItems)
        self.legsPointer = self.randomIndexOfList(self.legsItems)
        self.shoesPointer = self.randomIndexOfList(self.shoesItems)
        self.skinPointer = self.randomIndexOfList(self.skinItems)
        self.facePointer = self.randomIndexOfList(self.faceItems)
        self.hairPointer = self.randomIndexOfList(self.hairItems)
        self.facialHairPointer = self.randomIndexOfList(self.facialHairItems)
        self.completeInitialDress()
        return

    def dressAvatar(self, itemList):
        linearList = []
        for itemTuple in itemList:
            if itemTuple:
                for item in itemTuple:
                    linearList.append(item)

        theDressSet = [item for item in linearList if item is not None]
        if self.__avatar is not None:
            self.characterCustomized = False
            self.__avatar.dressSet(theDressSet, self.__showAvatar, exchangeClothings=True)
        return

    def posAvatar(self, faction):
        if self.__avatar:
            self.__avatar.setPos(self.characterPos.get(faction, Vec3(0, 0, 0)))
            self.__avatar.setH(self.characterRot.get(faction, 15.0))
        return

    def selectFaction(self, factionName):
        backgroundLoader = BackgroundLoaderPriorities.getSingleton()
        if backgroundLoader is not None:
            backgroundLoader.startDownloading(factionName.capitalize())
        self.factionName = factionName
        self.fillClothLists()
        self.selectButton(self.factionButtons, factionName)
        self.drawFactionLogoLines(factionName)
        self.bgViewerScreen.switchScene(factionName, self.__avatar)
        self.posAvatar(factionName)
        factionTitleLabel = self.getElementByName('factionTitel')
        if factionTitleLabel:
            factionTitleLabel['text'] = TextCatalog.getClienttext(self.factionDescriptions.get(factionName + 'Title', ''))
            factionTitleLabel.resetFrameSize()
        factionDescLabel = self.getElementByName('factionDescription')
        if factionDescLabel:
            factionDescLabel['text'] = TextCatalog.getClienttext(self.factionDescriptions.get(factionName + 'Desc', ''))
            factionDescLabel.resetFrameSize()
        descriptionGroup = self.getElementByName('descriptionGroup')
        if descriptionGroup:
            descriptionGroup.reparentTo(globalObjects.getTopLeft())
        return

    def dressNext(self, itemList, index, offset):
        index = self.addToIndex(itemList, index, offset)
        return index

    def drawFactionLogoLines(self, buttonName):
        self.__destroyLines()
        button = self.getElementByName(buttonName)
        window = self.getElementByName('descriptionWindow')
        if button and window:
            buttonCenter = button.getPos() + button.getDimensions() / 2
            windowConnectionPoint = window.frame.getPos() + Vec3(self.verticalLineOffset, 0, 0)
            cornerPoint = Vec3(windowConnectionPoint[0], 0, buttonCenter[2])
            format = GeomVertexFormat.getV3cp()
            vdata = GeomVertexData('lines', format, Geom.UHStatic)
            vwriter = GeomVertexWriter(vdata, 'vertex')
            cwriter = GeomVertexWriter(vdata, 'color')
            lines = GeomLines(Geom.UHStatic)
            color = Vec4(0, 0, 0, 1)
            vwriter.addData3f(buttonCenter)
            cwriter.addData4f(color)
            vwriter.addData3f(cornerPoint)
            cwriter.addData4f(color)
            vwriter.addData3f(windowConnectionPoint)
            cwriter.addData4f(color)
            lines.addVertex(0)
            lines.addVertex(1)
            lines.addVertex(1)
            lines.addVertex(2)
            linesGeom = Geom(vdata)
            linesGeom.addPrimitive(lines)
            linesNode = GeomNode('lines')
            linesNode.addGeom(linesGeom)
            self.lines = NodePath(linesNode)
            parent = self.getElementByName('background')
            if parent:
                self.lines.reparentTo(parent)
        return

    def curamClickHandler(self):
        self.faction = FT_CURAM
        self.selectFaction('curam')
        return

    def lawfordClickHandler(self):
        self.faction = FT_LAWFORD
        self.selectFaction('lawford')
        return

    def stimatoClickHandler(self):
        self.faction = FT_STIMATO
        self.selectFaction('stimato')
        return

    def maleClickHandler(self):
        self.setMale()
        return

    def femaleClickHandler(self):
        self.setFemale()
        return

    def maleSmallClickHandler(self):
        self.selectButton(self.maleButtons, 'maleSmall')
        self.selectButton(self.femaleButtons, 'femaleSmall')
        self.createAvatar(0)
        self.completeInitialDress()
        return

    def maleNormalClickHandler(self):
        self.selectButton(self.maleButtons, 'maleNormal')
        self.selectButton(self.femaleButtons, 'femaleNormal')
        self.createAvatar(1)
        self.completeInitialDress()
        return

    def maleTallClickHandler(self):
        self.selectButton(self.maleButtons, 'maleTall')
        self.selectButton(self.femaleButtons, 'femaleTall')
        self.createAvatar(2)
        self.completeInitialDress()
        return

    def femaleSmallClickHandler(self):
        self.selectButton(self.maleButtons, 'maleSmall')
        self.selectButton(self.femaleButtons, 'femaleSmall')
        self.createAvatar(0)
        self.completeInitialDress()
        return

    def femaleNormalClickHandler(self):
        self.selectButton(self.maleButtons, 'maleNormal')
        self.selectButton(self.femaleButtons, 'femaleNormal')
        self.createAvatar(1)
        self.completeInitialDress()
        return

    def femaleTallClickHandler(self):
        self.selectButton(self.maleButtons, 'maleTall')
        self.selectButton(self.femaleButtons, 'femaleTall')
        self.createAvatar(2)
        self.completeInitialDress()
        return

    def leftBodyClickHandler(self):
        self.bodyPointer = self.dressNext(self.bodyItems, self.bodyPointer, -1)
        self.completeInitialDress()
        return

    def rightBodyClickHandler(self):
        self.bodyPointer = self.dressNext(self.bodyItems, self.bodyPointer, 1)
        self.completeInitialDress()
        return

    def leftLegsClickHandler(self):
        self.legsPointer = self.dressNext(self.legsItems, self.legsPointer, -1)
        self.completeInitialDress()
        return

    def rightLegsClickHandler(self):
        self.legsPointer = self.dressNext(self.legsItems, self.legsPointer, 1)
        self.completeInitialDress()
        return

    def leftShoesClickHandler(self):
        self.shoesPointer = self.dressNext(self.shoesItems, self.shoesPointer, -1)
        self.completeInitialDress()
        return

    def rightShoesClickHandler(self):
        self.shoesPointer = self.dressNext(self.shoesItems, self.shoesPointer, 1)
        self.completeInitialDress()
        return

    def randomClickHandler(self):
        self.randomDress()
        return

    def leftSkinColorClickHandler(self):
        self.skinColorPointer = self.addToIndex(self.skinColors, self.skinColorPointer, -1)
        self.reapplySkin()
        return

    def rightSkinColorClickHandler(self):
        self.skinColorPointer = self.addToIndex(self.skinColors, self.skinColorPointer, 1)
        self.reapplySkin()
        return

    def leftFaceClickHandler(self):
        self.facePointer = self.dressNext(self.faceItems, self.facePointer, -1)
        self.completeInitialDress()
        return

    def rightFaceClickHandler(self):
        self.facePointer = self.dressNext(self.faceItems, self.facePointer, 1)
        self.completeInitialDress()
        return

    def leftHairColorClickHandler(self):
        self.hairColorPointer = self.addToIndex(self.hairColors, self.hairColorPointer, -1)
        self.reapplyHair()
        return

    def rightHairColorClickHandler(self):
        self.hairColorPointer = self.addToIndex(self.hairColors, self.hairColorPointer, 1)
        self.reapplyHair()
        return

    def leftHairClickHandler(self):
        self.hairPointer = self.dressNext(self.hairItems, self.hairPointer, -1)
        self.completeInitialDress()
        return

    def rightHairClickHandler(self):
        self.hairPointer = self.dressNext(self.hairItems, self.hairPointer, 1)
        self.completeInitialDress()
        return

    def leftFacialHairClickHandler(self):
        self.facialHairPointer = self.dressNext(self.facialHairItems, self.facialHairPointer, -1)
        self.completeInitialDress()
        return

    def rightFacialHairClickHandler(self):
        self.facialHairPointer = self.dressNext(self.facialHairItems, self.facialHairPointer, 1)
        self.completeInitialDress()
        return

    def turnLeftPressHandler(self, mouseWatcher):
        self.__destroyInterval()
        self.rotateInterval = LerpHprInterval(self.__avatar, self.rotateDuration, Vec3(self.__avatar.getH() - 360, 0, 0))
        self.rotateInterval.loop()
        return

    def turnLeftReleaseHandler(self, mouseWatcher):
        self.__destroyInterval()
        return

    def turnRightPressHandler(self, mouseWatcher):
        self.__destroyInterval()
        self.rotateInterval = LerpHprInterval(self.__avatar, self.rotateDuration, Vec3(self.__avatar.getH() + 360, 0, 0))
        self.rotateInterval.loop()
        return

    def turnRightReleaseHandler(self, mouseWatcher):
        self.__destroyInterval()
        return

    def characterNameEnteredHandler(self, input):
        self.enterGameClickHandler()
        return

    def __getCharacterName(self, looseFocus=False):
        characterName = None
        characterNameElement = self.getElementByName('characterName')
        if characterNameElement:
            characterName = characterNameElement.get()
            if looseFocus and characterNameElement.hasFocus():
                characterNameElement['focus'] = False
        return characterName

    def enterGameClickHandler(self):
        characterName = self.__getCharacterName(looseFocus=True)
        if len(self.models) > self.modelPointer:
            if characterName:
                characterName = characterName.title()
                characterName = characterName.encode('utf-8')
                if self.isLoggedOn:
                    self.msgBoxEx(TextCatalog.getClienttext('playTutorial'), ['buttonNo', 'buttonYes'], [self.__wantsToPlayTutorialResult, self.__wantsToPlayTutorialResult], shadeScreen=True)
                else:
                    self.__wantEnterGame()
            else:
                self.msgBox(TextCatalog.getClienttext('customizeCharacterErrorNoName'))
        else:
            self.msgBox(TextCatalog.getClienttext('customizeCharacterErrorNoModel'))
        return

    def __wantsToPlayTutorialResult(self, index):
        self.wantsTutorial = bool(index)
        self.__wantEnterGame()
        return

    def __wantEnterGame(self):
        backgroundLoader = BackgroundLoaderPriorities.getSingleton()
        if backgroundLoader is not None:
            factionName = self.factionName.capitalize()
            if not backgroundLoader.fileCompleted(factionName):
                backgroundLoader.startDownloading(factionName)
                self.downloadScreen = DownloadScreen('data/config/dialogs/DownloadScreen.ini', downloadID=factionName, cancelCallback=self.__closeDownloadScreen)
                return
        self.__doEnterGame()
        return

    @handle('download-completed')
    def __downloadCompleted(self, filename):
        factionName = self.factionName.capitalize()
        if filename == factionName and self.downloadScreen is not None:
            self.__closeDownloadScreen()
            self.__doEnterGame()
        return

    def __doEnterGame(self):
        characterName = self.__getCharacterName()
        self.__sendCharacterCreationMessage(characterName)
        return

    def backButtonClickHandler(self):
        exitCallback = self.exitCallback
        self.destroy()
        if exitCallback is not None:
            exitCallback()
        return

    def closeMsgBox(self, buttonId):
        StartScreen.closeMsgBox(self, buttonId)
        self.getElementByName('characterName')['focus'] = 1
        return

    def __sendCharacterCreationMessage(self, characterName):
        (face, skin, hair, beard, sideburns, shirt, legs, shoes) = self.__getSelectedClothing()
        if self.isLoggedOn:
            (success, result, msgBoxTxt, msgBoxButtons, msgBoxParams) = self.loginHandler.createNewCharacter(self.wantsTutorial, characterName, self.faction, self.models[self.modelPointer], face, skin, hair, beard, sideburns, shirt, legs, shoes)
        else:
            (success, result, msgBoxTxt, msgBoxButtons, msgBoxParams) = self.loginHandler.dofirstTimeLogin(characterName, self.faction, self.models[self.modelPointer], face, skin, hair, beard, sideburns, shirt, legs, shoes, self.promoCode, self.givenItem, self.givenMoney)
        if success:
            successcallback = self.successCallback
            self.destroy()
            wantsTutorial = self.wantsTutorial or not self.isLoggedOn
            tutorialLogic = TutorialLogic.getSingleton()
            if tutorialLogic:
                tutorialLogic.setTutorialMode(wantsTutorial, False)
            if successcallback is not None:
                successcallback(result.getData()[0], characterName, self.faction)
        else:
            (reconnectSuccess, reconnectResult, reconnectMsgBoxTxt, reconnectMsgBoxButtons, reconnectMsgBoxParams) = self.loginHandler.reconnect()
            if reconnectSuccess:
                if msgBoxButtons:
                    self.msgBoxEx(msgBoxTxt, msgBoxButtons, msgBoxParams, shadeScreen=True)
                else:
                    self.msgBox(msgBoxTxt, shadeScreen=True)
            elif reconnectMsgBoxButtons:
                self.msgBoxEx(reconnectMsgBoxTxt, reconnectMsgBoxButtons, reconnectMsgBoxParams, shadeScreen=True)
            else:
                self.msgBox(reconnectMsgBoxTxt, shadeScreen=True)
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

    def changeAssignedClickHandler(self, buttonId):
        self.closeMsgBox(buttonId)
        self.changeWorldClickHandler()
        return

    def setClothesIni(self, configPath):
        self.clothesIni = configPath
        return

    def setFemaleModels(self, modelNames):
        self.femaleModels = modelNames
        return

    def setMaleModels(self, modelNames):
        self.maleModels = modelNames
        return

    def setRotateDuration(self, data):
        self.rotateDuration = data
        return

    def setVerticalLineOffset(self, data):
        self.verticalLineOffset = data
        return

    def loadMaleData(self, data):
        self.maleData = data
        return

    def loadFemaleData(self, data):
        self.femaleData = data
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


# return  # was bare module-level return

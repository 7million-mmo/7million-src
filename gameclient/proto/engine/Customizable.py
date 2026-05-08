# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\Customizable.pyo
# Compiled at: 2009-12-01 03:22:48
import logging, os, copy
from panda3d.core import TextureAttrib, PNMImage, TransparencyAttrib, Texture
from proto.engine.Clothing import Clothing, ClothingRegistry
from proto.engine.TextureCache import TextureCache
from proto.framework.Configurable import Configurable
from functools import reduce

def assignTextureToGeomNode(geomNode, texture):
    if texture:
        numGeoms = geomNode.getNumGeoms()
        for index in range(numGeoms):
            geom = geomNode.getGeom(index)
            geomState = geomNode.getGeomState(index)
            if geomState.getAttrib(TextureAttrib.getClassType()) != None:
                newState = geomState.removeAttrib(TextureAttrib.getClassType())
            else:
                newState = geomState
            newState = newState.addAttrib(TextureAttrib.make(texture))
            geomNode.setGeomState(index, newState)

    else:
        logging.warning('Tried to assign a None Texture')
    return


def getTextureFromGeomNode(geomNode):
    if geomNode.getNumGeoms() > 0:
        geomState = geomNode.getGeomState(0)
        return geomState.getAttrib(TextureAttrib.getClassType()).getTexture()
    return


class Regions(Configurable):
    pass


class TextureRegion:

    def __init__(self, name, location):
        self.name = name
        self.xPos = location[0]
        self.yPos = location[1]
        self.xSize = location[2] - location[0] + 1
        self.ySize = location[3] - location[1] + 1
        self.layers = {}
        self.dirty = False
        return

    def addLayer(self, blend):
        self.layers[blend.layer] = blend.texture
        self.dirty = True
        return

    def removeLayer(self, blend):
        if blend.layer in self.layers:
            if self.layers[blend.layer] == blend.texture:
                self.layers.pop(blend.layer)
                self.dirty = True
            else:
                logging.error("TextureRegion.removeLayer: layer/texture mismatch when removing layer '%d'. Expected '%s' but got '%s'.", blend.layer, self.layers[blend.layer], blend.texture)
        return


class PerModelTypeInfo:

    def __init__(self, clothingDict={}, slotDict={}):
        self.clothingRegistry = clothingDict
        self.clothingSlots = slotDict
        self.texturesUsedInBlends = set()
        self.texturesUsedInAssignments = set()
        self.geometrySet = set()
        self.geometryUsingInstanceTexture = set()
        self.geometryBeingDisabled = set()
        self.geometryMadeTransparent = set()
        self.geometryBeingEnabled = set()
        self.unreferencedGeometry = set()
        self.regionDict = {}
        return

    def preCacheSets(self, customizable):
        self.geometrySet = set().union(list(customizable.geomDict.keys()))
        self.__preCacheTexturesUsedInAssignments()
        self.__preCacheTexturesUsedInBlends()
        self.geometryUsingInstanceTexture = self.__genericGeomSet('geometryUsingInstanceTexture')
        self.geometryBeingDisabled = self.__genericGeomSet('geometryToDisable')
        self.geometryMadeTransparent = self.__genericGeomSet('geometryToMakeTransparent')
        self.geometryBeingEnabled = self.__genericGeomSet('geometryToEnable')
        self.unreferencedGeometry = self.geometrySet - self.geometryUsingInstanceTexture.union(self.geometryBeingDisabled.union(self.geometryBeingEnabled))
        self.__buildRegions(customizable.regions)
        return

    def __buildRegions(self, regions):
        self.regionDict = {}
        for (name, location) in list(regions.items()):
            if name not in self.regionDict:
                self.regionDict[name] = TextureRegion(name, location)
            else:
                logging.error('Duplicate Region Name: %s', name)

        return

    def __preCacheTexturesUsedInAssignments(self):
        textureSet = set()
        for clothing in list(self.clothingRegistry.values()):
            for (t, g) in clothing.textureAssignments:
                textureSet.add(t)

        self.texturesUsedInAssignments = textureSet
        return

    def __preCacheTexturesUsedInBlends(self):
        textureSet = set()
        for clothing in list(self.clothingRegistry.values()):
            for blend in clothing.textureBlends:
                textureSet.add(blend.texture)

        self.texturesUsedInBlends = textureSet
        return

    def __genericGeomSet(self, propertyName):
        geometrySet = set()
        for clothing in list(self.clothingRegistry.values()):
            geometrySet = geometrySet.union(getattr(clothing, propertyName, ()))

        if not geometrySet.issubset(self.geometrySet):
            logging.error('Clothing definitions reference geometries not available in the model. Missing geometries: %s', str(geometrySet - self.geometrySet))
            geometrySet = geometrySet.intersection(self.geometrySet)
        return geometrySet


class Customizable(Configurable):

    class LoggingFilter(logging.Filter):

        def filter(self, logRecord):
            if logRecord.module.lower() == 'customizable':
                return False
            return True

    textureCache = TextureCache()
    perModelTypeRegistries = {}
    loggingFilter = LoggingFilter()

    def __init__(self, configPath):
        if not hasattr(self, 'baseImage') or self.baseImage is None:
            self.baseImage = PNMImage(512, 256)
            self.baseTexture = Texture()
        self.__initNeededAttribs()
        self.geomDict = {}
        self.__buildGeomDict()
        self.__initModelTypeDictionaries()
        self.regionDict = {}
        self.slotUsage = {}
        self.regionDictionary = {}
        self.__clothingsToWear = None
        self.__orderedDressCallback = None
        self.textureListToLoadCPU = []
        self.textureListToLoadGPU = []
        self.textureListToLoadCPUandGPU = []
        for geomName in self.typeInfo.geometryUsingInstanceTexture:
            geom = self.geomDict[geomName]
            assignTextureToGeomNode(geom.node(), self.baseTexture)

        for geomName in self.typeInfo.geometryMadeTransparent:
            node = self.geomDict[geomName]
            node.setTransparency(TransparencyAttrib.MAlpha)

        return

    def destroy(self):
        self.regionDict = {}
        self.geomDict = {}
        if self.baseImage:
            self.baseImage.clear()
            self.baseImage = None
        self.baseTexture = None
        self.__orderedDressCallback = None
        return

    def loadCustomizableData(self, data):
        self.modelType = data.get('type', '')
        regions = Regions(data.get('regions', ''))
        self.regions = regions.configuration
        return

    def __initNeededAttribs(self):
        if not hasattr(self, 'modelType'):
            logging.warning("Customizable didn't have the modelType set (protbably you're missing the Customizable section in the .ini file) - setting to default type : ''")
            self.modelType = ''
        if not hasattr(self, 'regions'):
            logging.warning("Customizable didn't have the regions set (protbably you're missing the Customizable section in the .ini file) - using empty regions dictionary : {}")
            self.regions = {}
        return

    def __buildGeomDict(self):
        for node in self.findAllMatches('**/+GeomNode'):
            name = node.getName()
            index = name.rfind(':') + 1
            name = name[index:].lower()
            if name not in self.geomDict:
                self.geomDict[name] = node
            else:
                logging.error("Encountered duplicate geometry name (%s) on model '%s'", name, configPath)

        return

    def __initModelTypeDictionaries(self):
        if self.modelType not in Customizable.perModelTypeRegistries:
            clothingDict = {}
            slotDict = {}
            registry = ClothingRegistry.getSingleton()
            if registry is not None:
                for (id, clothing) in list(registry.items()):
                    usableFor = clothing.usableFor
                    if usableFor == () or self.modelType in usableFor:
                        clothingDict[id] = clothing
                        availableInSlot = slotDict.get(clothing.slot, [])
                        if clothing.used == True:
                            availableInSlot.append(clothing)
                        slotDict[clothing.slot] = availableInSlot

            else:
                logging.error('ClothingRegistry not instantiated yet')
            typeInfo = PerModelTypeInfo(clothingDict, slotDict)
            typeInfo.preCacheSets(self)
            Customizable.perModelTypeRegistries[self.modelType] = typeInfo
        self.typeInfo = Customizable.perModelTypeRegistries.get(self.modelType, PerModelTypeInfo())
        return

    def __resetSlots(self):
        self.slotUsage = {}
        for slotname in list(self.typeInfo.clothingSlots.keys()):
            self.slotUsage[slotname] = -1

        return

    def __initBaseModel(self):
        self.regionDict = copy.deepcopy(self.typeInfo.regionDict)
        self.__resetSlots()
        return

    def showBaseModel(self):
        self.__initBaseModel()
        return

    def showFullModel(self):
        for geom in self.typeInfo.geometrySet:
            self.__unstash(geom)

        return

    def __buildLayerAndClothingTuples(self, clothingIDs):
        registry = self.typeInfo.clothingRegistry
        clothings = [
            registry[cid] if not hasattr(cid, 'maxLayer') else cid
            for cid in clothingIDs
            if cid is not None and (hasattr(cid, 'maxLayer') or cid in registry)
        ]
        return [(c.maxLayer, c) for c in clothings]

    def __orderedUndress(self, clothingIDs):
        layersAndClothings = self.__buildLayerAndClothingTuples(clothingIDs)
        for (layer, clothing) in sorted(layersAndClothings, reverse=True):
            self.__undressClothing(clothing)

        self.__bakeTexture()
        return

    def __orderedDress(self, clothingIDs):
        registry = self.typeInfo.clothingRegistry
        # Resolve raw IDs (or already-resolved Clothing instances) to Clothing.
        self.__clothingsToWear = [
            registry[cid] if not hasattr(cid, 'identifier') else cid
            for cid in clothingIDs
            if cid is not None and (hasattr(cid, 'identifier') or cid in registry)
        ]
        clothingsToReplace = {}
        for clothing in self.__clothingsToWear:
            self.__registerClothing(clothing)
            clothingsToReplace.update(clothing.switchItems)

        newClothingIDs = [c.identifier for c in self.__clothingsToWear]
        self.__clothingsToWear = [
            clothing
            for (layer, clothing) in sorted(
                self.__buildLayerAndClothingTuples(newClothingIDs),
                key=lambda lc: lc[0],
            )
        ]
        for clothing in self.__clothingsToWear:
            self.__addClothingBlendLayers(clothing)

        self.__layerForBodyPart = {}
        for clothing in self.__clothingsToWear:
            if clothing.usedBodyParts:
                self.__layerForBodyPart[clothing.usedBodyParts[0]] = clothing.maxLayer

        texturesToLoad = self.__findTexturesToLoad()
        if len(texturesToLoad) > 0:
            self.__asyncLoadTextures(texturesToLoad)
        else:
            self.__orderedDressFinalize()
        return

    def __orderedDressFinalize(self):
        geomToStash = self.typeInfo.unreferencedGeometry.union(self.typeInfo.geometryBeingEnabled)
        geomToUnstash = self.typeInfo.geometrySet - geomToStash
        list(map(self.__stash, geomToStash))
        list(map(self.__unstash, geomToUnstash))
        if self.__clothingsToWear:
            for clothing in self.__clothingsToWear:
                self.__dressClothing(clothing)

            self.__clothingsToWear = None
        else:
            logging.error('Could not finalizes Clothing textures - self.__clothingsToWear empty??')
        self.__bakeTexture()
        if self.__orderedDressCallback is not None:
            self.__orderedDressCallback(self)
            self.__orderedDressCallback = None
        return

    def __findTexturesToLoad(self):
        texturesToLoad = []
        if self.baseImage:
            for region in list(self.regionDict.values()):
                layers = list(region.layers.keys())
                for layer in layers:
                    texture = region.layers[layer]
                    if not Customizable.textureCache.hasImage(texture):
                        texturesToLoad.append(texture)

        for clothing in self.__clothingsToWear:
            for (texture, geometry) in clothing.textureAssignments:
                if not Customizable.textureCache.hasTexture(texture):
                    texturesToLoad.append(texture)

        return list(set(texturesToLoad))

    def __asyncLoadTextures(self, textureListToLoad):
        self.textureListToLoadCPU = []
        self.textureListToLoadGPU = []
        self.textureListToLoadCPUandGPU = []
        for idx in range(len(textureListToLoad)):
            textureName = textureListToLoad[idx]
            if textureName in self.typeInfo.texturesUsedInAssignments:
                if textureName in self.typeInfo.texturesUsedInBlends:
                    self.textureListToLoadCPUandGPU.append(textureName)
                else:
                    self.textureListToLoadGPU.append(textureName)
            elif textureName in self.typeInfo.texturesUsedInBlends:
                self.textureListToLoadCPU.append(textureName)

        list(map(Customizable.textureCache.requestTextureCPUandGPU, self.textureListToLoadCPUandGPU, [self] * len(self.textureListToLoadCPUandGPU)))
        list(map(Customizable.textureCache.requestTextureGPU, self.textureListToLoadGPU, [self] * len(self.textureListToLoadGPU)))
        list(map(Customizable.textureCache.requestTextureCPU, self.textureListToLoadCPU, [self] * len(self.textureListToLoadCPU)))
        return

    def notifyOfNewTexture(self):
        cache = Customizable.textureCache
        cpu_names = self.textureListToLoadCPU + self.textureListToLoadCPUandGPU
        gpu_names = self.textureListToLoadGPU + self.textureListToLoadCPUandGPU
        allTexturesFound = (
            all(cache.hasImage(name)   for name in cpu_names)
            and all(cache.hasTexture(name) for name in gpu_names)
        )
        if allTexturesFound:
            logging.debug('received all async loaded textures, starting to bake texture...')
            self.__orderedDressFinalize()
            return True
        return

    def dummyLoadImage(self, image, imageName, imageLoadedCallback, args):
        loaded = image.read(imageName)
        imageLoadedCallback(loaded, *args)
        return

    def dummyLoadTexture(self, textureName, imageLoadedCallback, args):
        success = False
        texture = None
        try:
            texture = loader.loadTexture(textureName)
            success = True
        except IOError:
            pass

        args.append(texture)
        imageLoadedCallback(success, *args)
        return

    def __stash(self, geomName):
        try:
            geom = self.geomDict[geomName]
            geom.stash()
        except:
            logging.error('Could not stash: %s - name invalid?', geomName)

        return

    def __unstash(self, geomName):
        try:
            geom = self.geomDict[geomName]
            geom.unstash()
        except:
            logging.error('Could not unstash: %s - name invalid?', geomName)

        return

    def __assignTexture(self, geomName, textureName):
        geom = self.geomDict.get(geomName, None)
        texture = self.__getTextureFromCacheOrInsert(textureName)
        if geom and texture:
            assignTextureToGeomNode(geom.node(), texture)
        elif geom is None:
            logging.error("Geometry '%s' not found, while assigning texture", geomName)
        if texture is None:
            logging.error("Texture '%s' not found, while assigning texture", textureName)
        return

    def __addBlendLayer(self, blend):
        if blend.region in self.regionDict:
            self.regionDict[blend.region].addLayer(blend)
        else:
            logging.error('addBlendLayer for unknown region (%s) called', blend.region)
        return

    def __removeBlendLayer(self, blend):
        if blend.region in self.regionDict:
            self.regionDict[blend.region].removeLayer(blend)
        else:
            logging.error('removeBlendLayer for unknown region (%s) called', blend.region)
        return

    def __getFromCacheOrInsert(self, cache, textureFilename):
        if textureFilename not in cache:
            logging.error('__getFromCacheOrInsert was called before all async loaded files were loaded completely')
        return cache.get(textureFilename, None)

    def __getImageFromCacheOrInsert(self, textureFilename):
        return self.__getFromCacheOrInsert(Customizable.textureCache.imageDict, textureFilename)

    def __getTextureFromCacheOrInsert(self, textureFilename):
        return self.__getFromCacheOrInsert(Customizable.textureCache.textureDict, textureFilename)

    def __bakeTexture(self):
        blended = False
        if self.baseImage:
            for region in list(self.regionDict.values()):
                if region.dirty:
                    region.dirty = False
                    layers = list(region.layers.keys())
                    layers.sort()
                    for layer in layers:
                        texture = region.layers[layer]
                        blendImage = self.__getImageFromCacheOrInsert(texture)
                        if blendImage:
                            self.baseImage.blendSubImage(blendImage, region.xPos, region.yPos, 0, 0, region.xSize, region.ySize)
                            blended = True
                        else:
                            logging.error("Couldn't find desired texture for blending: '%s'", texture)

        if blended:
            self.baseTexture.load(self.baseImage)
        return

    def __registerClothing(self, clothing):
        self.slotUsage[clothing.slot] = clothing.identifier
        return

    def __addClothingBlendLayers(self, clothing):
        for blend in clothing.textureBlends:
            self.__addBlendLayer(blend)

        return

    def __dressClothing(self, clothing):
        if not clothing.usedBodyParts or clothing.maxLayer >= self.__layerForBodyPart.get(clothing.usedBodyParts[0], -1):
            for geom in clothing.geometryToEnable:
                self.__unstash(geom)

            for geom in clothing.geometryToDisable:
                self.__stash(geom)

        for (texture, geometry) in clothing.textureAssignments:
            self.__assignTexture(geometry, texture)

        return

    def dress(self, clothingID):
        self.dressSet([clothingID])
        return

    def dressSet(self, clothingIDs, callback=None, exchangeClothings=False):
        def _cid(c):
            if c is None:
                return 0
            # ObjectResourcePair (HeadEquip etc.) → resourceID
            if hasattr(c, 'resourceID'):
                return int(c.resourceID)
            # Clothing instance → its registry key
            if hasattr(c, 'identifier'):
                return int(c.identifier)
            return int(getattr(c, 'value', c))
        clothings = set([_cid(clothingID) for clothingID in clothingIDs if clothingID if _cid(clothingID) in self.typeInfo.clothingRegistry])
        if clothings:
            self.__orderedDressCallback = callback
            # IDs currently occupying the slots that the new clothings target.
            registry = self.typeInfo.clothingRegistry
            currentlyWornInClothingSlots = set(
                self.slotUsage.get(registry[cid].slot)
                for cid in clothings
            )
            if exchangeClothings:
                newSet = clothings
            else:
                newSet = self.getClothingSet().difference(currentlyWornInClothingSlots).union(clothings)
            self.showBaseModel()
            self.__orderedDress(newSet)
        else:
            name = id(self)
            if hasattr(self, '_nodePathToControl'):
                if hasattr(self._nodePathToControl, 'getName'):
                    name = self._nodePathToControl.getName()
            logging.error("Customizeable.dressSet: Called dressSet, but no clothing info available (Character not dressed: '%s'?)", name)
            # Still fire the callback so callers (e.g. CharacterSelectionScreen)
            # that gate ``show()`` on dressing completion don't leave the avatar
            # invisible forever when the requested clothing IDs are all empty
            # or unknown.
            if callback is not None:
                try:
                    callback(self)
                except Exception:
                    logging.exception("dressSet: callback raised after empty-clothing path")
        return

    def __undressClothing(self, clothing):
        self.slotUsage[clothing.slot] = -1
        for geom in clothing.geometryToEnable:
            self.__stash(geom)

        for geom in clothing.geometryToDisable:
            self.__unstash(geom)

        for blend in clothing.textureBlends:
            self.__removeBlendLayer(blend)

        return

    def undress(self, clothingID):
        if clothingID and clothingID in self.typeInfo.clothingRegistry:
            clothing = self.typeInfo.clothingRegistry[clothingID]
            newSet = self.getClothingSet().difference(set([self.slotUsage.get(clothing.slot, None)]))
            self.showBaseModel()
            self.__orderedDress(newSet)
        return

    def getClothingSet(self):
        return set(self.slotUsage.values())

    def setClothingSet(self, clothingSet):
        self.showBaseModel()
        self.__orderedDress(clothingSet)
        return

    def getSlotEntries(self, slotname):
        if slotname in self.typeInfo.clothingSlots:
            clothesInSlot = self.typeInfo.clothingSlots[slotname]
        else:
            logging.warning('Accessing a slot with unknown name: %s', slotname)
            clothesInSlot = []
        return [cloth for cloth in clothesInSlot]


# return  # was bare module-level return

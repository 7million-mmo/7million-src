# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\Clothing.pyo
# Compiled at: 2009-12-01 03:22:48
import logging, re
from proto.framework.cast import cast
from proto.framework.ClassRegistry import ClassRegistry
from proto.framework.Singleton import Singleton
import proto.framework.IndentedFileParser as IndentedFileParser
WORD = '(?P<%s>[A-Za-z_][a-zA-Z_0-9/.]*)'
EQ = '\\s*=\\s*'
DP = '\\s*\\:\\s*'
REGION = 'region'
PALETTE = 'palette'
LAYER = 'layer'
CS_TEXTURENAME = 'texturename'
CS_REGIONNAME = 'regionname'
CS_PALETTENAME = 'palettename'
CS_LAYERNUMBER = 'layernumber'
TEXTURENAME = WORD % CS_TEXTURENAME
REGIONNAME = WORD % CS_REGIONNAME
PALETTENAME = WORD % CS_PALETTENAME
LAYERNUMBER = '(?P<%s>[0-9][0-9]*)' % CS_LAYERNUMBER
BLEND_RE = re.compile(TEXTURENAME + DP + REGION + EQ + REGIONNAME + '(' + DP + LAYER + EQ + LAYERNUMBER + '\\s*)?(' + DP + PALETTE + EQ + PALETTENAME + '\\s*)?')

def _write(ident, name, space, enumerable):
    s = ''
    for e in enumerable:
        s += '%s    %s:%s%s\n' % (ident, name, space, e)

    return s


class ClothingRegistry(Singleton, dict):

    def __init__(self, configPath):
        Singleton.__init__(self)
        dict.__init__(self)
        self.__buildClothingRegistry(configPath)
        return

    def __buildClothingRegistry(self, configPath):
        nodes = IndentedFileParser.parse(configPath)
        parserRegistry = ClassRegistry.instantiateSingleton()
        moduleLocation = 'proto.engine.Clothing'
        if not parserRegistry.isRegistered('Clothing'):
            parserRegistry.registerClass('Clothing', moduleLocation)
            parserRegistry.registerClass('TextureAssignment', moduleLocation)
            parserRegistry.registerClass('GeometryEnable', moduleLocation)
            parserRegistry.registerClass('GeometryDisable', moduleLocation)
            parserRegistry.registerClass('BodyPart', moduleLocation)
            parserRegistry.registerClass('MakeTransparent', moduleLocation)
            parserRegistry.registerClass('Slot', moduleLocation)
            parserRegistry.registerClass('TextureBlend', moduleLocation)
            parserRegistry.registerClass('InstanceTexture', moduleLocation)
            parserRegistry.registerClass('UsableFor', moduleLocation)
            parserRegistry.registerClass('SwitchItem', moduleLocation)
        for node in nodes:
            cls = parserRegistry.getClass(node.type)
            if cls:
                args = None
                if node.args:
                    node.args = cast(node.args)
                inst = cls(node)
            else:
                logging.error("Clothing.buildClothingRegistry: unknown class '%s'", node.type)

        for clothing in self.values():
            clothing._updateMaxLayer()

        return


class Clothing(object):
    slots = {}

    def write(self, ident='', ID=None, dbID=0):
        if None != ID:
            clothname = '%s_%04d' % (self.name, ID)
        else:
            clothname = self.name
        s = ident + 'Clothing %s: %d\n' % (clothname, dbID)
        s += ident + '    Slot: %s\n' % self.slot
        s += _write(ident, 'UsableFor', ' ', self.usableFor)
        s += _write(ident, 'GeometryEnable', ' ', self.geometryToEnable)
        s += _write(ident, 'GeometryDisable', ' ', self.geometryToDisable)
        if self.instanceTexture != None:
            if 0 == len(self.geometryUsingInstanceTexture):
                s += ident + '    InstanceTexture: %s\n' % self.instanceTexture
            else:
                s += _write(ident, 'InstanceTexture: %s' % self.instanceTexture, '', self.geometryUsingInstanceTexture)
        s += _write(ident, 'MakeTransparent', ' ', self.geometryToMakeTransparent)
        for texassign in self.textureAssignments:
            s += ident + '    TextureAssignment: %s\n' % (':').join(texassign)

        for blend in self.textureBlends:
            s += ident + '    TextureBlend: %s:region=%s:layer=%s\n' % (
             blend.texture, blend.region, blend.layer)

        for (origItem, newItem) in self.switchItems.items():
            s += ident + '    SwitchItem: %s:%s\n' % (
             origItem, newItem)

        return s

    class Blend:

        def __init__(self, texture, region, layer, palette):
            self.texture = texture
            self.region = region
            self.layer = layer
            self.palette = palette
            return

        def __str__(self):
            return "Blend (%s): texture '%s', region '%s', layer '%d'" % (str(identifier(self)), self.texture, self.region, self.layer)

    def __init__(self, parserNode):
        self.__geometryToEnable = []
        self.__geometryToDisable = []
        self.__geometryToMakeTransparent = []
        self.__usedBodyParts = []
        self.__textureAssignments = []
        self.__textureBlends = []
        self.__geometryUsingInstanceTexture = set()
        self.__instanceTexture = None
        self.__usableForFollowingTypes = []
        self.__name = parserNode.name
        self.__slot = None
        self.__used = parserNode.free == ''
        self.__identifier = parserNode.args
        self.__switchItems = {}
        if self.identifier is not None:
            registry = ClothingRegistry.getSingleton()
            if registry is not None:
                if self.identifier in registry:
                    logging.error('Duplicate clothing name used: %d' % self.identifier)
                else:
                    registry[self.identifier] = self
                if parserNode.parent is not None and parserNode.parent.args is not None:
                    if parserNode.parent.args in registry:
                        base = registry[parserNode.parent.args]
                        self.__inheritFromClothing(base)
                    else:
                        logging.error("Clothing base %s ('%s') not found for clothing %d ('%s')", parserNode.parent.args, parserNode.parent.name, self.identifier, self.name)
            else:
                logging.error('ClothingRegistry not instantiated yet')
        else:
            logging.error('Attempted to create Clothing without an identifier - ignored: %s', parserNode)
        self.maxLayer = 0
        return

    def _updateMaxLayer(self):
        self.maxLayer = max([0] + [blend.layer for blend in self.__textureBlends])
        return

    geometryToEnable = property((lambda self: tuple(self.__geometryToEnable)))
    geometryToDisable = property((lambda self: tuple(self.__geometryToDisable)))
    usedBodyParts = property((lambda self: tuple(self.__usedBodyParts)))
    geometryToMakeTransparent = property((lambda self: tuple(self.__geometryToMakeTransparent)))
    textureAssignments = property((lambda self: tuple(self.__textureAssignments)))
    textureBlends = property((lambda self: tuple(self.__textureBlends)))
    geometryUsingInstanceTexture = property((lambda self: tuple(self.__geometryUsingInstanceTexture)))
    instanceTexture = property((lambda self: self.__instanceTexture))
    usableFor = property((lambda self: tuple(self.__usableForFollowingTypes)))
    name = property((lambda self: self.__name))
    slot = property((lambda self: self.__slot))
    used = property((lambda self: self.__used))
    identifier = property((lambda self: self.__identifier))
    switchItems = property((lambda self: self.__switchItems))

    def __str__(self):
        return 'slot: %s\nenable: %s\ndisable: %s\ntextures: %s' % (self.slot, str(self.geometryToEnable), str(self.geometryToDisable), str(self.textureAssignments))

    def __makeList(self, potentialList):
        if type(potentialList) != type([]):
            potentialList = [
             potentialList]
        return potentialList

    def __enableGeometry(self, geometryList):
        self.__geometryToEnable.extend(self.__makeList(geometryList))
        return

    def __disableGeometry(self, geometryList):
        self.__geometryToDisable.extend(self.__makeList(geometryList))
        return

    def __bodyPart(self, bodypartList):
        self.__usedBodyParts.extend(self.__makeList(bodypartList))
        return

    def __makeTransparent(self, geometryList):
        self.__geometryToMakeTransparent.extend(self.__makeList(geometryList))
        return

    def __assignTextures(self, textureAssignmentList):
        self.__textureAssignments.extend(textureAssignmentList)
        return

    def __blendTexture(self, textureBlend):
        self.__textureBlends.append(textureBlend)
        return

    def __blendTextures(self, textureBlendList):
        self.__textureBlends.extend(textureBlendList)
        return

    def __assignInstanceTextureToGeometries(self, geometryList):
        self.__geometryUsingInstanceTexture = self.__geometryUsingInstanceTexture.union(geometryList)
        return

    def __usableFor(self, usableList):
        self.__usableForFollowingTypes.extend(self.__makeList(usableList))
        return

    def __setSlot(self, slot):
        self.__slot = slot
        if self.__used:
            slotEntries = []
            if self.__slot in Clothing.slots:
                slotEntries = Clothing.slots[self.__slot]
            slotEntries.append(self)
            Clothing.slots[self.__slot] = slotEntries
        return

    def __updateSwitchItems(self, switchItems):
        self.__switchItems.update(switchItems)
        return

    def __inheritFromClothing(self, other):
        self.__enableGeometry(other.__geometryToEnable)
        self.__disableGeometry(other.__geometryToDisable)
        self.__assignTextures(other.__textureAssignments)
        self.__blendTextures(other.__textureBlends)
        self.__setSlot(other.__slot)
        self.__instanceTexture = other.__instanceTexture
        self.__usableFor(other.__usableForFollowingTypes)
        self.__assignInstanceTextureToGeometries(other.__geometryUsingInstanceTexture)
        self.__makeTransparent(other.__geometryToMakeTransparent)
        self.__updateSwitchItems(other.__switchItems)
        return


class ClothingParserBase:

    def __init__(self, parserNode):
        self.clothing = None
        if parserNode.parent is not None:
            if parserNode.parent.args is not None:
                registry = ClothingRegistry.getSingleton()
                if registry is not None:
                    if parserNode.parent.args not in registry:
                        Clothing(parserNode.parent)
                    self.clothing = registry[parserNode.parent.args]
                else:
                    logging.error('ClothingRegistry not instantiated yet')
            else:
                logging.error('parent without identifier: %s', str(parserNode.parent))
        else:
            logging.error('parserNode without parent: %s', str(parserNode))
        return


class Slot(ClothingParserBase):

    def __init__(self, parserNode):
        ClothingParserBase.__init__(self, parserNode)
        if self.clothing:
            self.clothing._Clothing__setSlot(parserNode.args)
        return


class GeometryEnable(ClothingParserBase):

    def __init__(self, parserNode):
        ClothingParserBase.__init__(self, parserNode)
        if self.clothing:
            self.clothing._Clothing__enableGeometry(parserNode.args)
        return


class GeometryDisable(ClothingParserBase):

    def __init__(self, parserNode):
        ClothingParserBase.__init__(self, parserNode)
        if self.clothing:
            self.clothing._Clothing__disableGeometry(parserNode.args)
        return


class BodyPart(ClothingParserBase):

    def __init__(self, parserNode):
        ClothingParserBase.__init__(self, parserNode)
        if self.clothing:
            self.clothing._Clothing__bodyPart(parserNode.args)
        return


class MakeTransparent(ClothingParserBase):

    def __init__(self, parserNode):
        ClothingParserBase.__init__(self, parserNode)
        if self.clothing:
            self.clothing._Clothing__makeTransparent(parserNode.args)
        return


class TextureAssignment(ClothingParserBase):

    def __init__(self, parserNode):
        ClothingParserBase.__init__(self, parserNode)
        if self.clothing:
            textureList = parserNode.args
            if type(textureList) == type(''):
                textureList = [
                 textureList]
            for texture in textureList:
                items = texture.split(':')
                if len(items) == 2:
                    textureName = items[0]
                    geometryList = cast(items[1])
                    if type(geometryList) == type(''):
                        geometryList = [
                         geometryList]
                    self.buildTextureGeomLists(textureName, geometryList)
                elif len(items) == 1:
                    self.buildTextureGeomLists(texture, self.clothing.geometryToEnable)
                else:
                    logging.error("Parsing error in texture assignment list: '%s' - more than 1 ':' found", texture)

        return

    def buildTextureGeomLists(self, textureName, geometryList):
        if textureName and geometryList and len(geometryList) > 0:
            self.clothing._Clothing__assignTextures([(t, g) for t in [textureName] for g in geometryList])
        else:
            logging.error("Parsing error in texture assignment list building. Either the textureName or the geometryList is empty! textureName: '%s', geometryList: %s", textureName, str(geometryList))
        return


class TextureBlend(ClothingParserBase):

    def __init__(self, parserNode):
        ClothingParserBase.__init__(self, parserNode)
        if self.clothing:
            blend = parserNode.args
            self.parseBlend(blend)
        return

    def parseBlend(self, blend):
        m = BLEND_RE.match(blend)
        if m:
            dict = m.groupdict()
            layer = dict[CS_LAYERNUMBER]
            if layer:
                layer = cast(layer)
            else:
                layer = 0
            b = Clothing.Blend(dict[CS_TEXTURENAME], dict[CS_REGIONNAME], layer, dict[CS_PALETTENAME])
            self.clothing._Clothing__blendTexture(b)
        else:
            logging.error("Parser error on TextureBlend arguments: '%s'", blend)
        return


class InstanceTexture(ClothingParserBase):

    def __init__(self, parserNode):
        ClothingParserBase.__init__(self, parserNode)
        if self.clothing:
            texture = parserNode.args
            items = texture.split(':')
            if len(items) == 2:
                self.assignName(items[0])
                geometry = items[1]
                self.clothing._Clothing__assignInstanceTextureToGeometries([geometry])
            elif len(items) == 1:
                self.assignName(items[0])
                self.clothing._Clothing__assignInstanceTextureToGeometries(self.clothing.geometryToEnable)
            else:
                logging.error("Parsing error in InstanceTexture item: '%s' - more than 1 ':' found", texture)
        return

    def assignName(self, textureName):
        currentName = self.clothing._Clothing__instanceTexture
        if currentName != None and currentName != textureName:
            logging.error("Switched InstanceTexture name. Old name: '%s', new name: '%s'", currentName, textureName)
        self.clothing._Clothing__instanceTexture = textureName
        return


class UsableFor(ClothingParserBase):

    def __init__(self, parserNode):
        ClothingParserBase.__init__(self, parserNode)
        if self.clothing:
            self.clothing._Clothing__usableFor(parserNode.args)
        return


class SwitchItem(ClothingParserBase):

    def __init__(self, parserNode):
        ClothingParserBase.__init__(self, parserNode)
        if self.clothing:
            keyValuePair = parserNode.args
            items = keyValuePair.split(':')
            if len(items) == 2:
                self.clothing._Clothing__updateSwitchItems({(int(items[0])): (int(items[1]))})
            else:
                logging.error("Parsing error in SwitchItem item: '%s' - more than 1 ':' found", keyValuePair)
        return


# return  # was bare module-level return

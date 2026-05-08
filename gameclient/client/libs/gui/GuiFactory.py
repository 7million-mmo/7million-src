# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\GuiFactory.pyo
# Compiled at: 2009-12-01 03:22:30
import logging, re, os.path
from panda3d.core import TextNode, NodePath
import direct.gui.DirectGuiGlobals as DGG
from proto.framework.Configurable import Configurable
from proto.framework.Singleton import Singleton
from proto.framework.ClassRegistry import ClassRegistry
from proto.framework.pcast import cast
from proto.framework.TextCatalog import TextCatalog
from proto.engine.Font import Font
from proto.engine.SoundManager import SoundManager
from proto.gui.OrderedGeom import OrderedGeom
from proto.gui.FrameTemplate import FrameTemplate
from proto.gui.VerticalGroup import VerticalGroup
from proto.gui.HorizontalGroup import HorizontalGroup
from proto.gui.TabGroup import TabGroup
import client.libs.globalObjects as globalObjects
from client.libs.gui.gamegui.ItemSlotSelection import ItemSlotSelection
from client.libs.gui.gamegui.TooltipFactory import TooltipFactory
from client.libs.network.Protocol import BI_OwnDuelBag, BI_OtherDuelBag, BI_OwnTradeBag, BI_OtherTradeBag, BI_InspectBag, BI_Player, BI_VendorBag
from client.libs.network.Protocol import SI_Head, SI_Body, SI_Pullover, SI_Jacket, SI_Hands, SI_Legs, SI_Socks, SI_Shoes, SI_Accessory1, SI_Accessory2

def replaceConstants(dict, constants):
    for (key, value) in list(dict.items()):
        if type(value) in [str, unicode]:
            if value in constants:
                dict[key] = constants[value]
        elif type(value) == type([]):
            for (index, subvalue) in enumerate(value):
                if type(subvalue) in [str, unicode]:
                    if subvalue in constants:
                        value[index] = constants[subvalue]
                elif type(subvalue) == type({}):
                    replaceConstants(subvalue, constants)

    return


def mergeDictionaries(base, changes):
    merged = dict(base)
    merged.update(changes)
    return merged


class GuiFactory(Configurable, Singleton):

    def __init__(self, configPath, useCache=True):
        Singleton.__init__(self)
        self.knownClasses = {}
        self.constants = {}
        self.loaders = {}
        self.loadersNeedingClass = {}
        self.useCache = useCache
        self.__loaderCache = {}
        ClassRegistry.instantiateSingleton()
        self.setupGuiTypes()
        self.addFeedbackSystemGuiTypes()
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def loadData(self, section, data):
        guiType = data.pop('guiType', None)
        if guiType:
            if guiType in self.registeredGuiTypes:
                (libraryPath, singleContents) = self.registeredGuiTypes[guiType]
                cr = ClassRegistry.instantiateSingleton()
                if cr.isRegistered(section):
                    cr.unregisterClass(section)
                cr.registerClassAlias(section, guiType, libraryPath, singleContents=singleContents)
                self.knownClasses[section] = data
            else:
                logging.warning("Cannot handle section '%s' - unknown gui type used", section)
        else:
            logging.warning("Cannot handle section '%s' - no gui type specified", section)
        return

    def initialize(self):
        self.setupConstants()
        self.setupLoaders()
        for (cls, defaults) in self.knownClasses.items():
            self.__prepareDefaults(cls, defaults)

        return

    def __prepareDefaults(self, cls, defaults):
        replaceConstants(defaults, self.constants)
        self.callLoaders(defaults, cls)
        ClassRegistry.instantiateSingleton().setClassMeta(cls, 'defaults', defaults)
        return

    def callLoaders(self, defaults, cls):
        self.__callLoaders(defaults, self.loaders)
        self.__callLoaders(defaults, self.loadersNeedingClass, cls)
        return

    def __callLoaders(self, defaults, loaders, *args):
        for (key, value) in list(defaults.items()):
            if value is not None:
                for (suffix, loader) in list(loaders.items()):
                    if key.endswith(suffix):
                        if self.useCache:
                            loaderKey = (
                             loader, value, args)
                            if loaderKey in self.__loaderCache:
                                loadResult = self.__loaderCache[loaderKey]
                            else:
                                loadResult = loader(value, *args)
                                self.__loaderCache[loaderKey] = loadResult
                            defaults[key] = loadResult
                        else:
                            defaults[key] = loader(value, *args)

        return

    def setupGuiTypes(self):
        self.registeredGuiTypes = {'HorizontalGroup': (
                             'proto.gui.HorizontalGroup', False), 
           'VerticalGroup': (
                           'proto.gui.VerticalGroup', False), 
           'TabGroup': (
                      'proto.gui.TabGroup', False), 
           'Tab': (
                 'proto.gui.Tab', True), 
           'Button': (
                    'proto.gui.Button', False), 
           'SelectableButton': (
                              'proto.gui.SelectableButton', False), 
           'InputField': (
                        'proto.gui.InputField', False), 
           'Label': (
                   'proto.gui.Label', False), 
           'Frame': (
                   'proto.gui.Frame', False), 
           'Window': (
                    'proto.gui.Window', True), 
           'SideScroller': (
                          'proto.gui.SideScroller', False), 
           'ScrolledFrame': (
                           'proto.gui.ScrolledFrame', True), 
           'ScrolledWindow': (
                            'proto.gui.ScrolledWindow', True), 
           'Spacer': (
                    'proto.gui.Spacer', False), 
           'ItemSlot': (
                      'client.libs.gui.gamegui.ItemSlot', False), 
           'ItemSlotQuest': (
                           'client.libs.gui.gamegui.ItemSlotQuest', False), 
           'ItemSlotVendor': (
                            'client.libs.gui.gamegui.ItemSlotVendor', False), 
           'ItemSlotWithLabel': (
                               'client.libs.gui.gamegui.ItemSlotWithLabel', False), 
           'AlarmLevelWidget': (
                              'client.libs.gui.gamegui.AlarmLevelWidget', False), 
           'ClockWidget': (
                         'client.libs.gui.gamegui.ClockWidget', False), 
           'TextGroup': (
                       'proto.gui.TextGroup', False), 
           'DropDown': (
                      'proto.gui.DropDown', False), 
           'AttributeStateIcon': (
                                'client.libs.gui.gamegui.AttributeStateIcon', False), 
           'CharacterPortraitWidget': (
                                     'client.libs.gui.gamegui.CharacterPortraitWidget', False), 
           'ProgressBarWidget': (
                               'client.libs.gui.ProgressBarWidget', False), 
           'PortraitChatWidget': (
                                'client.libs.gui.gamegui.PortraitChatWidget', True), 
           'Slider': (
                    'proto.gui.Slider', False), 
           'CheckButton': (
                         'proto.gui.CheckButton', False)}
        return

    def addFeedbackSystemGuiTypes(self):
        try:
            from client.libs.feedbacksystem.FeedbackButton import FeedbackButton
            feedbackButtonPackage = 'client.libs.feedbacksystem.FeedbackButton'
        except ImportError:
            feedbackButtonPackage = 'client.libs.gui.FeedbackButton'

        self.registeredGuiTypes['FeedbackButton'] = (
         feedbackButtonPackage, False)
        try:
            from client.libs.feedbacksystem.FeedbackLabel import FeedbackLabel
            feedbackLabelPackage = 'client.libs.feedbacksystem.FeedbackLabel'
        except ImportError:
            feedbackLabelPackage = 'client.libs.gui.FeedbackLabel'

        self.registeredGuiTypes['FeedbackLabel'] = (
         feedbackLabelPackage, False)
        return

    def setupConstants(self):
        self.constants = {'TextNode.ACenter': (TextNode.ACenter), 
           'TextNode.ALeft': (TextNode.ALeft), 
           'TextNode.ARight': (TextNode.ARight), 
           'Anchor.TopLeft4by3': (globalObjects.getTopLeft4by3()), 
           'Anchor.TopLeft': (globalObjects.getTopLeft()), 
           'Anchor.TopLeft': (globalObjects.getTopLeft()), 
           'Anchor.TopCenter': (globalObjects.getTopCenter()), 
           'Anchor.TopRight': (globalObjects.getTopRight()), 
           'Anchor.BottomLeft': (globalObjects.getBottomLeft()), 
           'Anchor.BottomCenter': (globalObjects.getBottomCenter()), 
           'Anchor.BottomRight': (globalObjects.getBottomRight()), 
           'Anchor.Chat': (globalObjects.getChatParent()), 
           'Anchor.UnitFrames': (globalObjects.getUnitFrameParent()), 
           'Anchor.TextArea': (globalObjects.getTextAreaParent()), 
           'Anchor.Center': (globalObjects.getCenter()), 
           'Anchor.DressingRoom': (globalObjects.getDressingRoomParent()), 
           'TextCatalog.CLIENT': (TextCatalog.getClienttext), 
           'TextCatalog.ACHIEVEMENTS': (TextCatalog.getAchievements), 
           'TextCatalog.HINTS': (TextCatalog.getHints), 
           'TextCatalog.GETGAMEOBJECTNAME': (TextCatalog.getGameobjectname), 
           'VerticalGroup.ACenter': (VerticalGroup.ACenter), 
           'VerticalGroup.ALeft': (VerticalGroup.ALeft), 
           'VerticalGroup.ARight': (VerticalGroup.ARight), 
           'HorizontalGroup.ACenter': (HorizontalGroup.ACenter), 
           'HorizontalGroup.ATop': (HorizontalGroup.ATop), 
           'HorizontalGroup.ABottom': (HorizontalGroup.ABottom), 
           'HorizontalGroup.ALeft': (HorizontalGroup.ALeft), 
           'HorizontalGroup.ARight': (HorizontalGroup.ARight), 
           'HorizontalGroup.AHorizontalCenter': (HorizontalGroup.AHorizontalCenter), 
           'DGG.NORMAL': (DGG.NORMAL), 
           'DGG.DISABLED': (DGG.DISABLED), 
           'DGG.FLAT': (DGG.FLAT), 
           'TooltipFactory.RightCorner': (TooltipFactory.RightCorner), 
           'TooltipFactory.Left': (TooltipFactory.Left), 
           'TooltipFactory.Right': (TooltipFactory.Right), 
           'TooltipFactory.Calc': (TooltipFactory.Calc), 
           'TooltipFactory.Pivot': (TooltipFactory.Pivot), 
           'TooltipFactory.Moving': (TooltipFactory.Moving), 
           'BI_OwnDuelBag': BI_OwnDuelBag, 
           'BI_OtherDuelBag': BI_OtherDuelBag, 
           'BI_OwnTradeBag': BI_OwnTradeBag, 
           'BI_OtherTradeBag': BI_OtherTradeBag, 
           'BI_InspectBag': BI_InspectBag, 
           'BI_Player': BI_Player, 
           'BI_VendorBag': BI_VendorBag, 
           'SI_Head': SI_Head, 
           'SI_Body': SI_Body, 
           'SI_Pullover': SI_Pullover, 
           'SI_Jacket': SI_Jacket, 
           'SI_Hands': SI_Hands, 
           'SI_Legs': SI_Legs, 
           'SI_Socks': SI_Socks, 
           'SI_Shoes': SI_Shoes, 
           'SI_Accessory1': SI_Accessory1, 
           'SI_Accessory2': SI_Accessory2, 
           'TabGroup.TBottom': (TabGroup.TBottom), 
           'TabGroup.TTop': (TabGroup.TTop)}
        return

    def getConstants(self):
        return self.constants

    def setupLoaders(self):
        self.loaders = {'font': fontLoader, 
           'geom': geomLoader, 
           'templateFill': FrameTemplate, 
           'templateBorder': FrameTemplate, 
           'selectionManager': ItemSlotSelection}
        self.loadersNeedingClass = {'Sound': soundLoader}
        return


def fontLoader(configPath):
    return Font(configPath).getTextFont()


def soundLoader(soundFileName, cls):
    result = None
    if soundFileName:
        name = os.path.splitext(os.path.basename(soundFileName))[0]
        sm = SoundManager.getSingleton()
        if sm is not None:
            sm.register(id(cls), name, soundFileName)
            result = sm.getSound(id(cls), name)
        else:
            logging.warning('SoundManager not istantiated yet, cannot configure sounds')
    return result


geomLoaderRegEx = re.compile('([a-zA-Z]*)\\((.*)\\)')

def geomLoader(data):
    if data is None:
        return
    elif type(data) in [str, unicode]:
        loaderClass = OrderedGeom
        param = data
        if data:
            match_obj = geomLoaderRegEx.search(data)
            if match_obj:
                classname = match_obj.group(1)
                param = match_obj.group(2)
                if classname and param:
                    cr = ClassRegistry.getSingleton()
                    if cr:
                        loaderClass = cr.getClass(classname)
        if loaderClass:
            loadedData = loaderClass(param)
            if isinstance(loadedData, NodePath):
                return loadedData
            return loadedData.geom
    elif type(data) == tuple and len(data) >= 2:
        order = cast((',').join(data[1:]))
        if type(data[0]) in [str, unicode] and type(order) == type({}):
            return OrderedGeom(data[0], order).geom
    logging.warning('Could not load geom - data string malformed: %s (type: %s) ', data, type(data))
    return None


# return  # was bare module-level return

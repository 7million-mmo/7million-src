# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\WorldSelectionDialog.pyo
# Compiled at: 2009-12-01 03:22:27
import logging
from math import ceil
from panda3d.core import Vec3, Vec4, NodePath
import direct.gui.DirectGuiGlobals as DGG
from proto.framework.pcast import cast
from proto.framework.IndentedFileParser import parse, buildChildLists, ParserNode
from proto.framework.Configurable import Configurable
from proto.framework.TextCatalog import TextCatalog
from proto.engine.TextureModel import TextureModel
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.DuplicateGuiElementsMixin import DuplicateGuiElementsMixin
from client.libs.gui.gamegui.DialogFactory import DialogFactory
from client.libs.WorldInfo import WorldInfo

class WorldSelectionDialog(GuiBuilder, Configurable, DuplicateGuiElementsMixin):

    def __init__(self, configPath, worldList, selectedWorld, acceptCallback, backCallBack=None):
        GuiBuilder.__init__(self)
        self.windowLayout = None
        if worldList:
            self.worldList = [world for world in worldList]
            self.numWorlds = len(self.worldList)
        else:
            self.numWorlds = 0
            self.worldList = []
        self.selectedWorld = selectedWorld
        self.defaultColor = Vec4(0, 0, 0, 1)
        self.mouseOverColor = Vec4(0, 0, 0, 1)
        self.selectedColor = Vec4(0, 0, 0, 1)
        self.inactiveColor = Vec4(0, 0, 0, 1)
        self.inactiveTextColor = Vec4(0, 0, 0, 1)
        self.minimumButtons = 0
        self.numPopulationCategories = 0
        self.populationColors = {}
        self.buttonMapping = {}
        self.acceptCallback = acceptCallback
        self.backCallBack = backCallBack
        Configurable.__init__(self, configPath)
        self.initialize()
        extraNodes = self.minimumButtons - len(self.worldList)
        for i in range(extraNodes):
            self.worldList.append(WorldInfo(None, None, None, None, None, None))

        nodes = self.readNodes(self.windowLayout)
        nodes = self.modifyNodes(nodes)
        nodes = buildChildLists(nodes)
        self.buildGuiElementsFromChildList(nodes, self.getConstants())
        for element in self.getRootElements():
            element.setBin('gui-popup', 0)

        self.stash(unshade=False)
        self.registerMouseOverButtons()
        self.selectWorld(self.selectedWorld)
        return

    def destroy(self):
        GuiBuilder.destroy(self)
        self.windowLayout = None
        self.numWorlds = 0
        self.worldList = []
        self.selectedWorld = None
        self.populationColors = {}
        self.buttonMapping = {}
        self.acceptCallback = None
        self.backCallBack = None
        return

    def getExcludeElements(self):
        excludes = []
        if self.backCallBack is None:
            excludes.append('buttonBack')
        return excludes

    def getConstants(self):
        return {}

    def modifyNodes(self, nodes):
        (templateIdxStart, templateNodes) = self.extractTemplate(nodes, 'templateGroup')
        if templateIdxStart >= 0 and self.worldList:
            insertIndex = templateIdxStart
            for worldIndex in range(len(self.worldList)):
                worldInfo = self.worldList[worldIndex]
                self.buttonMapping[worldIndex] = []
                for (idx, templateNode) in enumerate(templateNodes):
                    node = ParserNode(templateNode)
                    nodeName = node.args.get('name', None)
                    if nodeName == 'templateButtonName':
                        node.args['name'] = 'buttonName%s' % worldIndex
                        if worldInfo.getName() is not None:
                            node.args['text'] = worldInfo.getName()
                        self.__setButtonCommand(node, worldIndex)
                    if nodeName == 'templateButtonPopulation':
                        node.args['name'] = 'buttonPopulation%s' % worldIndex
                        if worldInfo.getLoad() is not None:
                            pop = self.__calcPopulationEnum(worldInfo.getLoad())
                            node.args['text'] = TextCatalog.getClienttext('worldSelectionPopulation%s' % pop)
                            node.args['text_fg'] = self.populationColors.get(str(pop), Vec4(1, 1, 1, 1))
                        self.__setButtonCommand(node, worldIndex)
                    if nodeName == 'templateButtonLanguage':
                        node.args['name'] = 'buttonLanguage%s' % worldIndex
                        if worldInfo.getLanguage() is not None:
                            node.args['text'] = TextCatalog.getClienttext('worldSelectionLanguage_%s' % worldInfo.getLanguage())
                        self.__setButtonCommand(node, worldIndex)
                    if node.parent:
                        if node.parent in templateNodes:
                            parentIndex = templateNodes.index(node.parent)
                            node.parent = nodes[insertIndex + parentIndex - idx]
                    nodes.insert(insertIndex, node)
                    insertIndex = insertIndex + 1

        else:
            logging.warning("modifyNodes: 'templateGroup' not found in layout file")
        return DuplicateGuiElementsMixin.modifyNodes(self, nodes)

    def __setButtonCommand(self, node, worldIndex):
        if worldIndex >= self.numWorlds:
            node.args['state'] = DGG.DISABLED
        elif self.worldList[worldIndex].getActive():
            self.buttonMapping[worldIndex].append(node.args['name'])
            node.args['command'] = self.selectWorld
            node.args['extraArgs'] = [worldIndex]
        else:
            node.args['frameColor'] = self.inactiveColor
            node.args['text_fg'] = self.inactiveTextColor
        return

    def selectWorld(self, worldIndex):
        for (key, value) in self.buttonMapping.items():
            for elemName in value:
                elem = self.getElementByName(elemName)
                if elem:
                    if key == worldIndex:
                        elem.disable()
                        elem['frameColor'] = self.selectedColor
                        self.selectedWorld = worldIndex
                    else:
                        elem.enable()
                        elem['frameColor'] = self.defaultColor

        return

    def registerMouseOverButtons(self):
        for (key, value) in self.buttonMapping.items():
            for elemName in value:
                elem = self.getElementByName(elemName)
                if elem:
                    if self.worldList[key].getActive():
                        elem.bind(DGG.WITHIN, self.highlightButton, [True, key])
                        elem.bind(DGG.WITHOUT, self.highlightButton, [False, key])

        return

    def highlightButton(self, on, worldIndex, mouseWatcher):
        if self.selectedWorld != worldIndex:
            for elemName in self.buttonMapping[worldIndex]:
                elem = self.getElementByName(elemName)
                if elem:
                    if on:
                        elem['frameColor'] = self.mouseOverColor
                    else:
                        elem['frameColor'] = self.defaultColor

        return

    def unstash(self):
        self.stashed = False
        for element in self.getRootElements():
            element.unstash()

        df = DialogFactory.getSingleton()
        if df:
            df.shadeWindow()
        return

    def stash(self, unshade=True):
        self.stashed = True
        for element in self.getRootElements():
            element.stash()

        df = DialogFactory.getSingleton()
        if df and unshade:
            df.unShadeWindow()
        return

    def __calcPopulationEnum(self, floatVal):
        return int(max(0, ceil(floatVal * self.numPopulationCategories - 1)))

    def buttonAcceptClickHandler(self):
        self.stash()
        if self.acceptCallback:
            self.acceptCallback(self.selectedWorld)
        return

    def buttonBackClickHandler(self):
        self.stash()
        if self.backCallBack:
            self.backCallBack()
        return

    def setWindowLayout(self, configPath):
        self.windowLayout = configPath
        return

    def setDefaultColor(self, color):
        self.defaultColor = color
        return

    def setMouseOverColor(self, color):
        self.mouseOverColor = color
        return

    def setSelectedColor(self, color):
        self.selectedColor = color
        return

    def setSelectedColor(self, color):
        self.selectedColor = color
        return

    def setInactiveColor(self, color):
        self.inactiveColor = color
        return

    def setInactiveTextColor(self, color):
        self.inactiveTextColor = color
        return

    def setMinimumButtons(self, data):
        self.minimumButtons = data
        return

    def setNumPopulationCategories(self, data):
        self.numPopulationCategories = data
        return

    def loadPopulationColorsData(self, data):
        self.populationColors = data
        return


# return  # was bare module-level return

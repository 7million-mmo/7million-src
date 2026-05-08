# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\GuiBuilder.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from panda3d.core import NodePath
from proto.framework.IndentedFileParser import parse, buildChildLists
from proto.framework.ClassRegistry import ClassRegistry
from proto.framework.pcast import cast
from proto.gui.HorizontalGroup import HorizontalGroup
from proto.gui.Window import Window
from proto.gui.Group import _Group
from client.libs.gui.GuiFactory import GuiFactory, replaceConstants, mergeDictionaries

def createGuiElement(classType, args, constants, elements):
    cr = ClassRegistry.getSingleton()
    cls = cr.getClass(classType)
    if cls:
        kwds = args
        if type(kwds) != type({}):
            kwds = {}
        GuiFactory.getSingleton().callLoaders(kwds, cls)
        defaults = cr.getClassMeta(classType, 'defaults')
        kwds = mergeDictionaries(defaults, kwds)
        replaceConstants(kwds, constants)
        try:
            if elements:
                if cr.getClassMeta(classType, 'singleContents'):
                    return cls(contents=elements[0], **kwds)
                else:
                    return cls(contents=elements, **kwds)
            else:
                return cls(**kwds)
        except KeyError as k:
            logging.error('Error while constructing %s: %s params: %s', cls.__name__, str(k), str(kwds))
        except TypeError as t:
            import traceback as _tb
            logging.error('Error while constructing %s: %s\n%s\nparams: %s', cls.__name__, str(t), _tb.format_exc(), str(kwds))

    else:
        logging.warning("Encountered unknown class '%s' while building gui", type)
    return HorizontalGroup(border=0, spacing=0)


class GuiBuilder:

    def __init__(self):
        self.__elements = []
        self.__childElements = []
        self.stashed = False
        return

    def buildGuiElements(self, configPath, constants={}, generateTooltipsForRootIndex=0):
        nodes = []
        if configPath:
            nodes = buildChildLists(parse(configPath, True))
        self.buildGuiElementsFromChildList(nodes, constants, generateTooltipsForRootIndex)
        del nodes
        return

    def setupTooltips(self, tooltipParent):
        if isinstance(tooltipParent, _Group):
            for element in tooltipParent.elements:
                if isinstance(element, NodePath) or isinstance(element, Window):
                    tooltipParent = element
                    break

        if isinstance(tooltipParent, Window):
            tooltipParent = tooltipParent.frame
        if not isinstance(tooltipParent, NodePath):
            tooltipParent = None
        if tooltipParent is not None:
            for element in self.getAllElements():
                if element is not None:
                    if isinstance(element, Window):
                        element = element.frame
                    if element.wantsTooltip():
                        if element.showTooltipsOnWindow():
                            element.setTooltipParent(tooltipParent)

        return

    def buildGuiElementsFromChildList(self, nodes, constants={}, generateTooltipsForRootIndex=0):
        mergedConstants = dict(constants)
        self.__elements = []
        self.__childElements = []
        if nodes:
            if 'self' not in constants:
                mergedConstants['self'] = self
            guiFactory = GuiFactory.getSingleton()
            if guiFactory:
                mergedConstants = mergeDictionaries(guiFactory.getConstants(), mergedConstants)
                if ClassRegistry.getSingleton():
                    for node in nodes:
                        if node.parent is None:
                            self.__elements.append(self.__buildSingleGuiElement(node, mergedConstants))

                else:
                    logging.error("ClassRegistry wasn't instantiated yet - cannot build GUI dialogs")
            else:
                logging.error("GuiFactory wasn't instantiated yet - cannot build GUI dialogs")
        if generateTooltipsForRootIndex is not None and generateTooltipsForRootIndex < len(self.__elements):
            self.setupTooltips(self.__elements[generateTooltipsForRootIndex])
        return

    def getElementByName(self, name):
        for element in self.getAllElements():
            if element is not None and element.getElementName() == name:
                return element

        logging.warning('Element not found: %s in %s', name, self.__class__.__name__)
        return

    def getElementsByNames(self, names):
        ret = []
        for element in self.getAllElements():
            if element and element.getElementName() in names:
                ret.append(element)

        return ret

    def hasElementWithName(self, name):
        for element in self.getAllElements():
            if element and element.getElementName() == name:
                return True

        return False

    def printElementNames(self):
        for element in self.self.getAllElements():
            print(element.getElementName(), element.isHidden())

        return

    def getElementNames(self):
        ret = []
        for element in self.self.getAllElements():
            ret.append(element.getElementName())

        return ret

    def destroy(self):
        for element in self.__elements:
            if element is not None:
                element.destroy()

        self.__elements = []
        self.__childElements = []
        return

    def __buildSingleGuiElement(self, node, constants):
        children = []
        for child in node.children:
            if hasattr(child, '__call__') and not hasattr(child, 'children'):
                child = child()
            if child is None:
                continue
            children.append(self.__buildSingleGuiElement(child, constants))
        elements = children
        self.__childElements.extend(elements)
        return createGuiElement(node.type, node.args, constants, elements)

    def removeElement(self, element):
        if element in self.__elements:
            self.__elements.remove(element)
        elif element in self.__childElements:
            self.__childElements.remove(element)
        return

    def getRootElements(self):
        return self.__elements

    def getChildElemens(self):
        self.__childElements
        return

    def getAllElements(self):
        return self.__elements + self.__childElements

    def stash(self):
        for element in self.getRootElements():
            element.stash()

        self.stashed = True
        return

    def unstash(self):
        for element in self.getRootElements():
            element.unstash()

        self.stashed = False
        return

    def isStashed(self):
        return self.stashed


# return  # was bare module-level return

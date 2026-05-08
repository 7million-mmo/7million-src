# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\TabGroup.pyo
# Compiled at: 2009-12-01 03:22:47
from panda3d.core import Vec3
from proto.gui.HorizontalGroup import HorizontalGroup
from proto.gui.Tab import Tab

class TabGroup(HorizontalGroup):
    TTop = 0
    TBottom = 1

    def __init__(self, border, spacing, initalTabIndex, tabPos=TTop, contents=[], name=None, holder=None, tabOffset=0, **kwds):
        self.tabPos = tabPos
        self.tabOffset = tabOffset
        HorizontalGroup.__init__(self, border, spacing, contents, name=name, **kwds)
        self.__selectedTab = 0
        self.__clickHandler = None
        index = 0
        for element in self.elements:
            if type(element) == Tab:
                element['command'] = self.tabSelected
                element['extraArgs'] = [index]
                index = index + 1

        self.visible = True
        self.tabSelected(initalTabIndex)
        if name and holder:
            self.__clickHandler = getattr(holder, name + 'ClickHandler', None)
        return

    def destroy(self):
        self.__clickHandler = None
        HorizontalGroup.destroy(self)
        return

    def setElementPos(self, element, groupPos, elementPos, elementAlign):
        if type(element) == Tab:
            if self.tabPos == TabGroup.TTop:
                tabsDimensions = HorizontalGroup.getDimensions(self)
                element.setPos(groupPos + elementPos + elementAlign, Vec3(self.border[0] - elementPos[0], 0, tabsDimensions[2] + self.tabOffset))
            else:
                contentHeight = Vec3(0, 0, self.getContentDimensions()[2] + self.tabOffset)
                element.setPos(groupPos + elementPos + elementAlign + contentHeight, Vec3(self.border[0] - elementPos[0], 0, 0) - contentHeight)
        elif self.tabPos == TabGroup.TTop:
            element.setPos(groupPos + elementPos + elementAlign + Vec3(0, 0, self.tabOffset))
        else:
            contentHeight = Vec3(0, 0, self.getContentDimensions()[2] - self.tabOffset)
            element.setPos(groupPos + elementPos + elementAlign + contentHeight)
        return

    def getContentDimensions(self):
        dimX = 0
        dimY = 0
        for element in self.elements:
            if type(element) == Tab:
                contentsDimensions = element.getContentsDimensions()
                dimX = max(dimX, contentsDimensions[0] + 2.0 * self.border[0])
                dimY = max(dimY, contentsDimensions[2])

        return Vec3(dimX, 0, dimY)

    def getDimensions(self):
        contentDimensions = self.getContentDimensions()
        tabsDimensions = HorizontalGroup.getDimensions(self)
        return Vec3(max(tabsDimensions[0], contentDimensions[0]), 0, tabsDimensions[2] + contentDimensions[2])

    def tabSelected(self, pressedTabIndex, doCallback=True):
        oldSelected = self.__selectedTab
        for element in self.elements:
            if type(element) == Tab:
                args = element['extraArgs']
                if args and len(args) == 1 and args[0] == pressedTabIndex:
                    if self.visible:
                        if element.contents is not None:
                            element.contents.show()
                        if element.activeGeom is not None:
                            element.setActiveGeom()
                    self.__selectedTab = pressedTabIndex
                elif self.visible:
                    if element.contents is not None:
                        element.contents.hide()
                    if element.inactiveGeom is not None:
                        element.setInactiveGeom()

        if self.__clickHandler and doCallback:
            self.__clickHandler(oldSelected, self.__selectedTab)
        return

    def getSelectedTab(self):
        ret = None
        idx = 0
        while ret is None and idx < len(self.elements):
            element = self.elements[idx]
            if type(element) == Tab:
                args = element['extraArgs']
                if args and len(args) == 1 and args[0] == self.__selectedTab:
                    ret = element
            idx = idx + 1

        return ret

    def getTabSelectedIndex(self):
        return self.__selectedTab

    def show(self):
        self.visible = True
        HorizontalGroup.show(self)
        self.tabSelected(self.__selectedTab, False)
        return

    def hide(self):
        self.visible = False
        HorizontalGroup.hide(self)
        return


# return  # was bare module-level return

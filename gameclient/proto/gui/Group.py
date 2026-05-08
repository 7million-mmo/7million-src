# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\Group.pyo
# Compiled at: 2009-12-01 03:22:47
from math import ceil
import weakref
from panda3d.core import Vec3
from proto.gui.GuiElement import GuiElement

class _Group(GuiElement):

    def __init__(self, name, border, spacing, contents, parent, pos, sortOrder=0, elementAlignments=None, minimalDimensions=Vec3(0, 0, 0), maximalDimensions=None):
        GuiElement.__init__(self, name)
        self.elements = []
        self.setBorder(border)
        self.setSpacing(spacing)
        self.elementPositions = []
        self.elementDimensions = []
        self.setElementAlignments(elementAlignments)
        self.setMinimalDimensions(minimalDimensions)
        self.setMaximalDimensions(maximalDimensions)
        self.setPos(pos)
        self.enabled = True
        self.parent = None
        self.sortOrder = sortOrder
        for element in contents:
            self.addElement(element)

        if parent:
            self.reparentTo(parent, sortOrder)
        return

    def destroy(self):
        GuiElement.destroy(self)
        for element in self.elements:
            if element is not None:
                element.destroy()

        self.elements = []
        self.elementPositions = []
        self.elementDimensions = []
        self.setElementAlignments = None
        self.enabled = True
        self.parent = None
        self.sortOrder = 0
        return

    def getElements(self):
        return self.elements

    def addElement(self, element):
        self.elements.append(element)
        return

    def addElements(self, elements):
        self.elements.extend(elements)
        return

    def removeElement(self, element):
        if element and element in self.elements:
            element.destroy()
            self.elements.remove(element)
            element = None
            self.update()
        return

    def removeAll(self):
        for element in self.elements:
            element.destroy()

        self.elements = []
        self.update()
        return

    def getDimensions(self):
        self.recalcMemberPositions()
        return self.dimensions

    def recalcMemberPositions(self):
        self.elementPositions = []
        self.elementDimensions = []
        dimensions = Vec3(self.border)
        maxSize = Vec3(0, 0, 0)
        wantSpace = False
        for (index, element) in enumerate(self.elements):
            if isinstance(element, weakref.ref):
                element = element()
            if element:
                elementDim = element.getDimensions()
                if elementDim is None:
                    elementDim = Vec3(0, 0, 0)
                elif not isinstance(elementDim, Vec3):
                    try:
                        elementDim = Vec3(elementDim[0], elementDim[1], elementDim[2])
                    except Exception:
                        elementDim = Vec3(0, 0, 0)
            else:
                elementDim = Vec3(0, 0, 0)
            self.elementDimensions.append(elementDim)
            maxSize = maxSize.fmax(elementDim)
            elementSize = elementDim.dot(self.directionVector)
            self.elementPositions.append(Vec3(dimensions))
            if elementSize > 0:
                dimensions += self.directionVector * elementSize
                if wantSpace == True:
                    dimensions += self.spacing
                    self.elementPositions[-1] += self.spacing
                wantSpace = True

        dimensions += self.border
        self.dimensions = dimensions.fmax(maxSize)
        if self.minimalDimensions:
            self.dimensions = self.dimensions.fmax(self.minimalDimensions)
        if self.maximalDimensions:
            self.dimensions = self.dimensions.fmin(self.maximalDimensions)
        self.dimensions = Vec3(ceil(self.dimensions[0]), ceil(self.dimensions[1]), ceil(self.dimensions[2]))
        return

    def setPos(self, pos):
        self.pos = Vec3(ceil(pos[0]), ceil(pos[1]), ceil(pos[2]))
        return

    def setMinimalDimensions(self, minimalDimensions):
        self.minimalDimensions = minimalDimensions
        return

    def setMaximalDimensions(self, maximalDimensions):
        self.maximalDimensions = maximalDimensions
        return

    def reparentTo(self, parent, sortOrder=None):
        self.parent = parent
        if sortOrder is not None:
            self.sortOrder = sortOrder
        self.recalcMemberPositions()
        if self.elementAlignments:
            for (element, pos, dimensions, alignVector) in zip(self.elements, self.elementPositions, self.elementDimensions, self.elementAlignments):
                if element:
                    directionVector = Vec3(alignVector)
                    directionVector.normalize()
                    align = alignVector * (self.dimensions - dimensions).dot(directionVector)
                    pos = pos - directionVector * pos.dot(directionVector)
                    self.setElementPos(element, self.pos, pos, align)
                    element.reparentTo(parent, self.sortOrder)

        else:
            directionVector = Vec3(self.alignVector)
            directionVector.normalize()
            for (element, pos, dimensions) in zip(self.elements, self.elementPositions, self.elementDimensions):
                if element:
                    align = self.alignVector * (self.dimensions - dimensions).dot(directionVector)
                    self.setElementPos(element, self.pos, pos, align)
                    element.reparentTo(parent, self.sortOrder)

        return

    def update(self):
        if self.parent is not None and self.sortOrder is not None:
            self.reparentTo(self.parent, self.sortOrder)
        return

    def setElementPos(self, element, groupPos, elementPos, elementAlign):
        newPos = groupPos + elementPos + elementAlign
        element.setPos(Vec3(ceil(newPos[0]), ceil(newPos[1]), ceil(newPos[2])))
        return

    def enable(self):
        self.enabled = True
        for element in self.elements:
            element.enable()

        return

    def disable(self):
        self.enabled = False
        for element in self.elements:
            element.disable()

        return

    def isEnabled(self):
        return self.enabled

    def show(self):
        for element in self.elements:
            element.show()

        return

    def hide(self):
        for element in self.elements:
            element.hide()

        return

    def stash(self):
        for element in self.elements:
            element.stash()

        return

    def unstash(self):
        for element in self.elements:
            element.unstash()

        return

    def setAlign(self, align):
        self.alignVector = self.__class__.Alignment.get(align, Vec3(0, 0, 0))
        return

    def setElementAlignments(self, alignments):
        if alignments:
            self.elementAlignments = []
            for align in alignments:
                self.elementAlignments.append(self.__class__.Alignment.get(align, Vec3(0, 0, 0)))

        else:
            self.elementAlignments = None
        return

    def setBorder(self, border):
        self.border = self.directionVector * border
        return

    def getBorder(self):
        return self.directionVector.dot(self.border)

    def setSpacing(self, spacing):
        self.spacing = self.directionVector * spacing
        return

    def getSpacing(self):
        return self.directionVector.dot(self.spacing)


# return  # was bare module-level return

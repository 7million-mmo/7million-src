# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\BagGroup.pyo
# Compiled at: 2009-12-01 03:22:30
from math import ceil
from panda3d.core import Vec3
from proto.gui.Group import _Group

class BagGroup(_Group):

    def __init__(self, maxHeight, border, spacing, contents=[], name=None, parent=None, pos=Vec3(0, 0, 0), sortOrder=0):
        self.maxHeight = maxHeight
        self.directionVector = Vec3(1, 0, 1)
        _Group.__init__(self, name, border, spacing, contents, parent, pos, sortOrder, None, None, None)
        return

    def recalcMemberPositions(self):
        self.elementPositions = []
        self.elementDimensions = []
        self.alignVector = Vec3(0, 0, 0)
        dimensions = Vec3(-self.border)
        maxSize = Vec3(0, 0, 0)
        maxSizeColumn = Vec3(0, 0, 0)
        wantSpace = False
        for (index, element) in enumerate(self.elements):
            if element:
                elementDim = element.getDimensions()
            else:
                elementDim = Vec3(0, 0, 0)
            self.elementDimensions.append(elementDim)
            maxSize = maxSize.fmax(elementDim)
            elementYSize = elementDim[2]
            if elementYSize > 0:
                dimensions -= Vec3(0, 0, elementYSize)
                if wantSpace == True:
                    dimensions -= Vec3(0, 0, self.spacing[2])
                wantSpace = True
                if dimensions[2] < -self.maxHeight:
                    dimensions = Vec3(dimensions[0] - maxSizeColumn[0] - self.spacing[0], 0, -self.border[2] - elementYSize)
                    maxSizeColumn = Vec3(0, 0, 0)
                else:
                    maxSizeColumn = maxSizeColumn.fmax(elementDim)
            self.elementPositions.append(Vec3(dimensions) - Vec3(elementDim[0], 0, 0))

        dimensions += self.border
        self.dimensions = dimensions.fmax(maxSize)
        self.dimensions = Vec3(ceil(self.dimensions[0]), ceil(self.dimensions[1]), ceil(self.dimensions[2]))
        return


# return  # was bare module-level return

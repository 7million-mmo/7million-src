# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\ArraySelector.pyo
# Compiled at: 2009-12-01 03:22:38


class ArraySelector:
    arrayTypes = [
     [
      (0, 0)],
     [
      (-1, 0), (0, 0), (1, 0)],
     [
      (0, -1), (0, 0), (0, 1)],
     [
      16, 17, 18, 19, 20],
     [
      21, 22, 23, 24, 25, 26, 27, 28, 29],
     [
      30, 31, 32, 33, 34, 35, 36, 37, 38],
     [
      39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51], [x for x in range(-2, 3) for y in range(-2, 3)]]

    def __init__(self, cellCountX, cellCountY):
        self.cellCountX = cellCountX
        self.cellCountY = cellCountY
        return

    def getMaxSelectionsSize(self):
        return len(ArraySelector.arrayTypes[7])

    def getSelectionList(self, arrayTypeId, selPosX, selPosY):
        ret = []
        if arrayTypeId >= 0 and arrayTypeId < len(ArraySelector.arrayTypes):
            for relativeIdx in ArraySelector.arrayTypes[arrayTypeId]:
                curPosX = selPosX + relativeIdx[0]
                curPosY = selPosY + relativeIdx[1]
                if curPosX >= 0 and curPosX < self.cellCountX and curPosY >= 0 and curPosY < self.cellCountY:
                    curPos = curPosX + curPosY * self.cellCountX
                    ret.append(curPos)

        return ret


# return  # was bare module-level return

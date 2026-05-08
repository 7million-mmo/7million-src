# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\CreateScrollableListMixin.pyo
# Compiled at: 2009-12-01 03:22:30


class CreateScrollableListMixin:

    def __init__(self):
        self.setScrolledElementHeight(0)
        return

    def createScrollableList(self, scrollWindowName, vGroupName):
        vGroup = self.getElementByName(vGroupName)
        scrollWindow = self.getElementByName(scrollWindowName)
        if vGroup and scrollWindow:
            vGroup.removeAll()
            newElements = self.createScrollElements(scrollWindow.scrolledFrame['frameSize'])
            for element in newElements:
                vGroup.addElement(element)

            vGroup.update()
            scrollWindow.scrolledFrame.updateCanvasSize(vGroup.getDimensions())
            scrollWindow.update()
        return

    def createScrollElements(self, scrolledFrameSize):
        return []

    def setScrolledElementHeight(self, data):
        self.scrolledElementHeight = data
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\globalObjects.pyo
# Compiled at: 2009-12-01 03:22:38
from panda3d.core import Vec3, NodePath
sectorRegistry = None
layout2d = None
topLeft4by3 = None
topLeft = None
topCenter = None
topRight = None
bottomLeft = None
bottomCenter = None
bottomRight = None
center = None
chatParent = None
unitFrameParent = None
miniGameParent = None
textAreaParent = None
dressingRoomParent = None
itemFactory = None
pickerUpdater = None
tooltipFactory = None
itemSlotFactory = None
iconResourceManager = None
defaultIconsResourceManager = None

def getLayout2D():
    global layout2d
    from proto.gui.Layout2D import Layout2D
    if layout2d is None:
        layout2d = Layout2D()
    return layout2d


def getTopLeft4by3():
    global topLeft4by3
    from proto.gui.Layout2D import TopLeft4by3
    if topLeft4by3 is None:
        topLeft4by3 = TopLeft4by3(getLayout2D())
    return topLeft4by3


def _getRelative(nodePath, position, name, sortOrder=0):
    if nodePath is None:
        from proto.gui.Layout2D import R2DRelativePosition
        nodePath = R2DRelativePosition(getLayout2D(), position, getTopLeft4by3(), name, sortOrder)
    return nodePath


def getTopLeft():
    global topLeft
    topLeft = _getRelative(topLeft, Vec3(-1, 0, 1), 'TopLeft', -4)
    return topLeft


def getTopCenter():
    global topCenter
    topCenter = _getRelative(topCenter, Vec3(0, 0, 1), 'TopCenter', -5)
    return topCenter


def getTopRight():
    global topRight
    topRight = _getRelative(topRight, Vec3(1, 0, 1), 'TopRight')
    return topRight


def getBottomLeft():
    global bottomLeft
    bottomLeft = _getRelative(bottomLeft, Vec3(-1, 0, -1), 'BottomLeft')
    return bottomLeft


def getBottomCenter():
    global bottomCenter
    bottomCenter = _getRelative(bottomCenter, Vec3(0, 0, -1), 'BottomCenter')
    return bottomCenter


def getBottomRight():
    global bottomRight
    bottomRight = _getRelative(bottomRight, Vec3(1, 0, -1), 'BottomRight')
    return bottomRight


def getCenter():
    global center
    center = _getRelative(center, Vec3(0, 0, 0), 'Center')
    return center


def getChatParent():
    global chatParent
    chatParent = _getRelative(chatParent, Vec3(-1, 0, -1), 'chatParent', -5)
    return chatParent


def getUnitFrameParent():
    global unitFrameParent
    unitFrameParent = _getRelative(unitFrameParent, Vec3(-1, 0, 1), 'unitFrameParent', -5)
    return unitFrameParent


def getMiniGameParent():
    global miniGameParent
    miniGameParent = _getRelative(miniGameParent, Vec3(0, 0, 0), 'minigameParent', -3)
    return miniGameParent


def getTextAreaParent():
    global textAreaParent
    textAreaParent = _getRelative(textAreaParent, Vec3(0, 0, 1), 'textAreaParent', 4)
    return textAreaParent


def resetDressingRoomParent():
    global dressingRoomParent
    dressingRoomParent.reparentTo(getTopLeft())
    dressingRoomParent.setPos(20, 0, 160)
    return


def getDressingRoomParent():
    global dressingRoomParent
    if dressingRoomParent is None:
        dressingRoomParent = NodePath('dressingRoomParent')
    resetDressingRoomParent()
    return dressingRoomParent


def getPickerUpdater():
    global pickerUpdater
    if pickerUpdater is None:
        from proto.engine.PickerUpdater import PickerUpdater
        pickerUpdater = PickerUpdater()
    return pickerUpdater


def destroyPickerUpdater():
    global pickerUpdater
    pickerUpdater.destroy()
    pickerUpdater = None
    return


def getPicker():
    return getPickerUpdater().getPicker()


def getTooltipFactory():
    global tooltipFactory
    if not tooltipFactory:
        from client.libs.gui.gamegui.TooltipFactory import TooltipFactory
        tooltipFactory = TooltipFactory('data/config/tooltipFactory.ini')
    return tooltipFactory


def getItemSlotFactory():
    global itemSlotFactory
    if not itemSlotFactory:
        from client.libs.gui.gamegui.ItemSlotFactory import ItemSlotFactory
        itemSlotFactory = ItemSlotFactory()
    return itemSlotFactory


def getIconResourceManager():
    global iconResourceManager
    if not iconResourceManager:
        from client.libs.gui.IconResourceManager import IconResourceManager
        iconResourceManager = IconResourceManager('data/config/iconResourceManager.ini')
    return iconResourceManager


def getDefaultIconsResourceManager():
    global defaultIconsResourceManager
    if not defaultIconsResourceManager:
        from client.libs.gui.IconResourceManager import IconResourceManager
        defaultIconsResourceManager = IconResourceManager('data/config/iconResourceManager_defaultIcons.ini')
    return defaultIconsResourceManager


# return  # was bare module-level return

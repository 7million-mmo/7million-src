# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\IconResourceManager.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from direct.gui.DirectGui import DirectFrame
from panda3d.core import NodePath
from proto.framework.Configurable import Configurable
from proto.gui.OrderedGeom import OrderedGeom
from client.libs.network.ProtocolDatatypes import ResourceID
from client.libs.utilities import getCorrectedPath

class IconResourceManager(Configurable, dict):

    def __init__(self, configPath):
        self.defaultIcon = None
        self.useResourceIDsAsString = False
        self.mapping = None
        Configurable.__init__(self, configPath)
        self.initialize()
        self.parseResourceIDs()
        return

    def getIcon(self, resourceID):
        icon = NodePath('')
        if self.defaultIcon:
            self.defaultIcon.instanceTo(icon)
        if resourceID in self:
            index = self[resourceID]
            if self.mapping and self.mapping.textures:
                if self.mapping.textures.getNumChildren() > 0:
                    if self.mapping.textures.getChild(0).getNumChildren() > index:
                        self.mapping.textures.getChild(0).getChild(index).instanceTo(icon)
        else:
            logging.warning('Icon Resource ID unknown: %s', resourceID)
        return icon

    def parseResourceIDs(self):
        if self.mapping:
            if self.mapping.idData is not None:
                for (key, value) in self.mapping.idData.items():
                    if self.useResourceIDsAsString:
                        self[str(key)] = value
                    else:
                        self[ResourceID(key)] = value

        return

    def setDefaultIcon(self, configPath):
        self.defaultIcon = OrderedGeom(getCorrectedPath(self, configPath)).geom
        return

    def setUseResourceIDsAsString(self, data):
        self.useResourceIDsAsString = data
        return

    def setMapping(self, configPath):
        self.mapping = IconMapping(getCorrectedPath(self, configPath))
        return


class IconMapping(Configurable):

    def __init__(self, configPath):
        self.textures = None
        self.idData = None
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def setIconTextureModels(self, filePath):
        try:
            self.textures = loader.loadModel(filePath)
        except IOError:
            self.textures = None

        return

    def loadResourceIDsData(self, data):
        self.idData = data
        return


# return  # was bare module-level return

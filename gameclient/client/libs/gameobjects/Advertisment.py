# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gameobjects\Advertisment.pyo
# Compiled at: 2009-12-01 03:22:34
from panda3d.core import Texture, DepthOffsetAttrib
from proto.libs.massive.AdClient import AdClient
from proto.engine.Entity import Entity
from client.libs.gameobjects.GameObject import GameObject

class Advertisment(GameObject):

    def __init__(self, configPath):
        self.defaultTexture = None
        GameObject.__init__(self, configPath)
        self.subscriber = None
        return

    def seralizeConfiguration(self):
        data = Entity.seralizeConfiguration(self)
        return data

    def destroy(self):
        if self.subscriber:
            self.subscriber.destroy()
            self.subscriber = None
        GameObject.destroy(self)
        return

    def afterModelLoaded(self):
        self.setAttrib(DepthOffsetAttrib.make(16))
        if self.defaultTexture is not None:
            self.setTexture(self.defaultTexture, 2)
        adClient = AdClient.getGlobalPtr()
        if adClient:
            self.subscriber = None
            self.subscriber = adClient.newSubscriber3D(self, True)
        else:
            self.subscriber = None
        return

    def beforeModelUnload(self):
        if self.subscriber:
            self.subscriber.destroy()
            self.subscriber = None
        return

    def setDefaultTexture(self, textureName):
        try:
            self.defaultTexture = loader.loadTexture(textureName)
        except IOError:
            self.defaultTexture = None

        return


# return  # was bare module-level return

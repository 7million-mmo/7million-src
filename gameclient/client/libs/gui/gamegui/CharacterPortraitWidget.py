# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\CharacterPortraitWidget.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from panda3d.core import Point2, Vec3, Vec4, TransparencyAttrib, NodePath, CardMaker
from direct.actor.Actor import Actor
from proto.engine.LightSet import LightSet
from client.libs.gui.gamegui.AttributeStateIcon import AttributeStateIcon

class CharacterPortraitWidget(AttributeStateIcon):

    def __init__(self, character=None, name=None, configPath='', **kwds):
        self.bufferResolution = (128, 128)
        self.cardSize = Vec4(0, 128, 128, 0)
        self.cameraPos = Vec3(0, 0, 0)
        self.cameraScale = Vec3(1, 1, 1)
        self.stateName = 'playerAvatar'
        self.poseAnim = 'idle'
        self.jointName = ''
        self.lightSet = None
        self.bufferClearColor = Vec4(0, 0, 0, 0)
        self.renderEveryFrame = False
        self.createCustomizeableAvatar = False
        AttributeStateIcon.__init__(self, name, configPath, **kwds)
        self.initialiseoptions(CharacterPortraitWidget)
        self.setTransparency(TransparencyAttrib.MAlpha)
        cm = CardMaker('cardMaker')
        cm.setFrame(self.cardSize)
        cm.setUvRange(Point2(0, 0), Point2(1, 1))
        self.card = NodePath(cm.generate())
        self.stateDict[self.stateName] = (self.card,)
        self.offscreenCamera = None
        self.actor = None
        self.actorNP = None
        self.offscreenBuffer = None
        self.offscreenRenderTarget = None
        self.renderPortrait(character)
        return

    def destroy(self):
        self.tearDownRendering()
        AttributeStateIcon.destroy(self)
        return

    def update(self, state):
        if hasattr(state, 'getAvatar'):
            self.renderPortrait(state)
        else:
            AttributeStateIcon.update(self, state)
        self.initialiseoptions(CharacterPortraitWidget)
        return

    def renderPortrait(self, character):
        if not self.renderEveryFrame:
            self.tearDownRendering()
        if character is not None:
            if character.isRendered():
                if character.getAvatar() and character.getAvatarCustomized():
                    self.offscreenBuffer = base.win.makeTextureBuffer('OffscreenBuffer', int(self.bufferResolution[0]), int(self.bufferResolution[1]))
                    self.offscreenBuffer.setSort(-100)
                    if not self.renderEveryFrame:
                        self.offscreenBuffer.setOneShot(True)
                    self.offscreenBuffer.setClearColor(self.bufferClearColor)
                    self.offscreenRenderTarget = self.offscreenBuffer.getTexture()
                    self.offscreenCamera = base.makeCamera(self.offscreenBuffer)
                    if self.createCustomizeableAvatar:
                        self.actor = character.createAvatarForPlayerCharacter(self.__avatarCustomizedCallback)
                    else:
                        self.actor = Actor(other=character.getAvatar())
                    if self.actor is not None:
                        self.actorNP = NodePath('')
                        self.actor.findAllMatches('**/+TextNode').detach()
                        self.actor.loop(self.poseAnim)
                        self.actor.reparentTo(self.actorNP)
                        if self.lightSet:
                            self.lightSet.activate(self.actor)
                        self.offscreenCamera.node().setScene(self.actorNP)
                        self.offscreenCamera.reparentTo(self.actorNP)
                        self.offscreenCamera.setPos(self.cameraPos)
                        self.offscreenCamera.setScale(self.cameraScale)
                        joint = self.actor.exposeJoint(None, 'modelRoot', self.jointName)
                        if joint:
                            self.offscreenCamera.lookAt(joint)
                    self.card.setTexture(self.offscreenRenderTarget)
                    self.update(self.stateName)
                    self.renderEveryFrame or taskMgr.doMethodLater(1, self.tearDownRendering, 'tearDownRendering')
            else:
                sex = character.getCharacterSex()
                if sex:
                    self.update(sex)
                else:
                    self.update('male')
        else:
            self.update('male')
        return

    def __avatarCustomizedCallback(self, customizeable):
        if self.actor is not None:
            self.actor.loop(self.poseAnim)
        return

    def tearDownRendering(self, *args):
        if self.offscreenCamera:
            self.offscreenCamera.removeNode()
        if self.actor is not None:
            if self.lightSet:
                self.lightSet.deactivate(self.actor)
            self.actor.cleanup()
            self.actor.removeNode()
        if self.actorNP is not None:
            self.actorNP.removeNode()
        if self.offscreenBuffer:
            base.graphicsEngine.removeWindow(self.offscreenBuffer)
        self.offscreenCamera = None
        self.actor = None
        self.offscreenBuffer = None
        self.offscreenRenderTarget = None
        return

    def rotateActor(self, angle, relative=True):
        if self.actor is not None:
            if relative:
                h = self.actor.getH()
                h = h + angle
            else:
                h = angle
            self.actor.setH(h)
        else:
            logging.warning('CharacterPortraitWidget: attempt to rotate Actor that has not been set yet.')
        return

    def dressSet(self, clothingIDs):
        if self.actor is not None:
            if self.createCustomizeableAvatar:
                self.actor.dressSet(clothingIDs)
            else:
                logging.warning('CharacterPortraitWidget: attempt to dress Actor, but Actor was not configured to be customizable in .ini file')
        else:
            logging.warning('CharacterPortraitWidget: attempt to dress Actor that has not been set yet.')
        return

    def setClothingSet(self, clothingIDs):
        if self.actor is not None:
            if self.createCustomizeableAvatar:
                self.actor.setClothingSet(clothingIDs)
            else:
                logging.warning('CharacterPortraitWidget: attempt to dress Actor, but Actor was not configured to be customizable in .ini file')
        else:
            logging.warning('CharacterPortraitWidget: attempt to dress Actor that has not been set yet.')
        return

    def setActive(self, active):
        if self.renderEveryFrame and self.offscreenBuffer is not None:
            self.offscreenBuffer.setActive(active)
        return

    def setBufferResolution(self, data):
        self.bufferResolution = data
        return

    def setCardSize(self, data):
        self.cardSize = data
        return

    def setCameraPos(self, data):
        self.cameraPos = data
        return

    def setCameraScale(self, data):
        self.cameraScale = data
        return

    def setStateName(self, data):
        self.stateName = data
        return

    def setPoseAnim(self, data):
        self.poseAnim = data
        return

    def setJointName(self, data):
        self.jointName = data
        return

    def setBufferClearColor(self, data):
        self.bufferClearColor = data
        return

    def setLightSet(self, configPath):
        self.lightSet = LightSet(configPath)
        return

    def setRenderEveryFrame(self, data):
        self.renderEveryFrame = data
        return

    def setCreateCustomizeableAvatar(self, data):
        self.createCustomizeableAvatar = data
        return


# return  # was bare module-level return

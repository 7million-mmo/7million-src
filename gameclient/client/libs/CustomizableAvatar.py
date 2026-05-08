# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\CustomizableAvatar.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from panda3d.core import Vec3, NodePath
from direct.interval.IntervalGlobal import Sequence, Wait, Func
from direct.actor.Actor import Actor
from proto.game.Avatar import Avatar
from proto.engine.Customizable import Customizable
from proto.engine.BlobShadow import BlobShadow
from proto.engine.SoundSource import SoundSource
from proto.framework.Singleton import Singleton
from proto.framework.Configurable import Configurable
from proto.framework.utilities import BACKGROUND_THREAD_NAME
from proto.framework.ControllerChainMixIn import ControllerChainMixIn
from proto.controllers.AvatarController import AvatarController
from proto.framework.Runnable import Runnable
from client.libs.TextBillboard import TextBillboard

class BillboardHeight(Configurable):

    def __init__(self, configPath):
        self.setPosition(Vec3(0, 0, 4.3))
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def setPosition(self, value):
        self.position = value
        return

    def getPosition(self):
        return self.position


class ConfigureModelLoader(Configurable):

    def __init__(self, path, customizebleAvatar=None):
        self.customizebleAvatar = customizebleAvatar
        self.numStepsToIgnore = 1
        Configurable.__init__(self, path)
        return

    def destroy(self):
        self.customizebleAvatar = None
        return

    def setNumStepsToIgnore(self, data):
        customizebleAvatar = getattr(self, 'customizebleAvatar', None)
        if customizebleAvatar is not None:
            customizebleAvatar.numStepsToIgnore = data
        else:
            self.numStepsToIgnore = data
        return

    def loadSoundData(self, data):
        customizebleAvatar = getattr(self, 'customizebleAvatar', None)
        for (name, val) in list(data.items()):
            if name.endswith('StepTimes'):
                if customizebleAvatar:
                    customizebleAvatar.soundStepTimes[name[:-9]] = val
                else:
                    self.soundStepTimes[name[:-9]] = val
            elif name.endswith('Step'):
                if customizebleAvatar:
                    customizebleAvatar.addSound(name[:-4], val)
                else:
                    self.addSound(name[:-4], val)
            else:
                logging.warning('unexpected sound entry %s in %s', name, self.path)

        return


class EmptyAvatar(NodePath, ControllerChainMixIn, Runnable):

    def __init__(self, controllerConfigPath, nodePathToControl=None):
        if nodePathToControl == None:
            nodePathToControl = self
        self._nodePathToControl = nodePathToControl
        self.controller = None
        NodePath.__init__(self, 'EmptyAvatar')
        Runnable.__init__(self, priority=5)
        self.configureController(controllerConfigPath)
        self.billboardPosition = Vec3(0, 0, 4)
        return

    def getNameBillboard(self):
        return

    def destroy(self):
        if self.controller:
            self.controller.destroy()
        self.controller = None
        self._nodePathToControl = None
        self.deactivate()
        NodePath.removeNode(self)
        return

    def activate(self):
        if not self.isActivated():
            if self.controller:
                self.controller.foreachCall('activate')
        return Runnable.activate(self)

    def deactivate(self):
        if self.isActivated():
            if self.controller:
                self.controller.foreachCall('deactivate')
            self.stop()
        return Runnable.deactivate(self)

    def tick(self, dt):
        if self.controller:
            self.updateController(self._nodePathToControl, dt)
        return

    def getController(self):
        return self.controller

    def loop(self, *args):
        return

    def play(self, *args):
        return

    def stop(self, *args):
        return

    def playEmote(self, *args):
        return

    def getEmotes(self):
        return []

    def configureController(self, configPath=None):
        if configPath is None and hasattr(self, 'path'):
            configPath = self.path
        configuration = Configurable(configPath)
        controller = self.setupControllerChain(configuration.pop('controller'), configPath)
        if isinstance(controller, AvatarController) or controller is None:
            self.controller = controller
        else:
            logging.error('Avatar.configureController: controller not inherited by AvatarController (%s)', controller.__class__.__name__)
            self.controller = None
        return

    def updateController(self, nodePath, dt):
        if self.controller and nodePath:
            np = self.controller.update(nodePath, dt)
            nodePath.setQuat(np.getQuat())
            nodePath.setPos(np.getPos())
        return


class CustomizableAvatar(ConfigureModelLoader, Avatar, Customizable, SoundSource):

    def __init__(self, avatarConfigPath, controllerConfigPath, billboardConfigPath, billboardHeightConfigPath, nodePathToControl=None):
        logging.debug('Creating an CustomizableAvatar with these ini files: %s, %s, %s, %s', avatarConfigPath, controllerConfigPath, billboardConfigPath, billboardHeightConfigPath)
        if nodePathToControl == None:
            nodePathToControl = self
        self._nodePathToControl = nodePathToControl
        self.soundInterval = None
        self.soundStepTimes = {}
        self.currentIgnoreSteps = 0
        self.numStepsToIgnore = 1
        self.doSounds = False
        Avatar.__init__(self, avatarConfigPath)
        Customizable.__init__(self, self.modelPath)
        self.configureController(controllerConfigPath)
        self._nameBillboard = None
        if billboardConfigPath:
            self._nameBillboard = TextBillboard(billboardConfigPath, self)
        self.updateBillboardHeight(billboardHeightConfigPath)
        self.setColor(1, 1, 1, 1)
        return

    def copyTo(self, newParent, sort=0):
        return Actor.copyTo(self, newParent, sort)

    def reparentTo(self, newParent, sort=0):
        return Actor.reparentTo(self, newParent, sort)

    def instanceTo(self, newParent, sort=0):
        return Actor.instanceTo(self, newParent, sort)

    def __getModelForFlattening(self):
        animatedModel = self.find('**/+Character')
        if not animatedModel.isEmpty():
            animatedModel.findAllMatches('**/@@*').detach()
            return animatedModel
        return

    def flattenStrong(self):
        animatedModel = self.__getModelForFlattening()
        if animatedModel is not None:
            animatedModel.flattenStrong()
        return

    def asyncFlattenStrong(self, callback=None):
        animatedModel = self.__getModelForFlattening()
        if animatedModel is not None:
            # Panda3D's Loader.asyncFlattenStrong doesn't accept
            # ``taskChainName`` (that arg only exists on the older
            # in-house Loader wrapper). Drop it for modern Panda.
            loader.asyncFlattenStrong(animatedModel, callback=callback)
        return

    def setDoSounds(self, value):
        self.doSounds = value
        return

    def updateBillboardHeight(self, billboardHeightConfigPath):
        if billboardHeightConfigPath:
            billboardHeight = BillboardHeight(billboardHeightConfigPath)
            self.billboardPosition = billboardHeight.getPosition()
            if self._nameBillboard:
                self._nameBillboard.setPosition(billboardHeight.getPosition())
        return

    def getNameBillboard(self):
        return self._nameBillboard

    def destroy(self):
        self.__stopStepSoundInterval()
        self.deactivate()
        self.removeAllSounds()
        Avatar.destroy(self)
        Customizable.destroy(self)
        self._nameBillboard = None
        self._nodePathToControl = None
        return

    def tick(self, dt):
        if self.controller:
            self.updateController(self._nodePathToControl, dt)
        return

    def configureModel(self, modelConfigPath):
        c = ConfigureModelLoader(modelConfigPath, self)
        modelPath = c.pop('model')
        c.destroy()
        Avatar.stop(self, None)
        Avatar.clearPythonData(self)
        Avatar.flush(self)
        self.__stopStepSoundInterval()
        Avatar.reloadModel(self, modelPath)
        Customizable.__init__(self, modelConfigPath)
        if self._nameBillboard:
            self._nameBillboard.reparentTo(self)
        return

    def loop(self, animName):
        self.__setStepSoundInterval(animName)
        if self.soundInterval:
            self.soundInterval.loop()
        Avatar.loop(self, animName)
        return

    def play(self, animName):
        self.__setStepSoundInterval(animName)
        if self.soundInterval:
            self.soundInterval.start()
        Avatar.play(self, animName)
        return

    def __setStepSoundInterval(self, name):
        self.__stopStepSoundInterval()
        if self.doSounds:
            times = self.soundStepTimes.get(name, None)
            self.currentIgnoreSteps = self.numStepsToIgnore
            if times:
                self.soundInterval = Sequence(Wait(times[0]), Func(self.__playStepSound, name), Wait(times[1]), Func(self.__playStepSound, name), Wait(times[2]))
        return

    def __playStepSound(self, soundName):
        if self.currentIgnoreSteps <= 0:
            self.playSound(soundName)
        else:
            self.currentIgnoreSteps -= 1
        return

    def __stopStepSoundInterval(self):
        if self.soundInterval:
            if self.soundInterval.isPlaying():
                self.soundInterval.finish()
            self.soundInterval = None
        return

    def stop(self, animName=None, partName=None):
        self.__stopStepSoundInterval()
        Avatar.stop(self, animName, partName)
        return


class CustomizableAvatarNew(CustomizableAvatar):

    def __init__(self, avatarPrototype, controllerConfigPath, billboardConfigPath, billboardHeightConfigPath, creationCallback, nodePathToControl, initialDressSet):
        if nodePathToControl == None:
            nodePathToControl = self
        self._nodePathToControl = nodePathToControl
        self.__creationCallback = creationCallback
        self.__initialDressSet = initialDressSet
        self.soundInterval = None
        self.soundStepTimes = avatarPrototype.soundStepTimes
        self.currentIgnoreSteps = 0
        self.numStepsToIgnore = avatarPrototype.numStepsToIgnore
        self.doSounds = avatarPrototype.doSounds
        avatarPrototype.copySounds(self)
        Avatar.__init__(self, None)
        self.configureController(controllerConfigPath)
        self._nameBillboard = None
        if billboardConfigPath:
            self._nameBillboard = TextBillboard(billboardConfigPath, self)
        self.updateBillboardHeight(billboardHeightConfigPath)
        self.setColor(1, 1, 1, 1)
        avatarPrototype.makeCopyTo(self, copyControllerChain=False, callback=self.__dressAvatarInitially, taskChainName=BACKGROUND_THREAD_NAME)
        return

    def destroy(self):
        self.__creationCallback = None
        self._nodePathToControl = None
        self.__initialDressSet = []
        CustomizableAvatar.destroy(self)
        return

    def __dressAvatarInitially(self, avatar):
        Customizable.__init__(self, self.modelPath)
        self.dressSet(self.__initialDressSet, self.__creationCallback)
        self.__creationCallback = None
        self.__initialDressSet = []
        if self._nameBillboard:
            self._nameBillboard.reparentTo(self)
        return


# return  # was bare module-level return

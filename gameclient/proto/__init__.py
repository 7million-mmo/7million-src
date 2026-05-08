# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\__init__.pyo
# Compiled at: 2009-12-01 03:22:54


def __initProto():
    from proto.framework.ClassRegistry import ClassRegistry
    from proto.framework.ServiceManager import ServiceManager
    from proto.framework.ResourceManager import ResourceManager
    __classRegistry = ClassRegistry.instantiateSingleton()
    ServiceManager.instantiateSingleton()
    ResourceManager.instantiateSingleton()
    from proto.engine.CollisionSystem import CollisionSystem
    from proto.engine.CameraManager import CameraManager
    from proto.engine.SoundManager import SoundManager
    CollisionSystem.instantiateSingleton()
    CameraManager.instantiateSingleton()
    SoundManager.instantiateSingleton()
    from proto.engine.Scene import Scene
    from proto.engine.Light import Light
    __classRegistry.registerClass('Light', 'proto.engine.Light')
    __classRegistry.setClassMeta('Light', 'Scene.insert', Light.insert)
    __classRegistry.setClassMeta('Light', 'Scene.remove', Light.remove)
    from proto.engine.Fog import Fog
    __classRegistry.registerClass('Fog', 'proto.engine.Fog')
    __classRegistry.setClassMeta('Fog', 'Scene.insert', Fog.insert)
    __classRegistry.setClassMeta('Fog', 'Scene.remove', Fog.remove)
    __classRegistry.registerClass('World', 'proto.engine.World')
    __classRegistry.registerClass('StreamableWorld', 'proto.engine.StreamableWorld')
    __classRegistry.registerClass('Skybox', 'proto.engine.Skybox')
    __classRegistry.registerClass('Terrain', 'proto.engine.Terrain')
    __classRegistry.registerClass('StaticModel', 'proto.engine.StaticModel')
    __classRegistry.registerClass('StreamableStaticModel', 'proto.engine.StreamableStaticModel')
    __classRegistry.registerClass('AnimatedModel', 'proto.engine.AnimatedModel')
    __classRegistry.registerClass('TextureModel', 'proto.engine.TextureModel')
    __classRegistry.registerClass('Entity', 'proto.engine.Entity')
    __classRegistry.registerClass('LightSet', 'proto.engine.LightSet')
    __classRegistry.registerClass('Font', 'proto.engine.Font')
    __classRegistry.setClassMeta('Font', 'Scene.insert', Scene.insertEmpty)
    __classRegistry.registerClass('Avatar', 'proto.game.Avatar')
    __classRegistry.registerClass('MovementController', 'proto.controllers.MovementController')
    __classRegistry.registerClass('RestrictedMovementController', 'proto.controllers.RestrictedMovementController')
    from proto.controllers.JumpController import JumpController
    __classRegistry.registerClass('JumpController', 'proto.controllers.JumpController')
    __classRegistry.setClassMeta('JumpController', 'Controller.setup', JumpController.setupGroundCollision)
    from proto.controllers.FixedController import FixedController
    __classRegistry.registerClass('FixedController', 'proto.controllers.FixedController')
    __classRegistry.setClassMeta('FixedController', 'Controller.setup', FixedController.setTarget)
    from proto.controllers.CameraCollisionController import CameraCollisionController
    __classRegistry.registerClass('CameraCollisionController', 'proto.controllers.CameraCollisionController')
    __classRegistry.setClassMeta('CameraCollisionController', 'Controller.setup', CameraCollisionController.setTarget)
    __classRegistry.registerClass('FollowController', 'proto.controllers.FollowController')
    __classRegistry.registerClass('MouseRotationController', 'proto.controllers.MouseRotationController')
    __classRegistry.registerClass('SnapperController', 'proto.controllers.SnapperController')
    __classRegistry.registerClass('UndirectionalMovementController', 'proto.controllers.UndirectionalMovementController')
    from proto.controllers.AnimationController import AnimationController
    __classRegistry.registerClass('AnimationController', 'proto.controllers.AnimationController')
    __classRegistry.setClassMeta('AnimationController', 'Controller.setup', AnimationController.setup)
    from proto.controllers.AvatarController import AvatarController
    __classRegistry.registerClass('AvatarController', 'proto.controllers.AvatarController')
    __classRegistry.setClassMeta('AvatarController', 'Controller.setup', AvatarController.setup)
    return


__initProto()
# return  # was bare module-level return

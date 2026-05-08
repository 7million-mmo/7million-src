# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\__init__.pyo
# Compiled at: 2009-12-01 03:22:38


def __registerClientClasses():
    from proto.framework.ClassRegistry import ClassRegistry
    classRegistry = ClassRegistry.instantiateSingleton()
    classRegistry.registerClass('DetectMovementController', 'client.libs.DetectMovementController')
    classRegistry.registerClass('FollowMovementController', 'client.libs.FollowMovementController')
    from client.libs.NetworkedAvatarController import NetworkedAvatarController
    classRegistry.registerClass('NetworkedAvatarController', 'client.libs.NetworkedAvatarController')
    classRegistry.setClassMeta('NetworkedAvatarController', 'Controller.setup', NetworkedAvatarController.setup)
    classRegistry.registerClass('Camera', 'client.libs.gameobjects.Camera')
    classRegistry.registerClass('Advertisment', 'client.libs.gameobjects.Advertisment')
    classRegistry.registerClass('Container', 'client.libs.gameobjects.Container')
    classRegistry.registerClass('LightPoint', 'client.libs.gameobjects.LightPoint')
    classRegistry.registerClass('Mailbox', 'client.libs.gameobjects.Mailbox')
    classRegistry.registerClass('MiniGameTrigger', 'client.libs.gameobjects.MiniGameTrigger')
    classRegistry.registerClass('Obstacle', 'client.libs.gameobjects.Obstacle')
    classRegistry.registerClass('TutorialObject', 'client.libs.TutorialObject')
    classRegistry.registerClass('Portal', 'client.libs.gameobjects.Portal')
    classRegistry.registerClass('SpawnPoint', 'client.libs.gameobjects.SpawnPoint')
    classRegistry.registerClass('WayPoint', 'client.libs.gameobjects.WayPoint')
    classRegistry.registerClass('Sign', 'client.libs.gameobjects.Sign')
    classRegistry.registerClass('TextArea', 'client.libs.gui.gamegui.TextArea')
    classRegistry.registerClass('Chat', 'client.libs.Chat')
    classRegistry.registerClass('BejeweledGame', 'client.libs.minigames.codecracker.Bejeweled')
    classRegistry.registerClass('ElectricityGame', 'client.libs.minigames.electricity.Electricity')
    classRegistry.registerClass('InterfaceHackerGame', 'client.libs.minigames.interfacehacker.InterfaceHacker')
    classRegistry.registerClass('LockCrackerGame', 'client.libs.minigames.lockcracker.LockCracker')
    classRegistry.registerClass('SecurityHackerGame', 'client.libs.minigames.securityhacker.SecurityHacker')
    classRegistry.registerClass('lootblink', 'client.libs.particles.lootblink')
    classRegistry.registerClass('obstacleblink', 'client.libs.particles.obstacleblink')
    classRegistry.registerClass('protectedblink', 'client.libs.particles.protectedblink')
    classRegistry.registerClass('MGprotectedblink', 'client.libs.particles.MGprotectedblink')
    classRegistry.registerClass('MGblink', 'client.libs.particles.MGblink')
    return


__registerClientClasses()
# return  # was bare module-level return

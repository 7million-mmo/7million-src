# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\debugUtilities.pyo
# Compiled at: 2009-12-01 03:22:38
import os, logging, datetime
from panda3d.core import Vec3
from proto.engine.CameraManager import CameraManager
import client.libs.globalObjects as globalObjects
from client.libs.PlayerCharacterRegistry import PlayerCharacterRegistry, getOwnPlayer
from client.libs.CharacterConfiguration import writeCharacterConfiguration
try:
    from proto.game.AppEvents import AppEvents, appEvent
    AppEvents.instantiateSingleton()
except:

    def appEvent(msg, *args):
        return


def saveCurrentGameStatus(directory='gameStatus'):
    filenameBase = 'gameStatus.ini'
    path = os.path.join(directory, filenameBase)
    cnt = 1
    while os.path.exists(path):
        filename = filenameBase[:-4] + '_' + str(cnt) + '.ini'
        path = os.path.join(directory, filename)
        cnt = cnt + 1

    outFile = file(path, 'w')
    __saveCurrentGameStatus(outFile)
    outFile.close()
    logging.info("gameStatus saved to '%s'", path)
    return


def __saveCurrentGameStatus(outFile):
    outFile.write('#this file stores information of the current game status\n')
    outFile.write('#it can be loaded with the performance tester to analyse the performance in detail\n')
    now = datetime.datetime.now()
    outFile.write('#' + now.strftime('%y%m%d_%H%M%S') + '\n')
    outFile.write('\n')
    outFile.write('[Configuration]\n')
    __saveCurrentLoadedSectorData(outFile)
    __saveCurrentCamera(outFile)
    __saveCurrentPlayers(outFile)
    return


def __saveCurrentLoadedSectorData(outFile):
    currentSector = globalObjects.sectorRegistry.getCurrentSector()
    outFile.write('levelPath:' + currentSector.getLevelPath() + '\n')
    outFile.write('scenePath:' + currentSector.getScenePath() + '\n')
    ownPlayerCharacter = getOwnPlayer()
    if ownPlayerCharacter:
        pos = ownPlayerCharacter.getPos()
        outFile.write('streamingPosition: Vec(%f,%f,%f)\n' % (pos[0], pos[1], pos[2]))
    outFile.write('\n')
    return


def __saveCurrentCamera(outFile):
    fov = base.camLens.getFov()
    outFile.write('cameraFov: Vec(%f,%f)\n' % (fov.getX(), fov.getY()))
    outFile.write('cameraNear: %s\n' % base.camLens.getNear())
    outFile.write('cameraFar: %s\n' % base.camLens.getFar())
    pos = base.camera.getPos()
    hpr = base.camera.getHpr()
    outFile.write('cameraPos: Vec(%f,%f,%f)\n' % (pos.getX(), pos.getY(), pos.getZ()))
    outFile.write('cameraHpr: Vec(%f,%f,%f)\n' % (hpr.getX(), hpr.getY(), hpr.getZ()))
    outFile.write('\n')
    return


def __saveCurrentPlayers(outFile):
    pr = PlayerCharacterRegistry.getSingleton()
    if pr:
        for player in list(pr.values()):
            if player.isRendered():
                writeCharacterConfiguration(player, '%s_%s' % (player.getName().replace(' ', '_'), player.getObjectID()), outFile)

    return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\utilities.pyo
# Compiled at: 2009-12-01 03:22:38
import os, logging, glob
from proto.framework.ClassRegistry import ClassRegistry
from proto.framework.fileUtilities import fixPath
from client.libs.PlayerGang import PlayerGang
from client.libs.PlayerGroup import PlayerGroup

def getCorrectedPath(configurable, fromPath):
    if fromPath is not None and configurable.path is not None and fromPath.startswith('./'):
        return os.path.dirname(configurable.path) + fromPath[1:]
    else:
        return fromPath
    return


def assertID(ownID, targetID):
    if ownID == targetID:
        return True
    else:
        logging.error('ID mismatch: player character has %s, but has been called with message for %s', ownID, targetID)
        return False
    return


def isTeamMember(objectID):
    playerGroup = PlayerGroup.getSingleton()
    playerGang = PlayerGang.getSingleton()
    return playerGroup and playerGroup.alreadyInGroup(objectID) or playerGang and playerGang.alreadyInGroup(objectID)


def getSecondsAsFormatedTime(timeInSeconds):
    if timeInSeconds is None:
        return ''
    return '%d:%02d' % (timeInSeconds / 60, timeInSeconds % 60)


def firstCharacterToLowercase(s):
    return s[0].lower() + s[1:]


def registerParticleSystems(particleDir):
    particleSystems = set([name for name in glob.glob(os.path.join(particleDir, '*.py*'))]) - set(['__init__'])
    libPath = fixPath(particleDir).rstrip('/').replace('/', '.')
    cr = ClassRegistry.getSingleton()
    if cr:
        for name in particleSystems:
            cr.registerClass(name, libPath + '.' + name)

    else:
        logging.error('ClassRegistry not instantiated yet - no particles will be available')
    base.enableParticles()
    return


# return  # was bare module-level return

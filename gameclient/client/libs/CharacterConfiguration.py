# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\CharacterConfiguration.pyo
# Compiled at: 2009-12-01 03:22:38
from panda3d.core import Vec3
from proto.framework.Configurable import Configurable

class CharacterConfiguration(Configurable):

    def __init__(self, configPath, section):
        self.__characterType = 0
        self.__objectID = 0
        self.__pos = Vec3(0, 0, 0)
        self.__inmutableEquipment = [1, 1, 1, 1, 1]
        self.__characterClass = 'own'
        self.__equipment = '[(0,0), (0,0), (0,0), (0,0), (0,0), (0,0), (0,0), (0,0), (0,0), (0,0)]'
        self.__heading = 0
        Configurable.__init__(self, configPath, section=section)
        self.initialize()
        return

    def setCharacterType(self, value):
        self.__characterType = value
        return

    def getCharacterType(self):
        return self.__characterType

    def setObjectID(self, value):
        self.__objectID = value
        return

    def getObjectID(self):
        return self.__objectID

    def setPos(self, value):
        self.__pos = value
        return

    def getPos(self):
        return self.__pos

    def setInmutableEquipment(self, value):
        self.__inmutableEquipment = value
        return

    def getInmutableEquipment(self):
        return self.__inmutableEquipment

    def setCharacterClass(self, value):
        self.__characterClass = value
        return

    def getCharacterClass(self):
        return self.__characterClass

    def setEquipment(self, value):
        self.__equipment = value
        return

    def getEquipment(self):
        return self.__equipment

    def setHeading(self, value):
        self.__heading = value
        return

    def getHeading(self):
        return self.__heading


def writeCharacterConfiguration(character, sectionName, file):
    template = '[%(section)s]\nobjectID: %(objectID)s\ncharacterClass: %(characterClass)s\ncharacterType: %(characterType)s\nequipment: %(equipment)s\ninmutableEquipment: %(inmutableEquipment)s\npos: Vec(%(x)f,%(y)f,%(z)f)\nheading: %(h)f\n\n'
    fillIn = {'section': sectionName}
    fillIn['objectID'] = character.getObjectID()
    fillIn['characterClass'] = character.getCharacterClass()
    fillIn['characterType'] = character.getCharacterType()
    fillIn['equipment'] = "'[%s]'" % (',').join([e for e in character.getEquipment()])
    fillIn['inmutableEquipment'] = '[%s]' % (',').join([_[2] for e in character.getInmutableEquipment()])
    pos = character.getPos()
    fillIn['x'] = pos.getX()
    fillIn['y'] = pos.getY()
    fillIn['z'] = pos.getZ()
    fillIn['h'] = character.getH()
    file.write(template % fillIn)
    return


# return  # was bare module-level return

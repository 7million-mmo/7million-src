# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\TimeTest.pyo
# Compiled at: 2009-12-01 03:22:38
import sys, csv, time
from panda3d.core import Vec3, Point3
from direct.interval.IntervalGlobal import Sequence, Func, LerpPosInterval, Wait
from proto.framework.Configurable import Configurable
from proto.framework.Runnable import Runnable
from proto.framework.pcast import cast
from client.libs.network.ProtocolDatatypes import ResourceID, Position, Heading, ObjectID, Byte, Transform, Boolean, FaceID
from client.libs.network.ProtocolDatatypes import SkinID, HairID, BeardID, SideburnsID, HeadEquip, ShirtEquip, PulloverEquip
from client.libs.network.ProtocolDatatypes import JacketEquip, HandsEquip, LegsEquip, SocksEquip, ShoesEquip, Accessory1Equip, Accessory2Equip
from client.libs.network.Protocol import OC_NPC, bodyTypeToString
from client.libs.CharacterConfiguration import CharacterConfiguration
from client.libs.PlayerCharacterRegistry import getOwnPlayer
from client.libs.PlayerCharacterFactory import PlayerCharacterFactory

class TimeTest(Configurable, Runnable):

    def __init__(self, configPath):
        self.__sector = None
        self.__outputFile = 'timetest.csv'
        self.__initialWait = 0
        self.__waypoints = []
        self.__npcs = []
        self.__name = ''
        self.__objectID = 0
        self.__characterClass = 'own'
        self.__characterType = 'male_normal'
        self.__equipment = []
        self.__inmutableEquipment = []
        self.__pos = Vec3(0, 0, 0)
        self.__heading = 0
        self.__timepassed = 0.0
        self.__totaltime = 0.0
        self.__frames = 0
        self.__totalframes = 0
        self.__performance = []
        self.__shallExit = False
        Configurable.__init__(self, configPath)
        self.initialize()
        Runnable.__init__(self)
        self.__currentWaypoint = 0
        return

    def activate(self):
        pcf = PlayerCharacterFactory.getSingleton()
        stringToBodyType = dict(zip(list(bodyTypeToString.values()), list(bodyTypeToString.keys())))
        player = getOwnPlayer()
        if pcf:
            for charConfig in self.__npcs:
                objectID = ObjectID(charConfig.getObjectID())
                char = pcf.addPlayerCharacter(objectID, Byte(OC_NPC), Transform(charConfig.getPos(), Vec3(charConfig.getHeading(), 0, 0)), Boolean(False))
                ie = charConfig.getInmutableEquipment()
                e = cast(charConfig.getEquipment())
                char.characterSetup(objectID, Byte(stringToBodyType[charConfig.getCharacterType()]), FaceID(ie[0]), SkinID(ie[1]), HairID(ie[2]), BeardID(ie[3]), SideburnsID(ie[4]))
                char.characterEquipment(objectID, HeadEquip(*e[0]), ShirtEquip(*e[1]), PulloverEquip(*e[2]), JacketEquip(*e[3]), HandsEquip(*e[4]), LegsEquip(*e[5]), SocksEquip(*e[6]), ShoesEquip(*e[7]), Accessory1Equip(*e[8]), Accessory2Equip(*e[9]))

            ie = self.__inmutableEquipment
            e = cast(self.__equipment)
            player.characterSetup(self.getObjectID(), Byte(stringToBodyType[self.getCharacterType()]), FaceID(ie[0]), SkinID(ie[1]), HairID(ie[2]), BeardID(ie[3]), SideburnsID(ie[4]))
            player.characterEquipment(self.getObjectID(), HeadEquip(*e[0]), ShirtEquip(*e[1]), PulloverEquip(*e[2]), JacketEquip(*e[3]), HandsEquip(*e[4]), LegsEquip(*e[5]), SocksEquip(*e[6]), ShoesEquip(*e[7]), Accessory1Equip(*e[8]), Accessory2Equip(*e[9]))
        Runnable.activate(self)
        lerps = [
         Wait(self.__initialWait), Func(self.startRunning)]
        speed = player.getAvatar().controller.getRunForwardSpeed()
        for ((start, startH), (end, endH)) in zip(self.__waypoints, self.__waypoints[1:]):
            distance = (end - start).length()
            lerps.append(Func(self.setHeading, startH))
            lerps.append(LerpPosInterval(player, distance / speed, end, start))

        lerps.append(Func(self.done))
        self.__interval = Sequence(*lerps)
        self.__interval.start()
        return

    def setHeading(self, h):
        player = getOwnPlayer()
        player.setH(h)
        return

    def startRunning(self):
        controller = getOwnPlayer().getAvatar().controller
        controller.activate()
        controller.setState('run forward', True)
        controller.playRunForward()
        return

    def done(self):
        self.__shallExit = True
        return

    def tick(self, dt):
        if self.__shallExit == True:
            self.__writecsv()
            sys.exit()
        else:
            self.__timepassed += dt
            self.__frames += 1
            self.__totalframes += 1
            if self.__timepassed >= 1.0:
                self.__totaltime += self.__timepassed
                fps = self.__frames / self.__timepassed
                self.__performance.append(fps)
                self.__timepassed = 0.0
                self.__frames = 0
        return

    def __writecsv(self):
        writer = csv.writer(file(self.__outputFile, 'ab'), delimiter=';')
        writer.writerow([time.strftime('%c'), int(round(self.__totaltime)), self.__totalframes] + [fps for fps in self.__performance])
        return

    def setSector(self, value):
        self.__sector = ResourceID(value)
        return

    def getSector(self):
        return self.__sector

    def setOutputFile(self, value):
        self.__outputFile = value
        return

    def getOutputFile(self):
        return self.__outputFile

    def setInitialWait(self, value):
        self.__initialWait = value
        return

    def loadWaypointsData(self, data):
        for (index, position) in sorted(data.items()):
            self.__waypoints.append(position)

        return

    def loadPlayerData(self, data):
        self.setPlayerData(**data)
        return

    def setPlayerData(self, name, objectID, characterClass, characterType, equipment, inmutableEquipment, pos, heading):
        self.__name = name
        self.__objectID = objectID
        self.__characterClass = characterClass
        self.__characterType = characterType
        self.__equipment = equipment
        self.__inmutableEquipment = inmutableEquipment
        self.__pos = Position(pos[0], pos[1], pos[2])
        self.__heading = Heading(heading)
        return

    def getCharacterType(self):
        return self.__characterType

    def getName(self):
        return self.__name

    def getPos(self):
        return self.__pos

    def getObjectID(self):
        return ObjectID(self.__objectID)

    def getHeading(self):
        return self.__heading

    def loadData(self, sectionName, data):
        self.__npcs.append(CharacterConfiguration(self.path, sectionName))
        return


# return  # was bare module-level return

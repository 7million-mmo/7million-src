# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gameobjects\WayPoint.pyo
# Compiled at: 2009-12-01 03:22:34
import logging
from proto.engine.Entity import Entity
from proto.engine.StaticModel import StaticModel
from client.libs.gameobjects.GameObject import ObjectIDMixin

class WayPoint(Entity, ObjectIDMixin):

    def __init__(self, configPath):
        Entity.__init__(self, configPath)
        ObjectIDMixin.__init__(self)
        return

    def setModel(self, modelTemplate):
        return

    def seralizeConfiguration(self):
        data = Entity.seralizeConfiguration(self)
        if self.getObjectID() is not None:
            data['objectID'] = int(self.getObjectID())
        else:
            logging.warning('WayPoint.seralizeConfiguration: unset object id with %s', self.getName())
        return data


# return  # was bare module-level return

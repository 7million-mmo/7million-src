# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\ObjectDictionary.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from client.libs.network.ProtocolDatatypes import Serial, ObjectID

class ObjectDictionary(dict):

    def __init__(self):
        dict.__init__(self)
        return

    def addObject(self, object):
        if hasattr(object, 'getObjectID'):
            objectID = object.getObjectID()
            if objectID in self:
                logging.warning('You requested the addition of a duplicate object (with %s) - the current object will be overwritten', objectID)
            self[objectID] = object
        else:
            logging.error('Tried to add an object that has no getObjectID method: %r', object)
        return

    def lookupObject(self, *args):
        objectID = args[0]
        obj = self.get(objectID, None)
        if obj is None:
            logging.warning('lookup for object failed: %r is not known', objectID)
        return obj


# return  # was bare module-level return

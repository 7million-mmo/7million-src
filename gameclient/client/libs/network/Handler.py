# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\network\Handler.pyo
# Compiled at: 2009-12-01 03:22:32
import logging

class Handler:

    def __init__(self, handler, usesSerial=False, usesReceiveTime=False, priority=0):
        self.handler = handler
        self.usesReceiveTime = usesReceiveTime
        self.usesSerial = usesSerial
        self.priority = priority
        return

    def prepareParams(self, serial, receivedTime, args):
        if self.usesReceiveTime:
            args = [
             receivedTime] + list(args)
        if self.usesSerial:
            args = [
             serial] + list(args)
        return args

    def call(self, serial, receivedTime, *args):
        args = self.prepareParams(serial, receivedTime, args)
        self.handler(*args)
        return True

    def getMappedHandler(self):
        return self.handler

    def __repr__(self):
        return '%s instance, handling %s using receive time: %s' % (self.__class__.__name__, repr(self.handler), str(self.usesReceiveTime))


class LookupHandler(Handler):

    def __init__(self, lookupFunc, handler, usesSerial=False, usesReceiveTime=False):
        Handler.__init__(self, handler, usesSerial, usesReceiveTime)
        self.lookupFunc = lookupFunc
        self.mappedHandler = None
        return

    def __callHandler(self, serial, receivedTime, handler, instance, args):
        args = self.prepareParams(serial, receivedTime, args)
        called = False
        if type(handler) == type(''):
            handlerName = handler
            handler = getattr(instance, handlerName, None)
            if callable(handler):
                self.mappedHandler = handler
                handler(*args)
                called = True
            else:
                logging.error('Trying to call invalid unbound handler %s', handlerName)
        elif callable(handler):
            self.mappedHandler = handler
            handler(instance, *args)
            called = True
        else:
            logging.error('Trying to call invalid bound handler %s', handler)
        return called

    def call(self, serial, receivedTime, *args):
        instance = self.lookupFunc(*args)
        if instance:
            return self.__callHandler(serial, receivedTime, self.handler, instance, args)
        else:
            logging.warning('Lookup failed')
            return False
        return

    def getMappedHandler(self):
        return self.mappedHandler

    def __repr__(self):
        return '%s instance, handling %s using receive time: %s' % (self.__class__.__name__, repr(self.handler), str(self.usesReceiveTime))


# return  # was bare module-level return

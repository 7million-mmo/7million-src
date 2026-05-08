# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\network\MessageDispatcher.pyo
# Compiled at: 2009-12-01 03:22:32
import logging

class DispatcherBase:

    def __init__(self, nextDispatcher):
        self.reset(nextDispatcher)
        return

    def reset(self, nextDispatcher):
        self.next = nextDispatcher
        return

    def dispatchToNext(self, message, dispatched):
        if not dispatched:
            if self.next:
                self.next.dispatch(message)
            else:
                logging.warning('Encountered unhandled message: %r', message.getID())
        return


class MessageDispatcher(DispatcherBase):

    def __init__(self, nextDispatcher=None):
        self.reset(nextDispatcher)
        return

    def reset(self, nextDispatcher=None):
        DispatcherBase.reset(self, nextDispatcher)
        self.mapping = {}
        return

    def registerHandler(self, messageID, handler, allowMultipleHandlers=False):
        currentMapping = self.mapping.get(messageID, None)
        if currentMapping is None:
            if allowMultipleHandlers:
                handler = [
                 handler]
            self.mapping[messageID] = handler
        elif type(currentMapping) == list:
            if allowMultipleHandlers:
                self.mapping[messageID].append(handler)
                self.mapping[messageID] = [priority for (priority, handler) in sorted([_[2] for handler in self.mapping[messageID]])]
            else:
                logging.error('Mixup of mulit/single mapping for %s - register attempt ignored', messageID)
        elif allowMultipleHandlers:
            logging.error('Mixup of mulit/single mapping for %s - register attempt ignored', messageID)
        else:
            logging.warning('Overwriting handler for message id %s', messageID)
            self.mapping[messageID] = handler
        return

    def dispatch(self, message):
        dispatched = False
        if message.isValid():
            msgID = message.getID()
            data = message.getData()
            if message.isMultiMessage() == False:
                data = [
                 data]
            if msgID in self.mapping:
                handlers = self.mapping[msgID]
                if type(handlers) != list:
                    handlers = [
                     handlers]
                for handler in handlers:
                    for datum in data:
                        dispatched = handler.call(message.getSerial(), message.receivedTime(), *datum)
                        if dispatched:
                            logging.debug('dispatched %r to: %r', msgID, handler.getMappedHandler())

        else:
            logging.error('Got an invalid message to dispatch')
        self.dispatchToNext(message, dispatched)
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\Service.pyo
# Compiled at: 2009-12-01 03:22:54
import inspect, logging
from proto.framework.ServiceManager import ServiceManager

class Command:

    def __init__(self, name, func, *args):
        self.name = name
        self.func = func
        self.args = list(args)
        return

    def __call__(self, *args):
        self.func(*(list(self.args) + list(args)))
        return

    def destroy(self):
        self.name = None
        self.func = None
        self.args = []
        return


class State(Command):

    def __init__(self, name, *initialValue):
        Command.__init__(self, name, self.setState)
        self.args = []
        if len(initialValue) == 1:
            self.setState(initialValue[0])
        else:
            self.setState(initialValue)
        return

    def destroy(self):
        self.state = None
        Command.destroy(self)
        return

    def setState(self, state, *args):
        self.state = state
        return

    def getState(self):
        return self.state


def handle(*args):

    def decorate(f):
        setattr(f, '__events__', args)
        return f

    return decorate


class Service:

    def __init__(self, name='', priority=0, initializeHandleAttributesAsCommands=True):
        self.__name = name
        self.__priority = priority
        self.__running = False
        self.__commands = {}
        if initializeHandleAttributesAsCommands:
            self.__initializeCommands()
        self.resetCommandsBeingCalled()
        return

    def destroy(self):
        self.deactivate()
        self.__deinitializeCommands()
        for command in list(self.__commands.keys()):
            self.removeCommand(command)

        self.__commands = {}
        return

    def getCommandsBeingCalled(self):
        return self.__commandsCalled

    def resetCommandsBeingCalled(self):
        self.__commandsCalled = False
        return

    def setCommandsBeingCalled(self):
        self.__commandsCalled = True
        return

    def __initializeCommands(self):
        serviceManager = ServiceManager.getSingleton()
        commandMethods = [(name, obj) for (name, obj) in inspect.getmembers(self) if inspect.ismethod(obj)]
        for (name, method) in commandMethods:
            events = getattr(method, '__events__', None)
            if events:
                self.addCommand(Command(name, method))
                for event in events:
                    if type(event) == type(()):
                        serviceManager.registerEvent(event[0], self.getServiceName(), name, *event[1:])
                    else:
                        serviceManager.registerEvent(event, self.getServiceName(), name)

        return

    def __deinitializeCommands(self):
        serviceManager = ServiceManager.getSingleton()
        commandMethods = [(name, obj) for (name, obj) in inspect.getmembers(self) if inspect.ismethod(obj)]
        for (name, method) in commandMethods:
            events = getattr(method, '__events__', None)
            if events:
                for event in events:
                    if type(event) == type(()):
                        serviceManager.unregisterEvent(event[0], name)
                    else:
                        serviceManager.unregisterEvent(event, name)

        return

    def getServiceName(self):
        return self.__name

    def setServiceName(self, name):
        self.__name = name
        return

    getName = getServiceName
    setName = setServiceName

    def getServicePriority(self):
        return self.__priority

    def setServicePriority(self, priority):
        self.__priority = priority
        return

    def addCommand(self, command):
        if command.name in self.__commands:
            logging.warning("Service.addCommand: command '%s' will be overridden!", command.name)
        self.__commands[command.name] = command
        return

    def removeCommand(self, commandName):
        if commandName in self.__commands:
            self.__commands[commandName].destroy()
            del self.__commands[commandName]
        else:
            logging.warning("Service.removeCommand: cannot remove unknown command '%s'", commandName)
        return

    def getCommand(self, commandName):
        return self.__commands.get(commandName, None)

    def hasCommand(self, commandName):
        return commandName in self.__commands

    def runCommand(self, commandName, *args):
        if self.__running:
            command = self.getCommand(commandName)
            if command:
                self.setCommandsBeingCalled()
                command(*args)
                return True
            else:
                logging.warning("Service.runCommand: unknown command '%s' called", commandName)
        return False

    def activate(self):
        if not self.__running:
            ServiceManager.getSingleton().activate(self)
            self.__running = True
            return True
        return False

    def deactivate(self):
        if self.__running:
            ServiceManager.getSingleton().deactivate(self)
            self.__running = False
            return True
        return False

    def isActivated(self):
        return self.__running

    def getState(self, commandName):
        if commandName in self.__commands:
            command = self.__commands[commandName]
            return command.getState()
        else:
            logging.warning("Service.getState: accessing unknown state '%s'", commandName)
        return

    def setState(self, commandName, state):
        if commandName in self.__commands:
            command = self.__commands[commandName]
            command.setState(state)
        else:
            logging.warning("Service.setState: changing unknown state '%s' to '%s'", commandName, str(state))
        return

    __getitem__ = getState
    __setitem__ = setState

    def __str__(self):
        mapping = ServiceManager.getSingleton().getEvents(self)
        mapping.sort()
        s = ''
        for (event, commandName) in mapping:
            s += '%s: %s\n' % (commandName, event)

        return s


# return  # was bare module-level return

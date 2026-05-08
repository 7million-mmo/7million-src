# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\ServiceManager.pyo
# Compiled at: 2009-12-01 03:22:54
import logging, re
from direct.showbase.DirectObject import DirectObject
from proto.framework.Singleton import Singleton
from proto.framework.cast import cast

class ServiceManager(Singleton, DirectObject):
    ACTION_SERVICE_RE = '[^\t\n\r\x0c\x0b\\:]+'
    ACTION_NAME_RE = '[^\t\n\r\x0c\x0b\\(]+'
    ACTION_ARGS_RE = '[^\t\n\r\x0c\x0b\\)]+'
    ACTION_RE = re.compile('\\s*(' + ACTION_SERVICE_RE + ':)*(' + ACTION_NAME_RE + ')\\s*(?:\\((' + ACTION_ARGS_RE + ')\\))?\\s*:\\s*(\\S+)')

    def __init__(self):
        Singleton.__init__(self)
        DirectObject.__init__(self)
        self.services = []
        self.events = {}
        self.__activated = True
        return

    def __selectHighestPriortyServices(self, commandName):
        services = {}
        for service in self.services:
            if service.hasCommand(commandName):
                priority = service.getServicePriority()
                if priority in services:
                    services[priority].append(service)
                else:
                    services[priority] = [
                     service]

        if services:
            priorities = list(services.keys())
            priorities.sort(reverse=True)
            return services[priorities[0]]
        else:
            return []
        return

    def __dispatch(self, event, *a):
        if self.__activated:
            commands = self.events[event]
            for (serviceName, commandName, args) in commands:
                self.dispatch(commandName, serviceName, *(a + args))

        return

    def dispatch(self, commandName, serviceName=None, *a):
        services = self.__selectHighestPriortyServices(commandName)
        for service in services:
            if serviceName and serviceName != service.getServiceName():
                continue
            command = service.getCommand(commandName)
            if command:
                service.setCommandsBeingCalled()
                command(*a)

        return

    def registerEvent(self, event, serviceName, commandName, *args):
        if event not in self.events:
            self.events[event] = []
            self.accept(event, self.__dispatch, [event])
        self.events[event].append((serviceName, commandName, args))
        return

    def unregisterEvent(self, event, commandName=None):
        if commandName is None:
            del self.events[event]
        else:
            rem = []
            for (i, info) in enumerate(self.events[event]):
                if info[1] == commandName:
                    rem.append(i)

        for i in rem.__reversed__():
            del self.events[event][i]

        return

    def getEvents(self, service=None):
        if service:
            return [event for (event, data) in list(self.events.items()) for (serviceName, commandName, args) in data if serviceName == service.getServiceName()]
        else:
            return list(self.events.keys())
        return

    def activate(self, service=None):
        if service:
            if service not in self.services:
                self.services.append(service)
        else:
            self.__activated = True
        return

    def deactivate(self, service=None):
        if service:
            if service in self.services:
                self.services.remove(service)
        else:
            self.__activated = False
        return

    def parse(self, lst):
        lineNr = 0
        for line in lst:
            lineNr += 1
            strippedLine = line.strip()
            if strippedLine and strippedLine[0] != '#':
                m = ServiceManager.ACTION_RE.match(line)
                if m:
                    args = []
                    (serviceName, commandName, commandArgs, event) = m.groups()
                    if serviceName:
                        serviceName = serviceName[:-1]
                    if commandArgs:
                        args = list(map(cast, commandArgs.split(',')))
                    self.registerEvent(event, serviceName, commandName, *args)
                else:
                    logging.error("ServiceManager: Syntax error '%s' (#%d)", line, lineNr)

        return

    def load(self, path):
        self.parse(open(path, 'r'))
        return

    def __str__(self):
        s = ''
        s += 'Active Services\n'
        s += 'Class                         Instance\n--------------------------------------------------------\n'
        for service in self.services:
            clsName = service.__class__.__name__
            name = ''
            if hasattr(service, 'getServiceName'):
                name = service.getServiceName()
            s += '%s%s%s\n' % (service.__class__.__name__, ' ' * (30 - len(clsName)), name)

        s += '\nActive Event Mapping\n'
        s += 'Event                         Service Command -> Call\n--------------------------------------------------------\n'
        events = list(self.events.keys())
        events.sort()
        for event in events:
            s += '%s' % event
            firstLine = True
            for (serviceName, commandName, args) in self.events[event]:
                for service in self.services:
                    if serviceName and serviceName != service.getServiceName():
                        continue
                    command = service.getCommand(commandName)
                    if command:
                        serviceName = service.__class__.__name__
                        if hasattr(service, 'getServiceName') and service.getServiceName():
                            serviceName = service.getServiceName()
                        if firstLine:
                            firstLine = False
                            s += ' ' * (30 - len(event))
                        else:
                            s += ' ' * 30
                        func = command.func
                        if hasattr(func, 'im_class'):
                            cls = command.func.__self__.__class__.__name__ + '.'
                        else:
                            cls = ''
                        s += '%s %s -> %s%s%s\n' % (serviceName, command.name, cls, command.func.__name__, str(tuple(command.args) + tuple(args)))

                if firstLine:
                    s += ' (unassigned)%s%s%s\n' % (' ' * (30 - len(event) - len(' (unassigned)')), commandName, str(tuple(args)))

        return s


# return  # was bare module-level return

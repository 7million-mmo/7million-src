# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\ControllerChainMixIn.pyo
# Compiled at: 2009-12-01 03:22:54
import logging
from proto.framework.ClassRegistry import ClassRegistryMixIn

class ControllerChainMixIn(ClassRegistryMixIn):

    def callControllerChain(self, controllerChain, functionName, *args, **kw):
        if controllerChain:
            return controllerChain.foreachCall(functionName, *args, **kw)
        return

    def setupControllerChain(self, controllerChainStr, configPath):
        firstController = None
        if controllerChainStr:
            controllerChain = [c for c in controllerChainStr.split(' ')]
            controllerChain.reverse()
            for controllerName in controllerChain:
                cls = self._getClass(controllerName + 'Controller')
                setup = self._getClassMeta(controllerName + 'Controller', 'Controller.setup')
                if cls:
                    firstController = cls(configPath, nextController=firstController)
                    if setup:
                        setup(firstController, self)
                else:
                    logging.error("%s.setupControllerChain: couldn't setup controller '%s'", self.__class__.__name__, controllerName)
                    return

        return firstController

    def findController(self, controllerChain, clsOrName, asList=False):
        controller = []
        while controllerChain:
            if isinstance(clsOrName, str):
                if controllerChain.section == clsOrName:
                    controller.append(controllerChain)
            elif isinstance(controllerChain, clsOrName):
                if isinstance(controllerChain, clsOrName):
                    controller.append(controllerChain)
            controllerChain = controllerChain.getNextController()

        if asList or len(controller) > 1:
            return controller
        elif len(controller) == 1:
            return controller[0]
        else:
            return
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\ClassRegistry.pyo
# Compiled at: 2009-12-01 03:22:54
import logging
from proto.framework.Singleton import Singleton

class ClassRegistry(Singleton):

    def __init__(self):
        Singleton.__init__(self)
        self.classes = {}
        return

    def __importModule(self, moduleName):
        module = __import__(moduleName)
        components = moduleName.split('.')
        for comp in components[1:]:
            module = getattr(module, comp)

        return module

    def registerClass(self, className, moduleName, **meta):
        if className in self.classes:
            logging.warning("ClassRegistry.registerClass: class '%s' already exists (in module '%s')", className, self.classes[className][1])
        else:
            self.classes[className] = (
             className, moduleName, None, meta)
        return

    def registerClassAlias(self, classAlias, className, moduleName, **meta):
        if classAlias in self.classes:
            logging.warning("ClassRegistry.registerClassAlias: class alias '%s' already exists (in module '%s')", classAlias, self.classes[classAlias][1])
        else:
            self.classes[classAlias] = (
             className, moduleName, None, meta)
        return

    def unregisterClass(self, className):
        if className in self.classes:
            self.classes.pop(className)
        else:
            logging.warning("ClassRegistry.unregisterClass: class '%s' not registered previously", className)
        return

    def isRegistered(self, className):
        return className in self.classes

    def getClass(self, className):
        if className in self.classes:
            (clsName, moduleName, module, meta) = self.classes[className]
            if not module:
                module = self.__importModule(moduleName)
                self.classes[className] = (clsName, moduleName, module, meta)
            cls = getattr(module, clsName, None)
            if not cls:
                logging.error("ClassRegistry.getClass: unable to import class '%s'", className)
            return cls
        else:
            logging.warning("ClassRegistry.getClass: unknown class '%s'", className)
            return
        return

    def getClassMeta(self, className, metaTag=None):
        if className in self.classes:
            (clsName, moduleName, module, metaData) = self.classes[className]
            if metaTag is None:
                return metaData
            else:
                return metaData.get(metaTag, None)
        else:
            logging.warning("ClassRegistry.getClassMeta: unknown class '%s'", className)
            return
        return

    def setClassMeta(self, className, metaTag, metaValue):
        if className in self.classes:
            (clsName, moduleName, module, metaData) = self.classes[className]
            metaData[metaTag] = metaValue
        else:
            logging.warning("ClassRegistry.setClassMeta: unknown class '%s'", className)
            return
        return

    def queryMeta(self, **meta):
        classes = []
        for className in self.classes:
            (clsName, moduleName, module, metaData) = self.classes[className]
            for (metaTag, metaValue) in list(meta.items()):
                if metaTag in metaData and metaData[metaTag] == metaValue:
                    cls = self.getClass(className)
                    if cls:
                        classes.append(cls)

        return classes


class ClassRegistryMixIn:

    def _getClass(self, *args, **kw):
        return ClassRegistry.getSingleton().getClass(*args, **kw)

    def _getClassMeta(self, *args, **kw):
        return ClassRegistry.getSingleton().getClassMeta(*args, **kw)


# return  # was bare module-level return

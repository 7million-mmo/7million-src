# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\Scene.pyo
# Compiled at: 2009-12-01 03:22:48
import logging, re, types, os
from proto.framework.ClassRegistry import ClassRegistryMixIn
from proto.framework.ProgressCounter import ProgressCounter
from proto.framework.IndentedFileParser import parse

class Scene(ClassRegistryMixIn):

    @staticmethod
    def insertNode(nodePath, parent):
        if hasattr(nodePath, 'reparentTo'):
            nodePath.reparentTo(parent)
        return

    @staticmethod
    def removeNode(nodePath):
        if hasattr(nodePath, 'deactivate'):
            nodePath.deactivate()
        if hasattr(nodePath, 'removeNode'):
            nodePath.removeNode()
        return

    @staticmethod
    def showNode(nodePath):
        if hasattr(nodePath, 'show'):
            nodePath.show()
        return

    @staticmethod
    def hideNode(nodePath):
        if hasattr(nodePath, 'hide'):
            nodePath.hide()
        return

    @staticmethod
    def insertEmpty(object, parent):
        return

    def __init__(self, path=None, progressController=ProgressCounter()):
        self.objects = []
        if path is not None:
            self.load(path, progressController)
        return

    def load(self, path, progressController=ProgressCounter()):
        nodes = parse(path)
        progressController.setMax(len(nodes))
        progressController.setCurrent(0)
        for node in nodes:
            progressController.increase(1)
            arg = node.args.strip()
            cls = self._getClass(node.type)
            if cls:
                insert = self._getClassMeta(node.type, 'Scene.insert')
                if not insert:
                    insert = Scene.insertNode
                if node.free:
                    insert = None
                if arg:
                    inst = cls(arg)
                else:
                    inst = cls()
                node.instance = inst
                if node.name:
                    self.__dict__[node.name] = inst
                    if hasattr(inst, 'setName'):
                        inst.setName(node.name)
                self.objects.append(inst)
                if insert:
                    if node.parent:
                        insert(inst, node.parent.instance)
                    else:
                        insert(inst, render)
            else:
                logging.error("Scene.load: unknown class '%s' - object not created", node.type)

        progressController.finish()
        return

    def getObject(self, name):
        return getattr(self, name, None)

    def getObjects(self, cls):
        objects = []
        if isinstance(cls, bytes):
            for obj in self.objects:
                if obj.__class__.__name__ == cls:
                    objects.append(obj)

        elif isinstance(cls, type):
            for obj in self.objects:
                if obj.__class__ == cls:
                    objects.append(obj)

        return objects

    def clear(self):
        for obj in self.objects:
            remove = self._getClassMeta(obj.__class__.__name__, 'Scene.remove')
            if not remove:
                remove = Scene.removeNode
            if remove:
                remove(obj)

        self.objects = []
        return

    def show(self):
        for obj in self.objects:
            show = self._getClassMeta(obj.__class__.__name__, 'Scene.show')
            if not show:
                show = Scene.showNode
            if show:
                show(obj)

        return

    def hide(self):
        for obj in self.objects:
            hide = self._getClassMeta(obj.__class__.__name__, 'Scene.hide')
            if not hide:
                hide = Scene.hideNode
            if hide:
                hide(obj)

        return


# return  # was bare module-level return

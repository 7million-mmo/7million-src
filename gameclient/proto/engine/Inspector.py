# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\Inspector.pyo
# Compiled at: 2009-12-01 03:22:48
from direct.gui.OnscreenText import OnscreenText
from panda3d.core import TextNode, Vec2, Vec3, Vec4, Point2, Point3, loadPrcFileData
from proto.framework.Runnable import Runnable
from proto.framework.fileUtilities import pathExists
from proto.engine.Font import Font

class InspectObject:

    def __init__(self, alwaysShow, showLabel, callback, *args):
        self.__alwaysShow = alwaysShow
        self.__showLabel = showLabel
        if callable(callback):
            self.__callback = callback
        else:
            self.__callback = lambda callback=callback, *args: callback
        self.__args = args
        return

    def getValue(self):
        value = self.__callback(*self.__args)
        if self.__alwaysShow or value:
            return (
             self.__showLabel, value)
        return (
         False, None)


class InspectFormatter:

    @staticmethod
    def format(value):
        if type(value) in [Vec2, Vec3, Vec4, Point2, Point3]:
            s = '%0.2f/%0.2f' % (value.getX(), value.getY())
            if hasattr(value, 'getZ'):
                s += '/%0.2f' % value.getZ()
            if hasattr(value, 'getW'):
                s += '/%0.2f' % value.getW()
            value = s
        elif type(value) in [bool]:
            value = {True: 'on', False: 'off'}[value]
        else:
            value = str(value)
        return value


class Inspector(Runnable):

    def __init__(self, fontPath='', updateTime=0.1, formatter=InspectFormatter, showLabels=False, parent=None, pos=(-1.32, 0.95), scale=0.04, color=Vec4(1.0, 1.0, 1.0, 0.9)):
        Runnable.__init__(self)
        self.formatter = formatter
        self.updateTime = updateTime
        self.showLabels = showLabels
        self.__lastUpdate = 0.0
        self.objects = []
        font = None
        if pathExists(fontPath):
            font = Font(fontPath).getTextFont()
        self.onscreenText = OnscreenText(fg=color, align=TextNode.ALeft, mayChange=True, scale=scale, font=font, parent=parent, pos=pos)
        return

    def destroy(self):
        Runnable.deactivate(self)
        self.onscreenText.removeNode()
        self.objects = []
        return

    def addObject(self, label, callback, alwaysShow=True, showLabel=False, *args):
        self.objects.append((label, InspectObject(alwaysShow, showLabel, callback, *args)))
        return

    def tick(self, dt):
        self.__lastUpdate += dt
        if self.__lastUpdate > self.updateTime:
            txt = ''
            for (label, obj) in self.objects:
                (showLabel, value) = obj.getValue()
                if value is not None:
                    if showLabel:
                        txt += '%s: %s\n' % (label, self.formatter.format(value))
                    else:
                        txt += '%s\n' % self.formatter.format(value)

            self.onscreenText.setText(txt)
            self.__lastUpdate = 0.0
        return


# return  # was bare module-level return

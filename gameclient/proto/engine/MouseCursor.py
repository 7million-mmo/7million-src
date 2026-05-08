# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\MouseCursor.pyo
# Compiled at: 2009-12-01 03:22:48
import sys, logging
from direct.gui.DirectGui import *
from panda3d.core import Filename
from panda3d.core import WindowProperties
from panda3d.core import CullBinManager
from proto.framework.Configurable import Configurable
from proto.framework.Singleton import Singleton
from proto.engine.TextureModel import TextureModel

class MouseCursor(Configurable, Singleton):

    class Cursor:

        def __init__(self, filename, frame):
            self.filename = filename
            self.frame = frame
            return

    def __init__(self, configPath, window, windowPropertiesClass=WindowProperties):
        Singleton.__init__(self)
        self.useHardwareCursor = True
        self.useSoftwareCursor = False
        if sys.platform == 'darwin':
            self.useHardwareCursor = False
            self.useSoftwareCursor = True
        self.__cursors = {}
        self.windowProperties = windowPropertiesClass()
        self.window = window
        self.current = None
        self.currentName = ''
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def getCurrent(self):
        return self.currentName

    def setCurrent(self, cursorName):
        if self.currentName != cursorName:
            if not cursorName:
                if self.useHardwareCursor and self.window:
                    self.windowProperties.clearCursorFilename()
                    self.window.requestProperties(self.windowProperties)
                if self.useSoftwareCursor:
                    if base.mouseWatcherNode:
                        base.mouseWatcherNode.clearGeometry()
                    if self.current:
                        self.current.stash()
                self.currentName = ''
            elif self.hasCursor(cursorName):
                self.currentName = cursorName
                if self.useHardwareCursor and self.window:
                    self.windowProperties.setCursorFilename(Filename(self.getCursorFilename(cursorName)))
                    self.window.requestProperties(self.windowProperties)
                if self.useSoftwareCursor:
                    if self.current:
                        self.current.stash()
                    self.current = self.getCursorFrame(cursorName)
                    base.mouseWatcherNode.setGeometry(self.current.node())
                    self.current.unstash()
            else:
                logging.warning("%s.setCurrent: unknown cursor '%s'", self.__class__.__name__, cursorName)
        return

    def addCursor(self, cursorName, fileName):
        cursor = TextureModel(fileName + '.ini')
        if cursor.getNumChildren() and cursor._models:
            cursorFrame = DirectFrame(geom=cursor.getChild(0), relief=None, parent=render2d, sortOrder=10000)
            cursorFrame.stash()
            self.__cursors[cursorName] = MouseCursor.Cursor(cursor._models[0] + '.ico', cursorFrame)
            if self.__cursors[cursorName] is None:
                logging.error("%s.addCursor: could not load '%s'", self.__class__.__name__, cursor._models[0] + '.ico')
        else:
            logging.error("%s.addCursor: could not load '%s'", self.__class__.__name__, fileName + '.ini')
        return

    def hasCursor(self, cursorName):
        return cursorName in self.__cursors

    def getCursorFilename(self, cursorName):
        if self.hasCursor(cursorName):
            return self.__cursors[cursorName].filename
        return ''

    def getCursorFrame(self, cursorName):
        if self.hasCursor(cursorName):
            return self.__cursors[cursorName].frame
        return

    def loadCursorsData(self, data):
        keys = list(data.keys())
        keys.sort()
        for k in keys:
            self.addCursor(k, data[k])

        return

    def setUseHardwareCursor(self, data):
        self.useHardwareCursor = data
        return

    def setUseSoftwareCursor(self, data):
        self.useSoftwareCursor = data
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\Tab.pyo
# Compiled at: 2009-12-01 03:22:47
from panda3d.core import Vec3
from proto.gui.Button import Button

class Tab(Button):

    def __init__(self, contents=None, geom=None, inactive_geom=None, name=None, drawInfrontContents=False, **kwds):
        self.contents = None
        self.drawInfrontContents = drawInfrontContents
        Button.__init__(self, name=name, geom=geom, **kwds)
        self.initialiseoptions(Tab)
        self.contents = contents
        self.activeGeom = geom
        self.inactiveGeom = inactive_geom
        return

    def destroy(self):
        if self.contents:
            self.contents.destroy()
        self.contents = None
        Button.destroy(self)
        return

    def getContentsDimensions(self):
        if self.contents is not None:
            return self.contents.getDimensions()
        else:
            return Vec3(0, 0, 0)
        return

    def reparentTo(self, parent, sortOrder=0):
        if not self.drawInfrontContents:
            Button.reparentTo(self, parent, sortOrder)
        if self.contents is not None:
            self.contents.reparentTo(parent, sortOrder)
        if self.drawInfrontContents:
            Button.reparentTo(self, parent, sortOrder)
        return

    def stash(self):
        Button.stash(self)
        if self.contents is not None:
            self.contents.stash()
        return

    def unstash(self):
        if not self.drawInfrontContents:
            Button.unstash(self)
        if self.contents is not None:
            self.contents.unstash()
        if self.drawInfrontContents:
            Button.unstash(self)
        return

    def show(self):
        Button.show(self)
        if self.contents is not None:
            self.contents.show()
        return

    def hide(self):
        Button.hide(self)
        if self.contents is not None:
            self.contents.hide()
        return

    def setPos(self, pos, contentRelativePos=Vec3(0, 0, 0)):
        Button.setPos(self, pos)
        if self.contents is not None:
            self.contents.setPos(pos + contentRelativePos)
        return

    def setActiveGeom(self):
        self['geom'] = self.activeGeom
        return

    def setInactiveGeom(self):
        self['geom'] = self.inactiveGeom
        return


# return  # was bare module-level return

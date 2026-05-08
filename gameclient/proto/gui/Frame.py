# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\Frame.pyo
# Compiled at: 2009-12-01 03:22:47
import logging
from math import ceil
from proto.gui.utilities import extractParams
from panda3d.core import Point3, Vec4, NodePath, PandaNode, GeomNode
from direct.gui.DirectGui import DirectFrame
import direct.gui.DirectGuiGlobals as DGG
from proto.gui.GuiElement import GuiElement
from functools import reduce

class FrameCache:

    def __init__(self):
        self.cache = {}
        return

    def createGeom(self, frame, sizeX, sizeY, templateFill, colorFill, kwdsFill, templateBorder, colorBorder, kwdsBorder):
        if templateFill is not None or templateBorder is not None:
            key = (
             sizeX, sizeY, self.__templateKey(templateFill), self.__key(colorFill), tuple(kwdsFill.keys()),
             self.__templateKey(templateBorder), self.__key(colorBorder), tuple(kwdsBorder.keys()))
            geom = self.cache.get(key)
            if not geom:
                gn = GeomNode('Frame')
                if templateFill and templateFill.geomsCreatedSuccessfully:
                    templateFill.buildFrame(gn, sizeX, sizeY, colorFill, **kwdsFill)
                if templateBorder and templateBorder.geomsCreatedSuccessfully:
                    templateBorder.buildFrame(gn, sizeX, sizeY, colorBorder, **kwdsBorder)
                if gn.getNumGeoms() > 0:
                    np = NodePath('').attachNewNode(gn)
                    np.flattenStrong()
                    geom = np
                self.cache[key] = geom
            # Only assign a non-empty NodePath; otherwise DirectFrame's
            # OnscreenGeom asserts in Panda3D 1.10 when scale is applied.
            if geom is not None and not geom.isEmpty():
                frame['geom'] = geom
        return

    def __templateKey(self, template):
        if template is None:
            return
        return str(template.getValues())

    def __key(self, color):
        if type(color) != type(()):
            color = (
             color,)
        return tuple([c for c in color])

    def clear(self):
        for np in list(self.cache.values()):
            if np is not None:
                np.removeNode()

        self.cache = {}
        return


class Frame(DirectFrame, GuiElement):
    Cache = FrameCache()

    @staticmethod
    def clearCache():
        Frame.Cache.clear()
        return

    def __init__(self, name=None, templateFill=None, colorFill=Vec4(1, 1, 1, 1), templateBorder=None, colorBorder=Vec4(1, 1, 1, 1), contents=[], holder=None, **kwds):
        frameTemplate_kwds = extractParams(kwds, 'frameTemplate_')
        kwds['suppressMouse'] = kwds.get('suppressMouse', 0)
        state = kwds.get('state', DGG.NORMAL)
        kwds['state'] = state
        colorScale = kwds.pop('colorScale', None)
        self.extraArg = kwds.pop('extraArg', None)
        self.forceFrameDimension = kwds.pop('forceFrameDimension', False)
        # Sanitize a `geom` kwd that resolves to an empty NodePath (or a
        # tuple/list of empty NodePaths) — DirectFrame's OnscreenGeom asserts
        # in Panda3D 1.10 when scale is applied to an empty NodePath.
        if 'geom' in kwds:
            _g = kwds['geom']
            _bad = False
            if _g is None:
                _bad = True
            elif isinstance(_g, NodePath):
                _bad = _g.isEmpty()
            elif isinstance(_g, (tuple, list)):
                _bad = all(isinstance(_x, NodePath) and _x.isEmpty() for _x in _g)
            if _bad:
                kwds.pop('geom', None)
        GuiElement.__init__(self, name, kwds)
        DirectFrame.__init__(self, **kwds)
        frameSize = kwds.pop('frameSize', (0, 0, 0, 0))
        sizeX = ceil(frameSize[1] - frameSize[0])
        sizeY = ceil(abs(frameSize[2] - frameSize[3]))
        colorFill = self.__checkColorTuple(colorFill)
        colorBorder = self.__checkColorTuple(colorBorder)
        Frame.Cache.createGeom(self, sizeX, sizeY, templateFill, colorFill, frameTemplate_kwds, templateBorder, colorBorder, frameTemplate_kwds)
        self.initialiseoptions(Frame)
        self.contents = contents
        if type(state) == type(0):
            self.guiItem.setState(state)
        if name and holder:
            handler = getattr(holder, name + 'PressHandler', None)
            if handler:
                self.bind(DGG.B1PRESS, handler, [self.extraArg])
            handler = getattr(holder, name + 'ReleaseHandler', None)
            if handler:
                self.bind(DGG.B1RELEASE, handler, [self.extraArg])
            handler = getattr(holder, name + 'RightPressHandler', None)
            if handler:
                self.bind(DGG.B3PRESS, handler, [self.extraArg])
            handler = getattr(holder, name + 'RightReleaseHandler', None)
            if handler:
                self.bind(DGG.B3RELEASE, handler, [self.extraArg])
            handler = getattr(holder, name + 'WithinHandler', None)
            if handler:
                self.bind(DGG.WITHIN, handler, [self.extraArg])
            handler = getattr(holder, name + 'WithoutHandler', None)
            if handler:
                self.bind(DGG.WITHOUT, handler, [self.extraArg])
        if colorScale is not None:
            self.setColorScale(colorScale)
        if self.wantsTooltip():
            self.prepareTooltip()
        return

    def destroy(self):
        self.extraArg = None
        self.forceFrameDimension = False
        self.contents = []
        self._destroy(DirectFrame)
        return

    def reparentTo(self, parent, sortOrder=0):
        DirectFrame.reparentTo(self, parent, sortOrder)
        for element in self.contents:
            element.reparentTo(self)

        return

    def __checkColorTuple(self, color):
        if type(color) == Vec4:
            return color
        elif type(color) == tuple and len(color) == 4 and all(bool(c) for c in color):
            return color
        else:
            return Vec4(1, 1, 1, 1)
        return

    def getElements(self):
        ret = []
        for contentElement in self.contents:
            if isinstance(contentElement, GuiElement):
                ret.append(contentElement)

        return ret

    def getDimensions(self):
        if self.forceFrameDimension:
            return self.getFrameDimension()
        else:
            return GuiElement.getDimensions(self)
        return


# return  # was bare module-level return

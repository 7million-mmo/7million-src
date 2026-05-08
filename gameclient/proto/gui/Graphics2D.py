# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\Graphics2D.pyo
# Compiled at: 2009-12-01 03:22:47
import logging
from direct.gui.DirectGui import DirectFrame
import direct.gui.DirectGuiGlobals as DGG
from proto.engine.TextureModel import TextureModel

def v2t3(vec2):
    return (
     vec2[0], 0, vec2[1])


def v3t2(vec3):
    return (
     vec3[0], vec3[2])


def textureFrame(configPath, pos=(0, 0), **kwds):
    model = TextureModel(configPath)
    geom = None
    if model.getNumChildren() > 0:
        geom = model.getChild(0)
    else:
        logging.warning('No geom to create textureFrame, an empty frame will be created. Failed to load: %s', configPath)
    frame = DirectFrame(geom=geom, relief=None, pos=v2t3(pos), **kwds)
    return frame


def emptyFrame(width, height, pos=(0, 0), **kwds):
    frame = DirectFrame(relief=None, frameSize=(0, width, height, 0), pos=v2t3(pos), **kwds)
    return frame


def clickableEmptyFrame(width, height, pos=(0, 0), **kwds):
    frame = DirectFrame(relief=None, geom=None, frameSize=(0, width, height, 0), pos=v2t3(pos), numStates=1, suppressMouse=0, state=DGG.NORMAL, **kwds)
    return frame


def vec4ToWidthHeightPos(vec4):
    pos = (
     vec4.getX(), vec4.getY())
    width = vec4.getZ() - vec4.getX()
    height = vec4.getW() - vec4.getY()
    return (width, height, pos)


def emptyFrameFromVec4(absoulteDimensions, **kwds):
    return emptyFrame(*vec4ToWidthHeightPos(absoulteDimensions), **kwds)


def clickableEmptyFrameFromVec4(absoulteDimensions, **kwds):
    return clickableEmptyFrame(*vec4ToWidthHeightPos(absoulteDimensions), **kwds)


def solidFrame(width, height, pos=(0, 0), color=(1, 1, 1, 1), **kwds):
    frame = DirectFrame(relief=DGG.FLAT, frameSize=(0, width, height, 0), frameColor=color, pos=v2t3(pos), **kwds)
    return frame


def solidFrameFromVec4(absoulteDimensions, color=(1, 1, 1, 1), **kwds):
    kwds['color'] = color
    return solidFrame(*vec4ToWidthHeightPos(absoulteDimensions), **kwds)


def getGeomFromFile(configPath):
    geoms = TextureModel(configPath).findAllMatches('**/+GeomNode')
    if not geoms.isEmpty() and geoms.getNumPaths() > 0:
        return geoms.getPath(0)
    else:
        logging.warning('loading of %s failed - no geom found', configPath)
        return
    return


# return  # was bare module-level return

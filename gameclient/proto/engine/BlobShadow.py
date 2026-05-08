# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\BlobShadow.pyo
# Compiled at: 2009-12-01 03:22:48
import logging
from panda3d.core import NodePath, CardMaker, Texture
from panda3d.core import TransparencyAttrib

class BlobShadow(NodePath):

    def __init__(self, obj, texturePath, height=0.001, scaleX=1.0, scaleY=1.0):
        NodePath.__init__(self, '')
        cardMaker = CardMaker('blobShadow')
        cardMaker.setFrame(-0.5 * scaleX, 0.5 * scaleX, -0.5 * scaleY, 0.5 * scaleY)
        self.assign(obj.attachNewNode(cardMaker.generate()))
        self.setP(-90)
        try:
            texture = loader.loadTexture(texturePath)
            if texture:
                self.setTexture(texture)
            else:
                logging.error("BlobShadow: couldn't read texture '%s'" % texturePath)
        except IOError:
            logging.error("BlobShadow: couldn't read texture '%s'" % texturePath)

        self.setZ(height)
        self.setTransparency(TransparencyAttrib.MAlpha)
        self.setDepthWrite(False)
        return


# return  # was bare module-level return

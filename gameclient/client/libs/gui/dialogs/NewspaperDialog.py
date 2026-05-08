# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\NewspaperDialog.pyo
# Compiled at: 2009-12-01 03:22:27
import logging, os
from panda3d.core import Vec3, Vec4, Filename, PNMImage
from panda3d.core import TextureAttrib, TextureStage, Texture, TransparencyAttrib, NodePath, CardMaker
from panda3d.core import GeomVertexFormat, GeomVertexData, GeomVertexWriter
from panda3d.core import Geom, GeomTriangles, GeomNode, Vec3, NodePath, BitMask32, TransparencyAttrib, Vec4, Point2
from proto.engine.Customizable import assignTextureToGeomNode
from proto.gui.GuiElement import GuiElement
from client.libs.gui.gamegui.DialogFactory import DialogFactory
from client.libs.gui.GuiBuilder import GuiBuilder

class NewspaperDialog(GuiBuilder):

    def __init__(self, closeCallback, newspaperPngFile):
        self.closeCallback = closeCallback
        self.newsTexture = None
        self.newsSize = None
        GuiBuilder.__init__(self)
        self.buildGuiElements('data/config/dialogs/newspaperWindow_Layout.ini')
        self.loadNewspaperImg(newspaperPngFile)
        df = DialogFactory.getSingleton()
        if df:
            df.shadeWindow()
            for node in self.getRootElements():
                node.setBin('gui-popup', 0)

        GuiElement.setTooltipShowMask(8)
        return

    def destroy(self):
        GuiBuilder.destroy(self)
        GuiElement.setTooltipShowMask(-1)
        return

    def doClose(self):
        self.destroy()
        if self.closeCallback:
            self.closeCallback()
        df = DialogFactory.getSingleton()
        if df:
            df.unShadeWindow()
        return

    def loadNewspaperImg(self, newspaperPngFile):
        if os.path.exists(newspaperPngFile):
            f = Filename(newspaperPngFile)
            f.setBinary()
            loadedImage = PNMImage()
            loaded = loadedImage.read(f)
            logging.info('loading Newspaper %s %d', newspaperPngFile, loaded)
            if loaded:
                newsImage = PNMImage(1024, 1024)
                newsImage.clear(1024, 1024)
                self.newsSize = (loadedImage.getXSize(), loadedImage.getYSize())
                newsImage.copySubImage(loadedImage, 0, 0)
                self.newsTexture = Texture()
                self.newsTexture.load(newsImage)
                newspaperImgFrame = self.getElementByName('newspaperImgFrame')
                if newspaperImgFrame is not None:
                    cardMaker = CardMaker('blobShadow')
                    if self.newsSize[1] > 1024:
                        cardMaker.setUvRange(Point2(0, 0), Point2(1, 1))
                    else:
                        cardMaker.setUvRange(Point2(0, 1 - self.newsSize[1] / 1024.0), Point2(1, 1))
                    cardMaker.setFrame(0, 1024, self.newsSize[1], 0)
                    np = NodePath('newspaperNode')
                    np.attachNewNode(cardMaker.generate())
                    np.setTexture(self.newsTexture)
                    newspaperImgFrame['geom'] = np
                    newspaperContentScrollWindow = self.getElementByName('newspaperContentScrollWindow')
                    if newspaperContentScrollWindow is not None:
                        newspaperContentScrollWindow.scrolledFrame.updateCanvasSize(newspaperImgFrame.getDimensions())
                        newspaperContentScrollWindow.update()
        return

    def closeButtonClickHandler(self):
        self.doClose()
        return


# return  # was bare module-level return

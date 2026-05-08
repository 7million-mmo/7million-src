# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\TextureCache.pyo
# Compiled at: 2009-12-01 03:22:48
import logging, weakref
from panda3d.core import PNMImage, Filename

class TextureCache:

    def __init__(self, loadAsync=False):
        self.textureDict = {}
        self.imageDict = {}
        self.weakrefs = set()
        self.requestedForCPU = set()
        self.requestedForGPU = set()
        self.requestedForCPUandGPU = set()
        self.setLoadAsync(loadAsync)
        return

    def setLoadAsync(self, loadAsync):
        if loadAsync:
            self.__loadTextureforCPUFunc = self.__loadTextureforCPU
            self.__loadTextureforGPUFunc = self.__loadTextureforGPU
            self.__loadTextureforCPUandGPUFunc = self.__loadTextureforCPUandGPU
        else:
            self.__loadTextureforCPUFunc = self.__loadSyncTextureforCPU
            self.__loadTextureforGPUFunc = self.__loadSyncTextureforGPU
            self.__loadTextureforCPUandGPUFunc = self.__loadSyncTextureforCPUandGPU
        return

    def destroy(self):
        self.textureDict = {}
        self.imageDict = {}
        self.weakrefs = set()
        self.requestedForCPU = set()
        self.requestedForGPU = set()
        self.requestedForCPUandGPU = set()
        return

    def hasTexture(self, textureName):
        ret = textureName in self.textureDict
        return ret

    def hasImage(self, imageName):
        ret = imageName in self.imageDict
        return ret

    def requestTextureCPU(self, textureName, queryingObj):
        alreadyThere = textureName in self.imageDict
        self.__requestTextureGeneric(textureName, queryingObj, alreadyThere, self.requestedForCPU, self.__loadTextureforCPUFunc)
        return

    def requestTextureGPU(self, textureName, queryingObj):
        alreadyThere = textureName in self.textureDict
        self.__requestTextureGeneric(textureName, queryingObj, alreadyThere, self.requestedForGPU, self.__loadTextureforGPUFunc)
        return

    def requestTextureCPUandGPU(self, textureName, queryingObj):
        alreadyThere = textureName in self.textureDict and textureName in self.imageDict
        self.__requestTextureGeneric(textureName, queryingObj, alreadyThere, self.requestedForCPUandGPU, self.__loadTextureforCPUandGPUFunc)
        return

    def __requestTextureGeneric(self, textureName, queryingObj, alreadyThere, requestedSet, loadFunction):
        if alreadyThere:
            queryingObj.notifyOfNewTexture()
        else:
            self.__storeObject(queryingObj)
            if textureName not in requestedSet:
                requestedSet.update([textureName])
                loadFunction(textureName)
        return

    def __loadTextureforCPUandGPU(self, textureName):
        logging.debug('requesting CPU and GPU texture %s', textureName)
        loader.asyncLoadTexture(textureName, callback=self.__textureLoadedForCPUandGPUAsyncCallback, extraArgs=[textureName])
        return

    def __loadTextureforGPU(self, textureName):
        logging.debug('requesting GPU only texture %s', textureName)
        loader.asyncLoadTexture(textureName, callback=self.__textureLoadedForGPUOnlyAsyncCallback, extraArgs=[textureName])
        return

    def __loadTextureforCPU(self, textureName):
        logging.debug('requesting CPU only texture %s', textureName)
        image = PNMImage()
        loader.asyncPnmImageRead(image, Filename(textureName), callback=self.__textureLoadedForCPUOnlyAsyncCallback, extraArgs=[textureName, image])
        return

    def __loadSyncTextureforCPUandGPU(self, textureName):
        logging.debug('requesting CPU and GPU texture %s', textureName)
        texture = loader.loadTexture(textureName)
        self.__textureLoadedForCPUandGPUAsyncCallback(texture, textureName)
        return

    def __loadSyncTextureforGPU(self, textureName):
        logging.debug('requesting GPU only texture %s', textureName)
        texture = loader.loadTexture(textureName)
        self.__textureLoadedForGPUOnlyAsyncCallback(texture, textureName)
        return

    def __loadSyncTextureforCPU(self, textureName):
        logging.debug('requesting CPU only texture %s', textureName)
        image = PNMImage()
        success = PNMImage.read(image, Filename(textureName))
        self.__textureLoadedForCPUOnlyAsyncCallback(success, textureName, image)
        return

    def __storeObject(self, obj):
        self.weakrefs.update([weakref.ref(obj)])
        return

    def __notifiyAllObjects(self):
        listOfRefsToRemove = []
        for obj in self.weakrefs:
            reference = obj()
            if reference is not None:
                if reference.notifyOfNewTexture():
                    listOfRefsToRemove.append(obj)
            else:
                listOfRefsToRemove.append(obj)

        for obj in listOfRefsToRemove:
            self.weakrefs.remove(obj)

        return

    def __textureLoadedForCPUOnlyAsyncCallback(self, success, textureName, texture):
        logging.debug('received CPU texture %s', textureName)
        self.requestedForCPU.remove(textureName)
        if success:
            self.imageDict[textureName] = texture
        else:
            self.imageDict[textureName] = None
            logging.error('Async Texture loading for CPU did not work %s', textureName)
        self.__notifiyAllObjects()
        return

    def __textureLoadedForGPUOnlyAsyncCallback(self, texture, textureName):
        logging.debug('received GPU texture %s', textureName)
        self.requestedForGPU.remove(textureName)
        if texture:
            self.textureDict[textureName] = texture
        else:
            self.textureDict[textureName] = None
            logging.error('Async Texture loading for GPU did not work %s', textureName)
        self.__notifiyAllObjects()
        return

    def __textureLoadedForCPUandGPUAsyncCallback(self, texture, textureName):
        logging.debug('received CPU&GPU texture %s', textureName)
        self.requestedForCPUandGPU.remove(textureName)
        if texture:
            self.textureDict[textureName] = texture
            image = PNMImage()
            texture.store(image)
            self.imageDict[textureName] = image
        else:
            self.textureDict[textureName] = None
            self.imageDict[textureName] = None
            logging.error('Async Texture loading for CPU&GPU did not work %s', textureName)
        self.__notifiyAllObjects()
        return


# return  # was bare module-level return

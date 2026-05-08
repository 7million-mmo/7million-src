# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\network\HttpDownloader.pyo
# Compiled at: 2009-12-01 03:22:32
import logging, os
from proto.framework.Configurable import Configurable
from proto.framework.Singleton import Singleton
from client.libs.network.HttpDownloaderTask import HttpDownloaderTask

class HttpDownloader(Singleton, Configurable):

    def __init__(self, configPath):
        self.retryTime = 1200
        self.numRetries = 3
        Configurable.__init__(self, configPath)
        self.initialize()
        self.runningDownloads = {}
        return

    def destroy(self):
        self.stopAllDownloads()
        return

    def downloadFile(self, url, md5, fileSize, filename, successCallback, failCallback=None, extraArgs=None, downloadID=None, decompress=False, retryTime=None):
        if retryTime is None:
            retryTime = self.retryTime
        if downloadID is None:
            downloadID = url
        if downloadID in self.runningDownloads:
            self.stopDownload(downloadID)
        args = [
         downloadID, successCallback, failCallback]
        if extraArgs is not None:
            args.extend(extraArgs)
        self.runningDownloads[downloadID] = HttpDownloaderTask(url, md5, fileSize, filename, self.__successCallback, self.__failCallback, args, retryTime=retryTime, numRetries=self.numRetries, decompress=decompress)
        return downloadID

    def getProgress(self, downloadIDs=None):
        ret = None
        if downloadIDs is None:
            downloadIDs = list(self.runningDownloads.keys())
        if type(downloadIDs) != tuple and type(downloadIDs) != list:
            downloadIDs = [
             downloadIDs]
        for downloadID in downloadIDs:
            progress = self.__getDownloadProgess(downloadIDs[0])
            if progress is not None:
                if ret is None:
                    ret = progress
                else:
                    ret.current += progress.current
                    ret.maximum += progress.maximum

        return ret

    def __getDownloadProgess(self, downloadID):
        if downloadID in self.runningDownloads:
            download = self.runningDownloads.get(downloadID)
            if download is not None:
                return download.getProgress()
        return

    def getTimeLeft(self, downloadIDs=None):
        ret = None
        if downloadIDs is None:
            downloadIDs = list(self.runningDownloads.keys())
        if type(downloadIDs) != tuple and type(downloadIDs) != list:
            downloadIDs = [
             downloadIDs]
        for downloadID in downloadIDs:
            timeLeft = self.__getTimeLeft(downloadIDs[0])
            if timeLeft is not None:
                if ret is None:
                    ret = timeLeft
                else:
                    ret = max(timeLeft, ret)

        return ret

    def __getTimeLeft(self, downloadID):
        if downloadID in self.runningDownloads:
            download = self.runningDownloads.get(downloadID)
            if download is not None:
                return download.getTimeLeft()
        return

    def stopDownload(self, downloadID):
        if downloadID in self.runningDownloads:
            download = self.runningDownloads.get(downloadID)
            del self.runningDownloads[downloadID]
            if download is not None:
                download.destroy()
        return

    def stopAllDownloads(self):
        for downloadID in list(self.runningDownloads.keys()):
            self.stopdownload(downloadID)

        return

    def __successCallback(self, filename, *extraArgs):
        (downloadID, successCallback, failCallback) = extraArgs[:3]
        if downloadID in self.runningDownloads:
            del self.runningDownloads[downloadID]
        if successCallback is not None:
            successCallback(filename, *extraArgs[3:])
        return

    def __failCallback(self, filename, *extraArgs):
        (downloadID, successCallback, failCallback) = extraArgs[:3]
        if downloadID in self.runningDownloads:
            del self.runningDownloads[downloadID]
        if failCallback is not None:
            failCallback(filename, *extraArgs[3:])
        return

    def setRetryTime(self, retryTime):
        self.retryTime = retryTime
        return

    def setNumRetries(self, numRetries):
        self.numRetries = numRetries
        return


# return  # was bare module-level return

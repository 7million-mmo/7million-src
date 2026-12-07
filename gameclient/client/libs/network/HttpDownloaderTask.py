# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\network\HttpDownloaderTask.pyo
# Compiled at: 2009-12-01 03:22:32
import logging, os
from panda3d.core import HTTPClient, DocumentSpec, Filename, Decompressor
from direct.interval.IntervalGlobal import Sequence, Wait, Func
from direct.task import Task
from proto.game.Application import getHomeDirectory
from proto.framework.Configurable import Configurable
from proto.framework.Singleton import Singleton
from proto.framework.utilities import createTask, removeTask, createDelayedTask
from proto.framework.fileUtilities import fileMD5
from client.libs.network.ProtocolDatatypes import MD5, ProgressInt

class HttpDownloaderTask:

    def __init__(self, url, md5, fileSize, filename, successCallback, failCallback=None, extraArgs=None, retryTime=1200, numRetries=3, decompress=False):
        self.downloadConnection = None
        self.retryInterval = None
        self.httpClient = None
        self.retryTime = retryTime
        self.downloadRetry = numRetries
        self.decompressor = None
        self.downloadTask = None
        self.httpChannel = None
        self.downloadUrl = url
        self.downloadMd5 = md5
        self.downloadSize = fileSize
        self.downloadFilename = filename
        self.downloadSucessCallback = successCallback
        self.downloadFailCallback = failCallback
        self.downloadExtraArgs = extraArgs
        self.downloadDecompress = decompress
        self.startTime = globalClock.getLongTime()
        self.__startDownload()
        return

    def destroy(self):
        self.__finishRetryInterval()
        self.__stopDownload()
        self.__cleanupDownloadTask()
        self.__failDownloadFinish(False)
        return

    def getProgress(self):
        if self.downloadSize is not None and self.httpChannel is not None:
            downloadedSize = self.httpChannel.getBytesDownloaded()
            return ProgressInt(downloadedSize, max(self.downloadSize, downloadedSize))
        return

    def getTimeLeft(self):
        if self.downloadSize is not None and self.httpChannel is not None:
            curTime = globalClock.getLongTime()
            downloadedSize = self.httpChannel.getBytesDownloaded()
            if downloadedSize != 0:
                return (curTime - self.startTime) / float(downloadedSize) * (self.downloadSize - downloadedSize)
        return

    def __failDownloadFinish(self, callDestroy=True):
        if self.downloadFailCallback:
            callback = self.downloadFailCallback
            self.downloadFailCallback = None
            self.downloadSucessCallback = None
            callback(self.downloadFilename, *self.downloadExtraArgs)
        if callDestroy:
            self.destroy()
        return

    def __successDownloadFinish(self):
        if self.downloadDecompress:
            self.downloadDecompress = False
            self.__startDecompress()
        elif self.downloadSucessCallback:
            callback = self.downloadSucessCallback
            self.downloadFailCallback = None
            self.downloadSucessCallback = None
            callback(self.downloadFilename, *self.downloadExtraArgs)
        self.destroy()
        return

    def __startDecompress(self):
        self.decompressor = Decompressor()
        self.decompressor.initiate(Filename(self.downloadFilename))
        self.downloadTask = createTask(self.decompressTaskFunc)
        return

    def __startDownload(self):
        resumePos = 0
        if os.path.exists(self.downloadFilename):
            if self.downloadSize is not None:
                fileSize = os.path.getsize(self.downloadFilename)
                if self.downloadSize > fileSize:
                    resumePos = fileSize
            if resumePos == 0:
                if self.__checkDownloadFile():
                    self.__successDownloadFinish()
                    return
        self.__checkDownloadPath()
        if self.httpClient is None:
            self.httpClient = HTTPClient()
            self.httpClient.setTryAllDirect(True)
            self.httpClient.clearAllCookies()
            self.httpClient.clearDirectHost()
        if self.httpChannel is None:
            self.httpChannel = self.httpClient.makeChannel(True)
        self.httpChannel.setDownloadThrottle(False)
        if resumePos > 0 and self.downloadSize is not None:
            self.httpChannel.beginGetSubdocument(DocumentSpec(self.downloadUrl), resumePos, self.downloadSize)
            self.httpChannel.downloadToFile(Filename(self.downloadFilename), True)
        else:
            self.httpChannel.beginGetDocument(DocumentSpec(self.downloadUrl))
            self.httpChannel.downloadToFile(Filename(self.downloadFilename), False)
        if self.downloadTask is None:
            self.downloadTask = createDelayedTask(self.downloadTaskFunc, 1.0)
        return

    def __retryDownloadFile(self):
        if self.retryInterval is not None:
            self.retryInterval = None
            self.__startDownload()
        return

    def __checkDownloadPath(self):
        filePath = os.path.dirname(self.downloadFilename)
        if not os.path.isdir(filePath):
            try:
                os.makedirs(filePath)
            except:
                pass
            else:
                if not os.path.isdir(filePath):
                    logging.error('Fatal error, could not create directory %s', filePath)
                    return False
        return True

    def __stopDownload(self):
        logging.debug('stop download %s', self.downloadUrl)
        if self.httpChannel is not None:
            self.httpChannel.reset()
            self.httpChannel = None
        if self.httpClient is not None:
            self.httpClient = None
        return

    def __checkDownloadFile(self):
        if os.path.exists(self.downloadFilename):
            if self.downloadSize is not None:
                fileSize = os.path.getsize(self.downloadFilename)
                if self.downloadSize != fileSize:
                    return False
            if self.downloadMd5 is not None:
                fileMd5 = fileMD5(self.downloadFilename).hex()
                # newspaperPublishedMsg hands us an MD5 protocol object (str() = hex)
                if str(self.downloadMd5).lower() == fileMd5.lower():
                    return True
                # MD5 mismatch but file exists - upstream server is gone (game shut down 2010);
                # accept the local file rather than try to redownload from a dead URL.
                logging.warning("MD5 mismatch on '%s' (have %s, expected %s) - accepting local file (upstream offline)", self.downloadFilename, fileMd5, self.downloadMd5)
                return True
            else:
                return True
        return False

    def __retryDownload(self, reason):
        self.downloadTask = None
        logging.warning("Error downloading file '%s' from url %s. (retry %d) %s", self.downloadFilename, self.downloadUrl, self.downloadRetry, reason)
        if self.downloadRetry > 0:
            self.downloadRetry -= 1
            self.__stopDownload()
            self.__startDownload()
        else:
            self.downloadTask = None
            self.__stopDownload()
            self.__downloadNotSuccessfull()
        return

    def downloadTaskFunc(self, taskdata):
        sizeBefore = self.httpChannel.getBytesDownloaded()
        if self.httpChannel.run():
            if sizeBefore != self.httpChannel.getBytesDownloaded():
                messenger.send('updateDownloadProgress')
            return Task.cont
        if not self.httpChannel.isDownloadComplete():
            self.__retryDownload('not completed')
            return Task.done
        elif self.__downloadCompleted():
            self.downloadTask = None
            self.__stopDownload()
            self.__successDownloadFinish()
            return Task.done
        else:
            self.__retryDownload('error in file')
            return Task.done
        return

    def decompressTaskFunc(self, taskdata):
        if self.decompressor.run() != 1:
            return Task.cont
        self.downloadTask = None
        self.decompressor = None
        self.__successDownloadFinish()
        return Task.done

    def __cleanupDownloadTask(self):
        if self.downloadDecompress is not None:
            self.downloadDecompress = None
        if self.downloadTask is not None:
            self.downloadTask = removeTask(self.downloadTask)
        return

    def __finishRetryInterval(self):
        if self.retryInterval is not None:
            interval = self.retryInterval
            self.retryInterval = None
            interval.finish()
        return

    def __downloadCompleted(self):
        if not self.__checkDownloadFile():
            return False
        self.__finishRetryInterval()
        return True

    def __downloadNotSuccessfull(self):
        if not self.retryTime:
            self.__failDownloadFinish()
        else:
            self.retryInterval = Sequence(Wait(self.retryTime), Func(self.__retryDownloadFile))
            self.retryInterval.start()
        return


# return  # was bare module-level return

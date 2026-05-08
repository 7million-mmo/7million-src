# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\BackgroundLoaderPriorities.pyo
# Compiled at: 2009-12-01 03:22:38
import os, copy, logging
from panda3d.core import VirtualFileSystem, Multifile
from proto.framework.Configurable import Configurable
from proto.framework.fileUtilities import getFileSize, OS_file, OS_getFileSize
from proto.framework.Singleton import Singleton
from client.libs.network.HttpDownloader import HttpDownloader

class BackgroundLoaderPriorities(Configurable, Singleton):

    class FileInfo:

        def __init__(self, size, compressedSize, md5):
            self.size = size
            self.compressedSize = compressedSize
            self.md5 = md5
            return

    def __init__(self, configPath):
        Singleton.__init__(self)
        self.__knownFactions = ['Lawford', 'Curam', 'Stimato']
        self.__sections = []
        self.__factionData = {}
        self.__otherData = []
        self.__queue = []
        self.__currentRequests = []
        self.__fileInfo = {}
        self.__maxParallelDownloads = 3
        self.__downloadUrl = None
        self.__mounted = []
        Configurable.__init__(self, configPath)
        self.initialize()
        self.__downloader = HttpDownloader.getSingleton()
        if not self.__downloader:
            logging.warning('No Downloader instantiated, cannot download multifiles in background')
        if not self.__downloadUrl:
            logging.warning('No downloade url specified, cannot download multifiles in background')
        logging.info('BackgroundLoaderPriorities initialized')
        return

    def destroy(self):
        if self.__downloader is not None:
            downloader = self.__downloader
            self.__downloader = None
            downloader.destroy()
        return

    def startDownloading(self, factionOrSector=None):
        if factionOrSector in self.__knownFactions:
            logging.debug("startDownloading faction: '%s'", factionOrSector)
            queue = copy.copy(self.__factionData[factionOrSector])
            queue.extend(self.__otherData)
            for f in self.__knownFactions:
                if f != factionOrSector:
                    queue.extend(self.__factionData[f])

        elif factionOrSector is None:
            logging.debug('startDownloading  NO faction')
            queue = []
            maxLen = max([len(v) for v in self.__factionData.values()])
            for i in range(maxLen):
                for data in self.__factionData.values():
                    if i < len(data):
                        queue.append(data[i])

            queue.extend(self.__otherData)
        else:
            logging.debug("startDownloading sector: '%s'", factionOrSector)
            queue = self.__queue
            if factionOrSector in queue:
                for request in reversed(self.__currentRequests):
                    self.__queue.insert(0, request)

                queue.remove(factionOrSector)
                queue.insert(0, factionOrSector)
        self.__queue = queue
        self.__removeCompletedFilesFromQueue()
        self.__adjustPriorities()
        self.__fillDownloadQueue()
        if self.allDownloadsComplete():
            messenger.send('all-downloads-completed')
        return

    def allDownloadsComplete(self):
        return len(self.__queue) == 0 and len(self.__currentRequests) == 0

    def __fillDownloadQueue(self):
        if self.__downloader and self.__downloadUrl:
            while self.__queue and len(self.__currentRequests) < self.__maxParallelDownloads:
                self.__queueNextDownload()

        return

    def __adjustPriorities(self):
        currentRequests = set(self.__currentRequests)
        newRequests = set(self.__queue[:self.__maxParallelDownloads])
        requestsToStop = currentRequests - newRequests
        requestsToStart = newRequests - currentRequests
        requestsToStay = currentRequests.intersection(newRequests)
        for filename in requestsToStop:
            self.__stopDownload(filename)

        for filename in requestsToStay:
            self.__queue.remove(filename)

        self.__fillDownloadQueue()
        return

    def __stopDownload(self, filename):
        self.__removeFromCurrentRequests(filename)
        self.__downloader.stopDownload(filename)
        return

    def __queueNextDownload(self):
        filename = self.__queue.pop(0)
        if filename in self.__fileInfo:
            info = self.__fileInfo[filename]
            self.__currentRequests.append(filename)
            self.__downloader.downloadFile(self.__buildUrl(filename), info.md5, info.compressedSize, self.__buildFullname(filename) + '.pz', self.__downloadSuccess, self.__downloadFail, retryTime=0, downloadID=filename, decompress=True)
        else:
            logging.error("Cannot download file '%s', because no fileinfo is stored", filename)
        return

    def __removeFromCurrentRequests(self, filename):
        if filename in self.__currentRequests:
            self.__currentRequests.remove(filename)
        return

    def __buildUrl(self, filename):
        return self.__downloadUrl + '/' + filename + '.mf.pz'

    def __buildFullname(self, filename):
        return 'data/scenes/' + filename + '.mf'

    def __stripFilename(self, filename):
        return os.path.basename(filename).split('.')[0]

    def __downloadSuccess(self, filename):
        filename = self.__stripFilename(filename)
        if not self.fileCompleted(filename):
            logging.error("Downloader notified us about a successfull download, but the file is not completed: '%s'", self.__buildFullname(filename))
        self.__removeFromCurrentRequests(filename)
        self.__fillDownloadQueue()
        messenger.send('download-completed', [filename])
        if self.allDownloadsComplete():
            messenger.send('all-downloads-completed')
        return

    def __downloadFail(self, filename):
        filename = self.__stripFilename(filename)
        if filename in self.__currentRequests:
            logging.error("Downloader notified us about a failed download: '%s'", self.__buildFullname(filename))
            self.__removeFromCurrentRequests(filename)
            messenger.send('download-failed', [filename])
            self.__fillDownloadQueue()
        return

    def __removeCompletedFilesFromQueue(self):
        self.__queue = [filename for filename in self.__queue if not self.fileCompleted(filename)]
        return

    def getDownloadQueue(self):
        return self.__queue

    def getCurrentDownloads(self):
        return self.__currentRequests

    def fileCompleted(self, filename):
        # Streaming download server (stream.deepsilver.com) shut down with the
        # game in 2010. All scene assets that ship with the client are already
        # inside data/main.mf and resolve via the VFS, so treat every scene as
        # already complete and skip the dead HTTP fetch entirely.
        return True
        fullname = self.__buildFullname(filename)
        if filename in self.__fileInfo:
            if os.path.exists(fullname):
                correctSize = self.__fileInfo[filename].size
                fh = OS_file(fullname)
                fileSize = OS_getFileSize(fh)
                fh.close()
                complete = fileSize == correctSize
                return complete
        else:
            return True
        return False

    def setKnownFactions(self, value):
        self.__knownFactions = value
        return

    def getKnownFactions(self):
        return self.__knownFactions

    def setMaxParallelDownloads(self, maxPD):
        self.__maxParallelDownloads = maxPD
        return

    def setDownloadUrl(self, url):
        self.__downloadUrl = url
        return

    def loadData(self, section, data):
        self.__sections.append((section, data))
        return

    def loadFileInfoData(self, data):
        for (filename, info) in data.items():
            self.__fileInfo[filename] = BackgroundLoaderPriorities.FileInfo(*info)

        return

    def initialize(self):
        Configurable.initialize(self)
        self.__sections.sort()
        for faction in self.__knownFactions:
            self.__factionData[faction] = []

        for (section, data) in self.__sections:
            for (key, value) in data.items():
                if key in self.__knownFactions:
                    self.__factionData[key].extend(value)
                else:
                    self.__otherData.extend(value)

        usedByFactions = []
        for fd in self.__factionData.values():
            usedByFactions.extend(fd)

        for fn in self.__fileInfo.keys():
            if fn not in usedByFactions and fn not in self.__otherData:
                self.__otherData.append(fn)

        return


# return  # was bare module-level return

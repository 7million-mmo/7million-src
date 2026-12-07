# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\NewspaperLogic.pyo
# Compiled at: 2009-12-01 03:22:38
import logging, os
from proto.game.Application import getHomeDirectory
from proto.framework.Configurable import Configurable
from proto.framework.Singleton import Singleton
from proto.framework.Configurable import ConfigurableCache
from proto.gui.GuiElement import GuiElement
from proto.framework.Service import Service, handle
from client.libs.network.HttpDownloader import HttpDownloader
from client.libs.network.Protocol import newspaperPublishedMsg
from client.libs.network.Handler import Handler
from client.libs.gui.dialogs.NewspaperDialog import NewspaperDialog

class NewspaperLogic(Service, Configurable, Singleton):
    newspaperDownloadID = 'newspaper'

    def __init__(self, configPath, messageDispatcher, localSettings):
        self.dialog = None
        self.localSettings = localSettings
        self.newspaperDirectory = getHomeDirectory() + 'newspapers'
        Configurable.__init__(self, configPath)
        self.initialize()
        messageDispatcher.registerHandler(newspaperPublishedMsg, Handler(self.newspaperPublishedHandler))
        self.__checkNewspaperDirectory()
        Service.__init__(self, 'NewspaperLogic')
        return

    def destroy(self):
        Service.destroy(self)
        self.__stopDownload()
        self.closeNewspaperDialog()
        return

    def __stopDownload(self):
        httpDownloader = HttpDownloader.getSingleton()
        if httpDownloader is not None:
            httpDownloader.stopDownload(NewspaperLogic.newspaperDownloadID)
        else:
            logging.error('Fatal error, httpdownloader not instanced yet')
        return

    def feedNewspaperFromIni(self):
        if self.downloadNewspaperIniUrl is not None:
            filename = self.__getNewspaperPath() + '/newspaperIni.ini'
            backupFilename = filename + '.bak'
            if os.path.exists(backupFilename):
                os.remove(backupFilename)
            if os.path.exists(filename):
                os.rename(filename, backupFilename)
            httpDownloader = HttpDownloader.getSingleton()
            if httpDownloader is not None:
                httpDownloader.downloadFile(self.downloadNewspaperIniUrl, None, None, filename, self.__newspaperIniDownloadCompleted, downloadID=NewspaperLogic.newspaperDownloadID)
            else:
                logging.error('Fatal error, httpdownloader not instanced yet')
        return

    def __newspaperIniDownloadCompleted(self, filename):
        isOk = True
        if not os.path.exists(filename):
            logging.error('file not found %s', filename)
            isOk = False
        if isOk:
            with open(filename, 'r', errors='replace') as _f:
                if _f.read(1) == '<':
                    logging.warning('NewspaperLogic: downloaded file is HTML, not INI — skipping newspaper update')
                    isOk = False
        if isOk:
            config = Configurable(filename, section=self.localSettings.get('activeLanguage', None), overrideCache=ConfigurableCache())
            newsPaperID = config.configuration.get('newsPaperID')
            url = config.configuration.get('url')
            md5 = config.configuration.get('md5')
            size = config.configuration.get('size')
            if newsPaperID is None:
                logging.error('Fatal error, missing newsPaperID in %s', filename)
                isOk = False
            if url is None and isOk:
                logging.error('Fatal error, missing url in %s', filename)
                isOk = False
            if md5 is None:
                if isOk:
                    logging.error('Fatal error, missing md5 in %s', filename)
                    isOk = False
            if isOk:
                self.newspaperPublishedHandler(newsPaperID, url, md5, size)
            else:
                logging.error('cannot download newspaper.')
        return

    def __checkNewspaperDirectory(self):
        newspaperPath = self.__getNewspaperPath()
        if not os.path.isdir(newspaperPath):
            try:
                os.makedirs(newspaperPath)
            except:
                pass
            else:
                if not os.path.isdir(newspaperPath):
                    logging.error('Fatal error, could not create directory %s', newspaperPath)
                    return False
        return True

    def __downloadNewspaper(self, newsPaperID, url, md5, size):
        filename = self.__getNewspaperFileName(newsPaperID)
        httpDownloader = HttpDownloader.getSingleton()
        if httpDownloader is not None:
            httpDownloader.downloadFile(url, md5, size, filename, self.__downloadCompleted, downloadID=NewspaperLogic.newspaperDownloadID, extraArgs=[newsPaperID])
        else:
            logging.error('Fatal error, httpdownloader not instanced yet')
        return

    def __downloadCompleted(self, filename, newspaperID):
        if not os.path.exists(filename):
            logging.error('newspaper file not found %s', filename)
            return
        if newspaperID is not None:
            self.localSettings['LastNewspaperDownloaded'] = newspaperID
            self.localSettings.write()
            messenger.send('newspaperStateChange', [])
        return

    def isNewspaperAvailable(self):
        lastDownloadedNewspaper = self.localSettings.get('LastNewspaperDownloaded', None)
        ret = lastDownloadedNewspaper is not None
        if ret:
            ret = os.path.exists(self.__getNewspaperFileName(lastDownloadedNewspaper))
        return ret

    def isNewspaperRead(self):
        lastDownloadedNewspaper = self.localSettings.get('LastNewspaperDownloaded', None)
        lastReadNewspaper = self.localSettings.get('LastNewspaperRead', None)
        if lastDownloadedNewspaper is None or lastReadNewspaper is None:
            return False
        return self.isNewspaperAvailable() and lastDownloadedNewspaper == lastReadNewspaper

    def newspaperPublishedHandler(self, newsPaperID, url, md5, size=None):
        # Py3 port: protocol String/Int objects -> plain values for HTTPClient/settings
        url = getattr(url, 'value', url)
        newsPaperID = int(newsPaperID)
        lastDownloadedNewspaper = self.localSettings.get('LastNewspaperDownloaded', None)
        if lastDownloadedNewspaper is None or newsPaperID > lastDownloadedNewspaper or not os.path.exists(self.__getNewspaperFileName(newsPaperID)):
            self.__downloadNewspaper(newsPaperID, url, md5, size)
            logging.info('start downloading newspaper %d, %s', newsPaperID, url)
        else:
            logging.info('ignoring downloading newspaper %d, %s, allready have %d', newsPaperID, url, lastDownloadedNewspaper)
            if self.isNewspaperAvailable() and not self.isNewspaperRead():
                messenger.send('newspaperStateChange', [])
        return

    def showNewspaperDialog(self):
        lastDownloadedNewspaper = self.localSettings.get('LastNewspaperDownloaded', None)
        if self.dialog is None and lastDownloadedNewspaper is not None:
            self.dialog = NewspaperDialog(self.closeNewspaperDialog, self.__getNewspaperFileName(lastDownloadedNewspaper))
            GuiElement.setTooltipShowMask(8)
            if not self.isNewspaperRead():
                self.localSettings['LastNewspaperRead'] = lastDownloadedNewspaper
                self.localSettings.write()
                messenger.send('newspaperStateChange', [])
        return

    @handle('startLoading')
    def closeNewspaperDialog(self):
        if self.dialog:
            GuiElement.setTooltipShowMask(-1)
            self.dialog.destroy()
            self.dialog = None
        return

    def __getNewspaperFileName(self, newspaperID):
        return self.__getNewspaperPath() + '/newspaper_' + self.localSettings.get('activeLanguage', '') + '_' + str(newspaperID) + '.png'

    def __getNewspaperPath(self):
        return self.newspaperDirectory

    def setNewspaperDirectory(self, path):
        self.newspaperDirectory = getHomeDirectory() + path
        return

    def setDownloadNewspaperIniUrl(self, downloadNewspaperIniUrl):
        self.downloadNewspaperIniUrl = downloadNewspaperIniUrl
        return


# return  # was bare module-level return

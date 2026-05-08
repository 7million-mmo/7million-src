# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\network\ServerListRequestHandler.pyo
# Compiled at: 2009-12-01 03:22:32
import logging, xml
import urllib.request as urllib2
import urllib.error
urllib2.HTTPError = urllib.error.HTTPError
urllib2.URLError = urllib.error.URLError
from xml.dom import minidom
from proto.framework.Configurable import Configurable
from proto.framework.TextCatalog import TextCatalog
from client.libs.WorldInfo import WorldInfo

class ServerListRequestHandler(Configurable):

    def __init__(self, activeLanguage):
        self.url = None
        self.staticXMLFile = None
        self.serverLanguages = {}
        Configurable.__init__(self, 'data/config/serverListRequestHandler.ini')
        self.initialize()
        self.ownLanguage = self.serverLanguages.get(activeLanguage, '')
        self.serverList = None
        self.selectedIndex = None
        return

    def createServerList(self):
        serverList = None
        defaultIndex = None
        errorMsg = None
        xmlString = None
        response = None
        if self.staticXMLFile:
            try:
                xmlString = file(self.staticXMLFile).read()
            except IOError as e:
                errorMsg = self.getErrorMsg()
                logging.error('an IOError occurred: %s' % e)
            except:
                errorMsg = self.getErrorMsg()
                logging.error('an unexpected error occurred')

        else:
            try:
                request = urllib2.Request(self.url)
                response = urllib2.urlopen(request)
                xmlString = response.read()
            except urllib2.HTTPError as e:
                errorMsg = self.getErrorMsg()
                logging.error('an HTTP Error occurred: %s' % e)
                e.close()
            except urllib2.URLError as e:
                errorMsg = self.getErrorMsg()
                logging.error('an URL Error occurred: %s' % e)
            except:
                errorMsg = self.getErrorMsg()
                logging.error('an unexpected error occurred')

        if response is not None:
            response.close()
        if errorMsg is None:
            if xmlString:
                (serverList, defaultIndex, errorMsg) = self.parseXML(xmlString)
                if errorMsg is None:
                    self.serverList = serverList
                    self.selectedIndex = defaultIndex
            else:
                errorMsg = self.getErrorMsg()
                logging.error('the HTTP Response or XML File was empty')
        return errorMsg

    def getServerList(self):
        return (
         self.serverList, self.selectedIndex)

    def parseXML(self, xmlString):
        serverList = []
        defaultIndex = None
        errorMsg = None
        xmlDom = None
        try:
            xmlDom = minidom.parseString(xmlString)
            for n in xmlDom.getElementsByTagName('Cluster'):
                name = n.getAttribute('Name')
                language = n.getAttribute('Language')
                load = n.getAttribute('Load')
                address = n.getAttribute('Address')
                port = n.getAttribute('Port')
                isActive = n.getAttribute('IsActive').lower() == 'true'
                serverList.append(WorldInfo(str(address), int(port), str(name), float(load), str(language.lower()), bool(isActive)))

        except xml.parsers.expat.ExpatError as e:
            errorMsg = self.getErrorMsg()
            logging.error('an XML parsing Error occurred: %s' % e)
        except:
            errorMsg = self.getErrorMsg()
            logging.error('an unexpected error occurred')

        if xmlDom is not None:
            xmlDom.unlink()
            xmlDom = None
        if errorMsg is not None:
            serverList = None
        else:
            defaultIndex = self.getBestServer(serverList)
            if defaultIndex is None:
                logging.error('no valid servers found - either an empty list has been received or all servers are inactive')
                errorMsg = self.getErrorMsg()
        return (
         serverList, defaultIndex, errorMsg)

    def getBestServer(self, serverList):
        bestServer = self.findOptimalServer(serverList, self.ownLanguage)
        if bestServer is None:
            bestServer = self.findOptimalServer(serverList)
        return bestServer

    def findOptimalServer(self, serverList, language=None):
        bestServer = None
        bestLoad = 2.0
        for i in range(len(serverList)):
            server = serverList[i]
            if server.getActive() and server.getLoad() < bestLoad and (language is None or language == server.getLanguage()):
                bestServer = i
                bestLoad = server.getLoad()

        return bestServer

    def setSelectedIndex(self, selectedIndex):
        self.selectedIndex = selectedIndex
        return

    def getErrorMsg(self, textID='loginFlowNoConnection'):
        return TextCatalog.getClienttext(textID)

    def getSelectedServer(self):
        if self.serverList:
            return self.serverList[self.selectedIndex]
        else:
            return
        return

    def setUrl(self, data):
        self.url = data
        return

    def setStaticXMLFile(self, data):
        self.staticXMLFile = data
        return

    def loadServerLanguagesData(self, data):
        self.serverLanguages = data
        return


# return  # was bare module-level return

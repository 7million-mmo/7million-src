# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\network\LoginLogout.pyo
# Compiled at: 2009-12-01 03:22:32
import logging, sys, os
from proto.libs.activator.ActivatorMmo import ByteBufferWriter
from proto.framework.TextCatalog import TextCatalog
from proto.framework.Service import Service, handle
from client.libs.network.Protocol import createPacket, loginMsg, playerIdMsg, rejectedMsg, logoutMsg, selectAvatarMsg
from client.libs.network.Protocol import clientVersionMsg, leaseLoginMsg, acknowledgedMsg, downloadPatchMsg, createNewCharacterMsg, availableAvatarsMsg
from client.libs.network.ProtocolDatatypes import String, ObjectID, Boolean, Serial, Int, Byte, ResourceID, StableID
from client.libs.network.NetworkConnection import NC_GAMESERVER
from client.libs.Version import Version
from client.libs.BackgroundLoaderPriorities import BackgroundLoaderPriorities
from client.libs.gui.dialogs.DownloadScreen import DownloadScreen
from client.libs.gui.MsgBoxMixin import MsgBoxMixin

def logout(network):
    logging.info('Logging out...')
    dg = ByteBufferWriter()
    serial = createPacket(logoutMsg, dg)
    if serial is not None and dg.usedSize() != 0:
        network.putMessage(dg, NC_GAMESERVER)
    return


class LoginHandler(MsgBoxMixin, Service):

    def __init__(self, network):
        self.network = network
        self.username = None
        self.password = None
        self.temporaryCharacter = False
        Service.__init__(self, 'LoginHandler')
        MsgBoxMixin.__init__(self)
        self.downloadScreen = None
        return

    def __flipPages(self):
        base.graphicsEngine.renderFrame()
        base.graphicsEngine.renderFrame()
        return

    def __versionCheck(self, clientVersion):
        success = False
        msgBoxTxt = ''
        msgBoxButtons = []
        msgBoxParams = []
        logging.info('performing version check..')
        if clientVersion is None:
            logging.error('Cannot determine client version, exiting')
            msgBoxTxt = TextCatalog.getClienttext('loginFlowNoClientVersion', decodeStringEscape=True)
            msgBoxButtons = ['exit']
            msgBoxParams = [self.__msgBoxExitHandler]
        elif self.network.masterClient is None:
            logging.error('No connection to masterserver, cannot determine client version, exiting')
            msgBoxTxt = TextCatalog.getClienttext('loginFlowNoConnection', decodeStringEscape=True)
        else:
            self.msgBoxEx(TextCatalog.getClienttext('loginFlowConnectingToServer'), [], [], shadeScreen=True)
            self.__flipPages()
            self.__updateUrl = String('')
            resultMsg = self.network.masterClient.versionCheck(self.network.ipAddress, self.network.port, *clientVersion.get())
            self.closeMsgBox()
            self.__flipPages()
            if resultMsg:
                if resultMsg.getID() == acknowledgedMsg:
                    success = True
                    logging.info('Version check result: %s - %s', success, self.__updateUrl)
                elif resultMsg.getID() == downloadPatchMsg:
                    if os.path.exists(self.__getUpdaterFilename()):
                        self.__updateUrl = resultMsg.getData()[0]
                        logging.info('Version check result: %s - %s', success, self.__updateUrl)
                        msgBoxTxt = TextCatalog.getClienttext('loginFlowUpdateNeeded', decodeStringEscape=True)
                        msgBoxButtons = ['exit', 'loginFlowUpdateButton']
                        msgBoxParams = [self.__msgBoxExitHandler, self.__msgBoxStartUpdateHandler]
                    else:
                        logging.error('updater.exe not found at : %s ', self.__getUpdaterFilename())
                        msgBoxTxt = TextCatalog.getClienttext('loginFlowUpdateNeededNoUpdater', decodeStringEscape=True)
                        msgBoxButtons = ['exit']
                        msgBoxParams = [self.__msgBoxExitHandler]
                else:
                    logging.error('Got unexpected message during version check (%r), exiting.', resultMsg.getID())
                    msgBoxTxt = TextCatalog.getClienttext('loginFlowUnexpectedMessageDuringVersionCheck', message=repr(resultMsg.getID()), decodeStringEscape=True)
            else:
                logging.error('Got unexpected result during version check')
                msgBoxTxt = TextCatalog.getClienttext('loginFlowNoConnection', decodeStringEscape=True)
        return (
         success, msgBoxTxt, msgBoxButtons, msgBoxParams)

    def __msgBoxExitHandler(self, buttonID=0):
        sys.exit(0)
        return

    def __msgBoxStartUpdateHandler(self, buttonID):
        backgroundLoader = BackgroundLoaderPriorities.getSingleton()
        if backgroundLoader is not None:
            backgroundLoader.startDownloading()
            if not backgroundLoader.allDownloadsComplete():
                self.activate()
                self.downloadScreen = DownloadScreen('data/config/dialogs/DownloadScreen.ini', downloadID=None, cancelCallback=self.__msgBoxExitHandler)
                return
        self.__startUpdater()
        return

    @handle('all-downloads-completed')
    def __allDownloadsCompleted(self):
        self.deactivate()
        if self.downloadScreen is not None:
            self.downloadScreen.destroy()
            self.downloadScreen = None
        self.__startUpdater()
        return

    def __startUpdater(self):
        if self.__updateUrl.utf8Str:
            logging.info('Starting updater...')
            if len(sys.argv) > 1:
                argSettings = LocalSettings(getHomeDirectory() + 'clientArgs.settings')
                argSettings['args'] = sys.argv
                argSettings.write()
            logging.debug('starting updater %s --PID %d %s', self.__getUpdaterFilename(), os.getpid(), self.__updateUrl.utf8Str)
            os.spawnl(os.P_NOWAIT, self.__getUpdaterFilename(), '--PID', str(os.getpid()), self.__updateUrl.utf8Str)
            sys.exit()
        return

    def __getUpdaterFilename(self):
        return os.path.join(os.getcwd(), 'updater\\Updater.exe')

    def doVersionCheck(self):
        if not self.network.connectedToMasterServer():
            self.network.createListenersAndClients()
            return self.__versionCheck(Version.getSingleton())
        return (True, '', [], [])

    def receiveAvatarsList(self, username, password):
        self.username = username
        self.password = password
        result = None
        (success, msgBoxTxt, msgBoxButtons, msgBoxParams) = self.doVersionCheck()
        if success:
            resultMsg = self.network.masterClient.receiveAvatarsList(username, password)
            if resultMsg is not None:
                if resultMsg.getID() == rejectedMsg:
                    success = False
            else:
                success = False
            (success, result, msgBoxTxt) = self.__checkLoginResults(availableAvatarsMsg, success, resultMsg, None)
        return (success, result, msgBoxTxt, msgBoxButtons, msgBoxParams)

    def doLoginThroughAvatarSelection(self, objectID, playTutorial):
        result = None
        success = False
        msgBoxTxt = TextCatalog.getClienttext('loginFlowNoConnection', decodeStringEscape=True)
        msgBoxButtons = []
        msgBoxParams = []
        (success, result, msgBoxTxt) = self.__checkLoginResults(playerIdMsg, *self.network.login(selectAvatarMsg, ObjectID(objectID), Boolean(playTutorial)))
        return (
         success, result, msgBoxTxt, msgBoxButtons, msgBoxParams)

    def deleteAvatar(self, objectID):
        result = None
        success = False
        msgBoxTxt = TextCatalog.getClienttext('loginFlowNoConnection', decodeStringEscape=True)
        msgBoxButtons = []
        msgBoxParams = []
        resultMsg = self.network.masterClient.sendDeleteAvatar(objectID)
        if resultMsg is not None:
            if resultMsg.getID() == rejectedMsg:
                success = False
            elif resultMsg.getID() == availableAvatarsMsg:
                success = True
                result = resultMsg
        else:
            success = False
        return (success, result, msgBoxTxt, msgBoxButtons, msgBoxParams)

    def dofirstTimeLogin(self, name, faction, bodytype, face, skin, hair, beard, sideburns, shirt, legs, shoes, promoCode, item, money):
        result = None
        playTutorial = True
        (success, msgBoxTxt, msgBoxButtons, msgBoxParams) = self.doVersionCheck()
        if success:
            (success, result, msgBoxTxt) = self.__checkLoginResults(playerIdMsg, *self.network.login(createNewCharacterMsg, String(name), StableID(faction), Byte(bodytype), Boolean(playTutorial), *([ResourceID(int(getattr(param, 'value', param))) for param in [face, skin, hair, beard, sideburns, shirt, legs, shoes]] + [String(promoCode), StableID(item), Int(money)])))
            if success:
                self.temporaryCharacter = True
        return (
         success, result, msgBoxTxt, msgBoxButtons, msgBoxParams)

    def createNewCharacter(self, wantsTutorial, name, faction, bodytype, face, skin, hair, beard, sideburns, shirt, legs, shoes):
        result = None
        success = False
        playTutorial = wantsTutorial
        msgBoxTxt = TextCatalog.getClienttext('loginFlowNoConnection', decodeStringEscape=True)
        msgBoxButtons = []
        msgBoxParams = []
        (success, result, msgBoxTxt) = self.__checkLoginResults(playerIdMsg, *self.network.login(createNewCharacterMsg, String(name), StableID(faction), Byte(bodytype), Boolean(playTutorial), *([ResourceID(int(getattr(param, 'value', param))) for param in [face, skin, hair, beard, sideburns, shirt, legs, shoes]] + [String(''), StableID(0), Int(0)])))
        return (
         success, result, msgBoxTxt, msgBoxButtons, msgBoxParams)

    def __checkLoginResults(self, expectedMessage, success, masterResult, gameResult):
        msgBoxTxt = TextCatalog.getClienttext('loginFlowNoConnection', decodeStringEscape=True)
        result = None
        if success:
            if gameResult is not None and gameResult.getID() == expectedMessage:
                result = gameResult
            elif masterResult is not None and masterResult.getID() == expectedMessage:
                result = masterResult
            else:
                result = masterResult
                if result is None:
                    result = gameResult
                logging.error('Got unexpected message during login. %r', result.getID())
                msgBoxTxt = TextCatalog.getClienttext('loginFlowUnexpectedMessageDuringLogin', message=repr(result.getID()), decodeStringEscape=True)
                success = False
        elif masterResult and masterResult.getID() == rejectedMsg:
            result = masterResult.getData()
            reason = TextCatalog.getScript(result[1], npc_name=result[2].value)
            logging.info('Login denied by server. Reason for denial: %r' % reason)
            msgBoxTxt = TextCatalog.getClienttext('loginFlowLoginDenied', reason=reason, decodeStringEscape=True)
            success = False
        return (success, result, msgBoxTxt)

    def changeIPaddressPort(self, ipAddress, port):
        self.network.port = int(port)
        self.network.ipAddress = ipAddress
        result = None
        success = True
        msgBoxTxt = TextCatalog.getClienttext('loginFlowNoConnection', decodeStringEscape=True)
        msgBoxButtons = []
        msgBoxParams = []
        if self.network.connectedToMasterServer():
            self.network.disconnect()
            self.network.createListenersAndClients()
            if self.username is not None and self.password is not None:
                (success, result, msgBoxTxt, msgBoxButtons, msgBoxParams) = self.receiveAvatarsList(self.username, self.password)
        return (
         success, result, msgBoxTxt, msgBoxButtons, msgBoxParams)

    def reconnect(self):
        result = None
        success = True
        msgBoxTxt = TextCatalog.getClienttext('loginFlowNoConnection', decodeStringEscape=True)
        msgBoxButtons = []
        msgBoxParams = []
        if self.username is not None and self.password is not None:
            (success, result, msgBoxTxt, msgBoxButtons, msgBoxParams) = self.receiveAvatarsList(self.username, self.password)
        return (success, result, msgBoxTxt, msgBoxButtons, msgBoxParams)


# return  # was bare module-level return

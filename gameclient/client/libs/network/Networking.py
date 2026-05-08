# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\network\Networking.pyo
# Compiled at: 2009-12-01 03:22:32
import logging
from struct import pack, unpack
import os, sys, time
from direct.task.Task import TaskManager, Task
from proto.libs.activator.ActivatorMmo import ActivatorMmo, LOGLEVEL_INFO, LOGLEVEL_DISABLED, ActivatorException
from proto.game.Application import getHomeDirectory
from client.libs.network.Message import MessageIn
from client.libs.network.NetworkConnection import NC_MASTERSERVER, NC_GAMESERVER, NC_CHATSERVER, NC_GAMESERVER_VISIONRANGE
from client.libs.network.MasterClient import MasterClient
from client.libs.network.BasicClient import BasicClient
from client.libs.network.GameClient import GameClient
from client.libs.network.BasicListener import BasicListener
from client.libs.network.MasterListener import MasterListener
from client.libs.network.GameListener import GameListener
from client.libs.network.Protocol import switchToServerMsg, leaseLoginMsg, playerIdMsg, rejectedMsg, acknowledgedMsg, availableAvatarsMsg

class Networking:
    mNormal = 0
    mRecord = 1
    mPlayback = 2

    def __init__(self, ipAddress, port, mode=mNormal, secureConnection=False):
        self.port = port
        self.ipAddress = ipAddress
        self.secureConnection = secureConnection
        if mode > Networking.mPlayback or mode < Networking.mNormal:
            logging.error('Invalid mode specified: %s', mode)
            self.mode = Networking.mNormal
        else:
            self.mode = mode
        self.dataFile = None
        if self.mode == Networking.mRecord:
            self.dataFile = file('Session.stream', 'wb')
        self.masterListener = None
        self.masterClient = None
        self.gameListener = None
        self.gameClient = None
        self.chatListener = None
        self.chatClient = None
        ActivatorMmo.initLog(os.path.join(getHomeDirectory(), 'activatorMMO.csv'))
        ActivatorMmo.activateUnhandledExceptionFilter()
        if not __debug__:
            ActivatorMmo.setLogLevel(LOGLEVEL_INFO, LOGLEVEL_DISABLED)
        if ipAddress is not None and port is not None:
            self.createListenersAndClients()
        return

    def createListenersAndClients(self):
        self.disconnect()
        try:
            self.masterListener = MasterListener()
            self.masterClient = MasterClient(self.masterListener)
            self.gameListener = GameListener()
            self.gameClient = GameClient(self.gameListener)
            self.chatListener = BasicListener()
            self.chatClient = BasicClient(self.chatListener)
        except RuntimeError:
            self.disconnect()

        return

    def login(self, loginMsg, *loginArgs):
        success = False
        gameResult = None
        masterResult = None
        logging.debug('Performing login: %s %s', loginMsg, (',').join([str(arg) for arg in loginArgs]))
        if self.masterClient is None:
            self.createListenersAndClients()
        if self.masterClient is not None:
            masterResult = self.masterClient.login(loginMsg, *loginArgs)
            logging.debug('master server login result: %s', masterResult)
            if masterResult and masterResult.getID() == switchToServerMsg:
                data = masterResult.getData()
                _host = data[0].value if hasattr(data[0], 'value') else data[0]
                if isinstance(_host, bytes):
                    _host = _host.decode('utf-8')
                gameResult = self.gameClient.login(_host, data[1], leaseLoginMsg, data[2])
                logging.debug('game server login result: %s', gameResult)
                if gameResult and gameResult.getID() == playerIdMsg:
                    success = True
            elif masterResult and masterResult.getID() == availableAvatarsMsg:
                gameResult = None
                success = True
        if not success:
            self.createListenersAndClients()
        return (success, masterResult, gameResult)

    def disconnect(self):
        if self.chatClient:
            try:
                self.chatClient.disconnect()
            except ActivatorException as ae:
                pass
            else:
                self.chatClient = None
                self.chatListener = None
        if self.gameClient:
            try:
                self.gameClient.disconnect()
            except ActivatorException as ae:
                pass
            else:
                self.gameClient = None
                self.gameListener = None
        if self.masterClient:
            try:
                self.masterClient.disconnect()
            except ActivatorException as ae:
                pass
            else:
                self.masterClient = None
                self.masterListener = None
        return

    def fireAllEvents(self):
        if self.masterClient:
            self.masterClient.fireAllEvents()
        if self.gameClient:
            self.gameClient.fireAllEvents()
        if self.chatClient:
            self.chatClient.fireAllEvents()
        return

    def switchToGameServer(self, address, port, token):
        if self.gameClient:
            self.gameClient.disconnect()
            self.gameClient = None
            self.gameListener = None
        self.gameListener = GameListener()
        self.gameClient = GameClient(self.gameListener)
        answer = self.gameClient.login(address.utf8Str, port, leaseLoginMsg, token)
        return answer

    def switchToChatServer(self, address, port, token):
        success = False
        answer = self.chatClient.login(address.utf8Str, port, leaseLoginMsg, token)
        if answer:
            if answer.getID() == rejectedMsg:
                logging.info('chat connect rejected')
            elif answer.getID() == acknowledgedMsg:
                logging.info('chat connect accepted')
                success = True
            else:
                answerID = answer.getID()
                logging.error('got unexpected answer during chatserver login: %r', answerID)
        else:
            logging.error('could not connect to chat server')
        return success

    def putMessage(self, byteBufferWriter, connection):
        if connection == NC_GAMESERVER:
            if self.gameClient is not None:
                self.gameClient.sendToServer(byteBufferWriter)
            else:
                logging.warning('client not connected to gameserver')
        elif connection == NC_GAMESERVER_VISIONRANGE:
            if self.gameClient is not None:
                self.gameClient.sendToVisionRange(byteBufferWriter, True)
            else:
                logging.warning('client not connected to gameserver')
        elif connection == NC_CHATSERVER:
            if self.chatClient is not None:
                self.chatClient.send(byteBufferWriter)
            else:
                logging.warning('client not connected to chatserver')
        elif connection == NC_MASTERSERVER:
            if self.masterClient is not None:
                self.masterClient.send(byteBufferWriter)
            else:
                logging.warning('client not connected to masterserver')
        else:
            logging.error('error unknown connection to send to..')
        return

    def connected(self):
        connected = False
        if self.masterClient and self.masterClient.isConnected():
            connected = not self.gameClient or self.gameClient and self.gameClient.isConnected()
        return connected

    def connectedToMasterServer(self):
        return self.masterClient and self.masterClient.isConnected()


# return  # was bare module-level return

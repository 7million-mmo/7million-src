# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\PortalSystem.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from panda3d.core import CollisionHandlerEvent
from proto.framework.Singleton import Singleton
from proto.framework.Configurable import Configurable
from proto.framework.TextCatalog import TextCatalog
from proto.framework.utilities import doMethodAfterNFrames
from proto.engine.CollisionSystem import CollisionSystem
from client.libs.network.Protocol import activatePortalMsg, rejectedMsg, enterSectorMsg
from client.libs.network.Message import MessageIn, MessageOut
from client.libs.network.Handler import Handler
from client.libs.network.HttpDownloader import HttpDownloader
from client.libs.SectorRegistry import getSectorNameFromID
from client.libs.TextOutputDispatcher import TextOutputDispatcher
from client.libs.PlayerCharacterRegistry import getOwnPlayer, stopOwnPlayer, deactivateOwnPlayer
from client.libs.BackgroundLoaderPriorities import BackgroundLoaderPriorities
from client.libs.gui.MsgBoxMixin import MsgBoxMixin

class PortalSystem(Singleton, Configurable, MsgBoxMixin):
    portalTraverser = 'portals'
    portalHandler = 'portalhandler'
    portalPattern = 'player-into-portal'

    def __init__(self, answerDispatcher, sectorRegistry):
        Singleton.__init__(self)
        MsgBoxMixin.__init__(self)
        self.mapping = {}
        Configurable.__init__(self, 'data/config/portalToSector.ini')
        self.initialize()
        CollisionSystem.getSingleton().addTraverser(PortalSystem.portalTraverser, -100)
        handler = CollisionHandlerEvent()
        handler.addInPattern(PortalSystem.portalPattern + '-%in')
        CollisionSystem.getSingleton().addHandler(PortalSystem.portalHandler, handler)
        self.sectorRegistry = sectorRegistry
        answerDispatcher.registerAnswerHandler(activatePortalMsg, Handler(self.portalActivationAnswerHandler))
        self.portalsWaitingForAnswer = {}
        return

    def destroy(self):
        CollisionSystem.getSingleton().removeTraverser(PortalSystem.portalTraverser)
        CollisionSystem.getSingleton().removeCollisionObject(getOwnPlayer().collision.collisionName, PortalSystem.portalHandler, PortalSystem.portalTraverser)
        self.sectorRegistry = None
        return

    def addPortalCollider(self, colliderName):
        CollisionSystem.getSingleton().enableCollisionObject(colliderName, PortalSystem.portalHandler, PortalSystem.portalTraverser)
        return

    def requestPortalActivation(self, portal):
        if portal not in list(self.portalsWaitingForAnswer.values()):
            sendMsg = True
            backgroundLoader = BackgroundLoaderPriorities.getSingleton()
            if backgroundLoader is not None:
                sectorName = self.__getSectorName(portal)
                if sectorName is not None and not backgroundLoader.fileCompleted(sectorName):
                    backgroundLoader.startDownloading(sectorName)
                    timeLeft = None
                    httpDownloader = HttpDownloader.getSingleton()
                    if httpDownloader is not None:
                        timeLeft = self.__getTimeString(httpDownloader.getTimeLeft(sectorName))
                    if timeLeft is not None:
                        text = TextCatalog.getClienttext('sectorNotDownloadedMsgWithTime', remainingTime=timeLeft, decodeStringEscape=True)
                    else:
                        text = TextCatalog.getClienttext('sectorNotDownloadedMsg', decodeStringEscape=True)
                    sendMsg = False
                    self.msgBox(text, shadeScreen=True)
                elif sectorName is None:
                    sendMsg = False
                    self.msgBox(TextCatalog.getClienttext('portalInfoMissingErrorMsg', decodeStringEscape=True), shadeScreen=True)
                    logging.error('could not determine sectorname from portal id: %s (original id: %s)', portal.getObjectID(), portal.getOriginalObjectID())
            if sendMsg:
                self.__sendActivatePortalMsg(portal)
        return

    def __getTimeString(self, time):
        if time is None:
            return
        if time > 3600:
            return '%0.2d:%0.2d:%0.2d' % (time / 3600, time % 3600 / 60, time % 3600 % 60)
        else:
            return '%0.2d:%0.2d' % (time / 60, time % 60)
        return

    def __getSectorName(self, portal):
        sectorName = None
        sectorID = self.mapping.get(portal.getObjectID())
        if sectorID is not None:
            sectorName = getSectorNameFromID(sectorID)
        return sectorName

    def __sendActivatePortalMsg(self, portal):
        stopOwnPlayer()
        requestPortalActivation = MessageOut(activatePortalMsg, portal.getObjectID())
        if requestPortalActivation.sent:
            serial = requestPortalActivation.getSerial()
            self.portalsWaitingForAnswer[serial] = portal
            deactivateOwnPlayer()
        return

    def portalActivationAnswerHandler(self, question, answer):
        player = getOwnPlayer()
        reactivatePlayer = True
        if question.isValid() and answer.isValid():
            if answer.getID() in [rejectedMsg, enterSectorMsg]:
                questionSerial = answer.getData()[0]
                if self.portalsWaitingForAnswer.get(questionSerial, None):
                    self.portalsWaitingForAnswer.pop(questionSerial)
                    if answer.getID() == enterSectorMsg:
                        if self.sectorRegistry:
                            self.sectorRegistry.enter(*answer.getData()[1:])
                        if player:
                            player.ported()
                        reactivatePlayer = False
                    else:
                        logging.info('we reject')
                        TextOutputDispatcher.writeScript(answer.getData()[1], npc_name=answer.getData()[2].value)
                        if player:
                            player.notPorted()
                else:
                    logging.warning('Got an answer for unknown question serial. QuestionSerial: %s', questionSerial)
            else:
                logging.error('got an answer with an unexpected id: %s', answer.getID())
        else:
            logging.error('question or answer was invalid. Question: %s, Answer: %s', question, answer)
        if reactivatePlayer:
            doMethodAfterNFrames(2, self.__reactivatePlayer)
        return

    def __reactivatePlayer(self):
        player = getOwnPlayer()
        if player:
            player.activate()
        return

    def loadPortalToDestinationSectorData(self, data):
        for (key, value) in data.items():
            self.mapping[int(key)] = int(value)

        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\network\AnswerDispatcher.pyo
# Compiled at: 2009-12-01 03:22:32
import logging
from client.libs.network.ProtocolDatatypes import Serial
from client.libs.network.Protocol import answerMessages, allowedAnswersToQuestions
from client.libs.network.MessageDispatcher import DispatcherBase
from client.libs.network.Message import MessageOut, MessageIn

class QuestionRegistry(object):

    def __init__(self):
        self.reset()
        return

    def reset(self):
        self.messagesExpectingAnswers = {}
        return

    def rememberQuestion(self, message):
        if message.isValid():
            serial = message.getSerial()
            msgID = message.getID()
            if msgID in list(allowedAnswersToQuestions.keys()):
                if serial not in self.messagesExpectingAnswers:
                    self.messagesExpectingAnswers[serial] = message
                else:
                    logging.error('Duplicate serial detected in answer protocol: %s', serial)
            else:
                logging.warning('Tried to request an answer for message %s, but this id is not registered for requesting answers', msgID)
        else:
            logging.warning('Tried to request an answer for an invalid message')
        return

    def getQuestion(self, answerMsgID, answerData):
        question = None
        if answerMsgID in answerMessages:
            if len(answerData) > 0:
                answerSerial = answerData[0]
                if type(answerSerial) == Serial:
                    questionMessage = self.messagesExpectingAnswers.pop(answerSerial, None)
                    if questionMessage:
                        questionMsgID = questionMessage.getID()
                        allowedAnswers = allowedAnswersToQuestions.get(questionMsgID, None)
                        if allowedAnswers:
                            if answerMsgID in allowedAnswers:
                                question = questionMessage
                            else:
                                logging.warning("Received an answer '%s' which is not registred as valid for question '%s'", answerMsgID, questionMsgID)
                        else:
                            logging.error("We found a question '%s' which isn't allowed to have answers, but just received an answer '%s' for it. Skipping.", questionMsgID, answerMsgID)
                else:
                    logging.error("Got an answer message with id %s, which doesn't have a serial as the first data field: %s", answerMsgID, answerData)
        return question


class AnswerDispatcher(QuestionRegistry, DispatcherBase):

    def __init__(self, nextDispatcher=None):
        self.reset(nextDispatcher)
        return

    def reset(self, nextDispatcher=None):
        QuestionRegistry.reset(self)
        DispatcherBase.reset(self, nextDispatcher)
        self.answerMapping = {}
        return

    def registerAnswerHandler(self, questionMsgID, handler):
        if questionMsgID not in self.answerMapping:
            self.answerMapping[questionMsgID] = []
        self.answerMapping[questionMsgID].append(handler)
        return

    def dispatch(self, answerMessage):
        dispatched = False
        if answerMessage.isValid():
            answerMsgID = answerMessage.getID()
            answerData = answerMessage.getData()
            questionMessage = self.getQuestion(answerMsgID, answerData)
            if questionMessage:
                questionMsgID = questionMessage.getID()
                handlers = self.answerMapping.get(questionMsgID, [])
                if len(handlers) > 0:
                    dispatched = True
                    for handler in handlers:
                        if handler.call(answerMessage.getSerial(), answerMessage.receivedTime(), questionMessage, answerMessage):
                            logging.debug('dispatched answer %r (of question %r) to handler: %s', answerMsgID, questionMsgID, handler)

                else:
                    logging.warning('No answer handler available for question with %r. The received answer is: %s', questionMsgID, answerMessage)
        else:
            logging.error('Got an invalid message to dispatch')
        self.dispatchToNext(answerMessage, dispatched)
        return


# return  # was bare module-level return

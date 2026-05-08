# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\TutorialLogic.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.Singleton import Singleton
from client.libs.network.Protocol import tutorialModeMsg
from client.libs.network.Handler import Handler

class TutorialLogic(Singleton):

    def __init__(self, messageDispatcher, isEnabled):
        logging.info('Creating Tutorial Logic')
        Singleton.__init__(self)
        self.__isTutorialEnabled = isEnabled
        self.__wasTutorialEnabled = False
        if messageDispatcher:
            messageDispatcher.registerHandler(tutorialModeMsg, Handler(self.setTutorialMode))
        return

    def setTutorialMode(self, isEnabled, wasEnabled=None):
        if wasEnabled is None:
            self.__wasTutorialEnabled = isEnabled
        else:
            self.__wasTutorialEnabled = wasEnabled
        self.__isTutorialEnabled = isEnabled
        messenger.send('updateTutorialStatus', [self.__isTutorialEnabled])
        if wasEnabled is None:
            messenger.send('updateTutorialStatusFromServer', [self.__isTutorialEnabled])
        return

    def isTutorialEnabled(self):
        return self.__isTutorialEnabled

    def wasTutorialEnabled(self):
        wasEnabled = self.__wasTutorialEnabled
        self.__wasTutorialEnabled = False
        return wasEnabled


def isTutorialEnabled():
    tutorial = TutorialLogic.getSingleton()
    if tutorial:
        return tutorial.isTutorialEnabled()
    else:
        return False
    return


def wasTutorialEnabled():
    tutorial = TutorialLogic.getSingleton()
    if tutorial:
        return tutorial.wasTutorialEnabled()
    else:
        return False
    return


# return  # was bare module-level return

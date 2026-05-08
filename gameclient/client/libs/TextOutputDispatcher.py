# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\TextOutputDispatcher.pyo
# Compiled at: 2009-12-01 03:22:38
import logging, re
from proto.framework.Service import Service, Command
from proto.framework.Singleton import Singleton
from proto.framework.Configurable import Configurable
from proto.framework.TextCatalog import TextCatalog
from proto.framework.ClassRegistry import ClassRegistryMixIn

class ExactMatch:

    def __init__(self, str):
        self.str = str
        return

    def matches(self, matchStr):
        if type(matchStr) == int and self.str.isdigit():
            return matchStr == int(self.str)
        return str(matchStr) == self.str


class SequenceMatch:

    def __init__(self, fromStr, toStr):
        self.fromStr = fromStr
        self.toStr = toStr
        return

    def matches(self, matchStr):
        if self.fromStr is None:
            if type(matchStr) == int and self.toStr.isdigit():
                return matchStr <= int(self.toStr)
            else:
                return str(matchStr) <= self.toStr
        if self.toStr is None:
            if type(matchStr) == int and self.fromStr.isdigit():
                return matchStr >= int(self.fromStr)
            else:
                return str(matchStr) >= self.fromStr
        elif type(matchStr) == int and self.fromStr.isdigit() and self.toStr.isdigit():
            return matchStr >= int(self.fromStr) and matchStr <= int(self.toStr)
        else:
            return str(matchStr) >= self.fromStr and str(matchStr) <= self.toStr
        return


class RegexMatch:

    def __init__(self, regStr):
        self.regEx = re.compile(regStr)
        return

    def matches(self, matchStr):
        match_obj = self.regEx.search(str(matchStr))
        if match_obj and match_obj.group(0) == matchStr:
            return True
        return False


def getMatchingElements(matchString, elements):
    ret = []
    matchListSeperated = matchString.split(',')
    matchList = []
    for matchElement in matchListSeperated:
        matchElement = matchElement.strip()
        if '[' in matchElement or '*' in matchElement or '+' in matchElement or '?' in matchElement:
            matchList.append(RegexMatch(matchElement))
        elif '-' in matchElement:
            fromToMatch = matchElement.split('-')
            matchList.append(SequenceMatch(fromToMatch[0], fromToMatch[1]))
        else:
            matchList.append(ExactMatch(matchElement))

    if matchList:
        for element in elements:
            match = False
            idx = 0
            while not match and idx < len(matchList):
                match = matchList[idx].matches(element)
                idx += 1

            if match:
                ret.append(element)

    return ret


class TextOutputDispatcher(Configurable, Singleton, ClassRegistryMixIn):

    @staticmethod
    def writeClienttext(textID, **kwds):
        textOutPutDispatcher = TextOutputDispatcher.getSingleton()
        if textOutPutDispatcher:
            textOutPutDispatcher.outputClienttext(textID, **kwds)
        return

    @staticmethod
    def writeScript(textID, **kwds):
        textOutPutDispatcher = TextOutputDispatcher.getSingleton()
        if textOutPutDispatcher:
            textOutPutDispatcher.outputScript(textID, **kwds)
        return

    def __init__(self, configPath):
        Singleton.__init__(self)
        self.clienttextMapping = {}
        self.scriptMapping = {}
        self.scriptDefault = None
        self.clienttextDefault = None
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def outputClienttext(self, textID, **kwds):
        outputText = TextCatalog.getClienttext(textID, decodeStringEscape=True, **kwds)
        self.__doOutput(self.clienttextMapping, textID, outputText, self.clienttextDefault)
        return

    def outputScript(self, textID, **kwds):
        outputText = TextCatalog.getScript(textID, decodeStringEscape=True, **kwds)
        self.__doOutput(self.scriptMapping, textID, outputText, self.scriptDefault)
        return

    def __doOutput(self, mapping, textID, outputText, defaultEntry):
        entry = mapping.get(textID, defaultEntry)
        if entry:
            if type(entry) == type(()):
                for element in entry:
                    self.__doOutputCall(element, outputText)

            else:
                self.__doOutputCall(entry, outputText)
        else:
            logging.warning("TextOutputDispatcher:__doOutput unknown textID '%s'", textID)
        return

    def __doOutputCall(self, fullFuncName, outputText):
        (className, funcName) = fullFuncName.split('.')
        callClass = self._getClass(className)
        if callClass:
            func = getattr(callClass, funcName, None)
            if func:
                func(outputText)
            else:
                logging.warning("TextOutputDispatcher:__doOutputCall unknown method '%s' in class %s", funcName, className)
        else:
            logging.warning("TextOutputDispatcher:__doOutputCall unknown class '%s'", className)
        return

    def setScriptDefault(self, *args):
        self.scriptDefault = args
        return

    def setClienttextDefault(self, *args):
        self.clienttextDefault = args
        return

    def loadClienttextData(self, data):
        self.__doLoadData('clientText', self.clienttextMapping, data)
        return

    def loadScriptData(self, data):
        self.__doLoadData('script', self.scriptMapping, data)
        return

    def __doLoadData(self, topic, writeDict, data):
        textCatalog = TextCatalog.getSingleton()
        if textCatalog:
            textKeys = textCatalog.getKeys(textCatalog.getActiveLanguage(), topic)
            for (name, param) in list(data.items()):
                matchKeys = getMatchingElements(name, textKeys)
                if len(matchKeys) > 0:
                    writeDict.update(dict(zip(matchKeys, [param] * len(matchKeys))))

        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\EmoteSystem.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.pcast import cast
from proto.framework.Singleton import Singleton
from proto.framework.Configurable import Configurable
from proto.framework.TextCatalog import TextCatalog
from proto.engine.SoundSource import SoundSource
from client.libs.NonPlayerCharacter import NonPlayerCharacter

class EmoteSystem(Configurable, Singleton, SoundSource):

    def __init__(self, configPath):
        self.maleData = {}
        self.femaleData = {}
        self.chatPunktuationMarks = {}
        Configurable.__init__(self, configPath)
        self.initialize()
        return

    def playEmoteFromText(self, pc, toPc, txt):
        returnText = None
        shouldAppendName = True
        if pc and txt:
            if txt.startswith('/'):
                txtParts = txt.split(' ')
                emote = txtParts[0].strip('/')
                emoteParams = self.getEmotesParameter(pc, emote)
                if emoteParams:
                    returnText = self.doEmotes(pc, toPc, *emoteParams)
                    if pc and pc.getCharacterClass() == 'npc' and len(txtParts) > 1:
                        returnText = (' ').join(txtParts[1:])
                    if returnText is not None:
                        shouldAppendName = False
                else:
                    returnText = txt
            else:
                returnText = txt.rstrip()
                if returnText and len(returnText) > 0:
                    lastChar = txt.rstrip()[-1]
                    emote = self.chatPunktuationMarks.get(lastChar, self.chatPunktuationMarks.get(None, None))
                    if emote:
                        self.playEmoteAnimation(pc, emote)
                else:
                    returnText = None
        return (
         returnText, shouldAppendName)

    def playEmote(self, pc, toPc, emote):
        emoteParams = self.getEmotesParameter(pc, emote)
        if emoteParams:
            self.doEmotes(pc, toPc, *emoteParams)
        return

    def getEmotesParameter(self, pc, emote):
        characterData = {}
        if pc.getCharacterSex() == 'male':
            characterData = self.maleData
        elif pc.getCharacterSex() == 'female':
            characterData = self.femaleData
        else:
            logging.error("player character's sex is not male or female: %s", pc.getCharacterSex())
        params = characterData.get(emote, None)
        if params and len(params) != 4:
            logging.error('emote params for : %s, %s has the wrong format %s', pc.getCharacterSex(), emote, str(params))
            params = None
        return params

    def doEmotes(self, pc, toPc, anim, sound, emoteText, emoteTextTo):
        ret = None
        if anim:
            self.playEmoteAnimation(pc, anim)
        if sound:
            self.playSound(pc, sound)
        if emoteTextTo or emoteText:
            ret = self.getEmoteText(pc, toPc, emoteText, emoteTextTo)
        return ret

    def getEmoteText(self, pc, toPc, emoteText, emoteTextTo):
        if toPc and emoteTextTo:
            return TextCatalog.getClienttext(emoteTextTo, decodeStringEscape=True, name=pc.getName(), toName=toPc.getName())
        else:
            return TextCatalog.getClienttext(emoteText, decodeStringEscape=True, name=pc.getName())
        return

    def playEmoteAnimation(self, pc, anim):
        avatar = pc.getAvatar()
        if avatar is not None and anim in avatar.getEmotes():
            avatar.playEmote(anim)
            return True
        else:
            return False
        return

    def playSound(self, pc, sound):
        SoundSource.playSound(self, sound)
        return

    def loadMaleData(self, data):
        self.maleData = data
        return

    def loadFemaleData(self, data):
        self.femaleData = data
        return

    def setChatPunktuationMarks(self, values):
        self.chatPunktuationMarks = cast(values)
        if type(self.chatPunktuationMarks) != type({}):
            logging.error('reading ini file, ChatPunktuationMark is not a dictionary %s (type: %s)', str(self.chatPunktuationMarks), type(self.chatPunktuationMarks))
            self.chatPunktuationMarks = {}
        return


# return  # was bare module-level return

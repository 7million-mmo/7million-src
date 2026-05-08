# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\TextCatalog.pyo
# Compiled at: 2009-12-01 03:22:54
import sys, os, csv, logging, string, codecs, re
from proto.framework.Singleton import Singleton
from proto.framework.fileUtilities import getMatchingFiles

def utf_8_encoder(unicode_csv_data):
    # Py3 port: csv.reader needs text, not bytes.
    for line in unicode_csv_data:
        if isinstance(line, bytes):
            line = line.decode('utf-8', errors='replace')
        yield line

    return


def unicode_csv_reader(unicode_csv_data, dialect=csv.excel, **kwargs):
    csv_reader = csv.reader(utf_8_encoder(unicode_csv_data), dialect=dialect, **kwargs)
    for row in csv_reader:
        yield [cell for cell in row]

    return


class TextCatalog(Singleton):

    @staticmethod
    def getBackupText():
        return ''

    def __init__(self, path):
        Singleton.__init__(self)
        self.activeLanguage = None
        self.encoding = None
        self.resources = {}
        files = getMatchingFiles(path, '*.csv')
        for file in files:
            name = os.path.splitext(os.path.basename(file))[0]
            try:
                (lang, topic) = name.split('_')
            except ValueError:
                logging.error("TextCatalog.__init__: catalog naming for file '%s.cvs' is broken (expected <lang_topic>.csv)", name)
            else:
                setattr(self, self.__buildGetName(topic), (lambda id, topic=topic, **kw: self.__get(topic=topic, id=id, **kw)))
                setattr(TextCatalog, self.__buildGetName(topic), staticmethod((lambda id, topic=topic, **kw: TextCatalog.__get(TextCatalog.getSingleton(), topic=topic, id=id, **kw))))
                setattr(self, self.__buildHasName(topic), (lambda id, topic=topic: self.__has(topic=topic, id=id)))
                setattr(TextCatalog, self.__buildHasName(topic), staticmethod((lambda id, topic=topic: TextCatalog.__has(TextCatalog.getSingleton(), topic=topic, id=id))))
                fh = codecs.open(file, 'r', encoding='utf-8')
                reader = unicode_csv_reader(fh, delimiter=';', quotechar='"', skipinitialspace=True)
                byId = {}
                byName = {}
                lastSuccessfull = ['', '']
                try:
                    for (lineNr, line) in enumerate(reader):
                        if len(line) == 3:
                            if line[0].isdigit():
                                byId[int(line[0])] = line[2]
                            byName[line[1]] = line[2]
                            lastSuccessfull = [line[0], line[1]]
                        else:
                            logging.error("TextCatalog.__init__: error reading file '%s.csv' in line #%s", name, lineNr + 1)
                            logging.info('TextCatalog.__init__: last successfull read: %s %s', lastSuccessfull[0], lastSuccessfull[1])

                except Exception as e:
                    logging.error("TextCatalig.__init__:  reading file '%s.csv' failed: %s", name, e)

                fh.close()
                if lang not in self.resources:
                    self.resources[lang] = {}
                self.resources[lang][topic] = (
                 byId, byName)
                if not self.activeLanguage:
                    self.activeLanguage = lang

        return

    def destroy(self):
        allTopics = []
        for (language, topics) in list(self.resources.items()):
            for topic in list(topics.keys()):
                allTopics.append(topic)

        self.resources = {}
        allTopics = set(allTopics)
        for topic in allTopics:
            self.__delAttr(self.__buildGetName(topic))
            self.__delAttr(self.__buildHasName(topic))

        return

    def __buildGetName(self, topic):
        return 'get' + topic.capitalize()

    def __buildHasName(self, topic):
        return 'has' + topic.capitalize()

    def __delAttr(self, attr):
        try:
            delattr(self, attr)
        except AttributeError:
            pass

        try:
            delattr(TextCatalog, attr)
        except AttributeError:
            pass

        return

    def setEncoding(self, encoding):
        self.encoding = encoding
        return

    def getEncoding(self):
        return self.encoding

    def setActiveLanguage(self, lang):
        if lang in self.resources:
            self.activeLanguage = lang
        else:
            logging.error("TextCatalog.setActiveLanguage: unknown language '%s'", lang)
        return

    def getActiveLanguage(self):
        return self.activeLanguage

    def getAllLanguages(self):
        return list(self.resources.keys())

    def __getKeys(self, lang, topic, warnings=True):
        if lang in self.resources:
            languageSet = self.resources[lang]
            if topic in languageSet:
                topicSet = languageSet[topic]
                return (topicSet[0], topicSet[1])
            elif warnings:
                logging.warning("TextCatalog.getAllKeys: unknown topic '%s'", topic)
        elif warnings:
            logging.warning("TextCatalog.getAllKeys: unknown lang '%s'", lang)
        return ([], [])

    def getIdKeys(self, lang, topic):
        (byId, byName) = self.__getKeys(lang, topic)
        return list(byId.keys())

    def getNameKeys(self, lang, topic):
        (byId, byName) = self.__getKeys(lang, topic)
        return list(byName.keys())

    def getKeys(self, lang, topic):
        (byId, byName) = self.__getKeys(lang, topic)
        return list(byId.keys()) + list(byName.keys())

    def __getTemplate(self, topic, id):
        return self.__getLanguageTemplate(topic, id, self.activeLanguage)

    def __getLanguageTemplate(self, topic, id, lang):
        if lang is None:
            lang = self.activeLanguage
        result = None
        (byId, byName) = self.__getKeys(lang, topic, warnings=False)
        if id in byId:
            result = byId[id]
        if id in byName:
            result = byName[id]
        return result

    def __decodeSpecial(self, m):
        x = m.group(0)[1:]
        return chr(int(x))

    def __get(self, topic, id, decodeStringEscape=False, **kw):
        result = TextCatalog.getBackupText()
        template = self.__getLanguageTemplate(topic, id, kw.get('client_language'))
        if template is not None:
            # Py3 port: keep result as text; downstream string ops require str.
            result = template
            if kw:
                try:
                    result = string.Template(result).safe_substitute(kw)
                except Exception as e:
                    logging.error("TextCatalog.get%s: encoding error %s id '%s' kw:%s" % (topic.capitalize(), str(e), id, repr(kw)))

        if decodeStringEscape:
            result = result.replace('\\n', '\n')
            result = result.replace('\\t', '\t')
            result = re.sub('\\\\([0-9])', self.__decodeSpecial, result)
        return result

    def __has(self, topic, id):
        return self.__getTemplate(topic, id) is not None

    def __getattr__(self, key):
        if key[:3] == 'get':
            logging.error("TextCatalog: unknown topic '%s'", key[3:].lower())
            return (lambda *arg, **kw: unicode('<???>'))
        elif key[:3] == 'has':
            logging.error("TextCatalog: unknown topic '%s'", key[3:].lower())
            return (lambda *arg, **kw: False)
        raise AttributeError("%s instance has no attribute '%s'" % (self.__class__.__name__, key))
        return


# return  # was bare module-level return

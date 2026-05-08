# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\Version.pyo
# Compiled at: 2009-12-01 03:22:38
from proto.framework.Configurable import Configurable
from proto.framework.Singleton import Singleton

class Version(Configurable, Singleton):

    def __init__(self, configPath):
        self.major = 0
        self.minor = 0
        self.release = 0
        Configurable.__init__(self, configPath)
        useSVNRevision = self.pop('useSVNRevision', False)
        self.initialize()
        if useSVNRevision:
            self.setRelease(self.__getVersionFromRevision())
        return

    def __str__(self):
        return '%s.%s.%s' % self.get()

    def get(self):
        return (
         self.major, self.minor, self.release)

    def setMajor(self, data):
        self.major = data
        return

    def setMinor(self, data):
        self.minor = data
        return

    def setRelease(self, data):
        self.release = data
        return

    def __getVersionFromRevision(self):
        return self.__getLocalHeadRevision('.') + '.' + self.__getLocalHeadRevision('proto')

    def __getLocalHeadRevision(self, path):
        revision = '???'
        try:
            import pysvn
            svnClient = pysvn.Client()
            svnInfo = svnClient.info(path)
            revision = svnInfo['revision'].number
        except:
            pass

        return str(revision)


# return  # was bare module-level return

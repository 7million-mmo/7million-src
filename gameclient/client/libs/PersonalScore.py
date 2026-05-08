# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\PersonalScore.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from client.libs.utilities import getSecondsAsFormatedTime

class PersonalScore:

    def __init__(self, bestTime, highestLevel, elo, gamesWon, gamesLost):
        self.bestTime = bestTime
        self.highestLevel = highestLevel
        self.elo = elo
        self.gamesWon = gamesWon
        self.gamesLost = gamesLost
        return

    def haveGamesBeingPlayed(self):
        return self.gamesWon + self.gamesLost > 0

    def getAsParams(self):
        return {'bestTime': (getSecondsAsFormatedTime(self.bestTime)), 'highestLevel': (self.highestLevel), 
           'elo': ('%06d' % self.elo), 
           'gamesWon': (self.gamesWon), 
           'gamesLost': (self.gamesLost)}


# return  # was bare module-level return

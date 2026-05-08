# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\PlayerGang.pyo
# Compiled at: 2009-12-01 03:22:38
from client.libs.PlayerGroup import PlayerGroup

class PlayerGang(PlayerGroup):
    INITIATE = 0
    MEMBER = 1
    OFFICER = 2
    LEADER = 3

    def __init__(self):
        PlayerGroup.__init__(self)
        self.name = ''
        return

    def getMembersInfo(self):
        info = []
        for member in self.members():
            if member == self.leader():
                info.append((member, PlayerGang.LEADER))
            else:
                info.append((member, PlayerGang.MEMBER))

        return info

    def setName(self, name):
        self.name = name
        return

    def getName(self):
        return self.name


# return  # was bare module-level return

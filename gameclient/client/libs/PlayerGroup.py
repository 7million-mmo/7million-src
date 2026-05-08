# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\PlayerGroup.pyo
# Compiled at: 2009-12-01 03:22:38
import logging
from proto.framework.Singleton import Singleton

class PlayerGroup(Singleton):

    def __init__(self):
        self.empty()
        return

    def empty(self):
        self.__leader = None
        self.__regularMembers = []
        return

    def alreadyInGroup(self, member):
        return self.__leader == member or member in self.__regularMembers

    def join(self, member):
        if not self.alreadyInGroup(member):
            self.__regularMembers.append(member)
        else:
            logging.error('Tried to join group, but was already in: %s. Group: %s', member, self)
        return

    def joinAsLeader(self, member):
        if not self.alreadyInGroup(member):
            if self.__leader is None:
                self.__leader = member
            else:
                logging.error('%s ried to join group as leader, but group already has a lead. Group: %s', member, self)
        else:
            logging.error('Tried to join group, but was already in: %s. Group: %s', member, self)
        return

    def members(self):
        wholegroup = []
        if self.__leader:
            wholegroup.append(self.__leader)
        wholegroup.extend(self.__regularMembers)
        return wholegroup

    def leader(self):
        return self.__leader

    def leave(self, member):
        if member in self.__regularMembers:
            self.__regularMembers.remove(member)
        elif member == self.__leader:
            self.__leader = None
        else:
            logging.error('Tried to leave group, but was no member: %s. Group: %s', member, self)
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: tweepy\error.pyo
# Compiled at: 2009-10-15 17:39:28


class TweepError(Exception):

    def __init__(self, reason):
        self.reason = str(reason)
        return

    def __str__(self):
        return self.reason


# return  # was bare module-level return

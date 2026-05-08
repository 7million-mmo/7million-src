# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\RepositionsDressingRoomMixin.pyo
# Compiled at: 2009-12-01 03:22:27


class RepositionsDressingRoomMixin:

    def dockDressingRoom(self):
        messenger.send('openedDressingRoomHost', [self])
        return

    def undockDressingRoom(self):
        messenger.send('closedDressingRoomHost', [self])
        return


# return  # was bare module-level return

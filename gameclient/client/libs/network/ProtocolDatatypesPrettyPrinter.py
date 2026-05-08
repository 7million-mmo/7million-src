# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\network\ProtocolDatatypesPrettyPrinter.pyo
# Compiled at: 2009-12-01 03:22:32
from client.libs.network.Protocol import messageIdToString
from client.libs.network.ProtocolDatatypes import MessageID

def messageIDPrettyPrinter(self):
    messageName = messageIdToString.get(self, None)
    output = '%s(%d)' % (self.__class__.__name__, self)
    if messageName:
        output += ' #(%s)' % messageName
    return output


MessageID.__repr__ = messageIDPrettyPrinter
# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\utilities.pyo
# Compiled at: 2009-12-01 03:22:30
from proto.framework.TextCatalog import TextCatalog

def getRankName(attributeName, rank):
    return TextCatalog.getClienttext('characterWindow' + attributeName + 'Rank%d' % rank)


def destroyContainer(container, bagIndex):
    import client.libs.globalObjects as globalObjects
    if container:
        container.destroy()
    if globalObjects.itemFactory is not None:
        if globalObjects.itemFactory.getBag(bagIndex) is not None:
            globalObjects.itemFactory.destroyBag(bagIndex)
    return


# return  # was bare module-level return

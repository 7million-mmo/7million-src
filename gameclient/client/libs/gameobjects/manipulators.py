# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gameobjects\manipulators.pyo
# Compiled at: 2009-12-01 03:22:34


def findFloors(nodePath):
    geoms = {}
    for node in nodePath.findAllMatches('**/*floor*;+s+i'):
        name = node.getName()
        index = name.rfind(':') + 1
        name = name[index:]
        if name not in geoms:
            i = name.rfind('floor')
            if i != -1:
                try:
                    nr = int(name[i + len('floor'):])
                    geoms[nr] = node
                except ValueError:
                    pass

    return geoms


def updateBuilding(entity, detachInsteadOfStash=False):
    userData = entity.getUserData()
    if 'floorBits' in userData:
        floorBits = userData['floorBits']
        floors = findFloors(entity)
        if floors:
            for k in floors:
                if floorBits & 1 << k:
                    if detachInsteadOfStash:
                        floors[k].detachNode()
                    else:
                        floors[k].stash()

    return


def animateEntity(entity):
    model = entity.getModel()
    if model:
        if hasattr(model, 'loop'):
            model.loop('idle')
    return


# return  # was bare module-level return

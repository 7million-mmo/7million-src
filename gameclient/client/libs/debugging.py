# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\debugging.pyo
# Compiled at: 2009-12-01 03:22:38
import os
from proto.engine.Inspector import Inspector

def createDebugHud(parent, pos, scale, version, currentSector, playerCharacter):
    inspector = Inspector(fontPath='data/fonts/framd.ini', updateTime=0.25, parent=parent, pos=pos, scale=scale)
    inspector.addObject('Version', version, showLabel=True)
    if currentSector:
        inspector.addObject('Sector', os.path.basename(currentSector.getLevelPath()))
    inspector.addObject('Pos', playerCharacter.getPos)
    inspector.addObject('Heading', playerCharacter.getH)
    inspector.activate()
    return inspector


def printSceneGraphWithCallstack(sg, childIdx=0, ident=0):
    print('    ' * ident, childIdx, sg.__class__.__name__, ' ', sg.getName(), sg.getNumChildren())
    if hasattr(sg, 'printCreationStackTrace'):
        sg.printCreationStackTrace()
    n = sg.node()
    if hasattr(n, 'printCreationStackTrace'):
        n.printCreationStackTrace()
    for i in range(sg.getNumChildren()):
        printSceneGraphWithCallstack(sg.getChild(i), i, ident + 1)

    return


# return  # was bare module-level return

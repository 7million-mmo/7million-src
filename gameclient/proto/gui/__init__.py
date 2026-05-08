# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\__init__.pyo
# Compiled at: 2009-12-01 03:22:47


def __initGui():
    from panda3d.core import CullBinManager
    cbm = CullBinManager.getGlobalPtr()
    cbm.addBin('gui-behind', CullBinManager.BTUnsorted, -10)
    cbm.addBin('gui-popup-1', CullBinManager.BTUnsorted, 59)
    cbm.addBin('gui-popup', CullBinManager.BTUnsorted, 60)
    cbm.addBin('gui-popup+1', CullBinManager.BTUnsorted, 61)
    cbm.addBin('gui-mouse', CullBinManager.BTFixed, 70)
    return


__initGui()
# return  # was bare module-level return

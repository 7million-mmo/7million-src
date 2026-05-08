# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\libs\activator\_ActivatorMmo.pyo
# Compiled at: 2009-12-09 05:49:47


def __load():
    import imp, os, sys
    try:
        dirname = os.path.dirname(__loader__.archive)
    except NameError:
        dirname = sys.prefix

    path = os.path.join(dirname, 'proto.libs.activator._ActivatorMmo.pyd')
    mod = imp.load_dynamic(__name__, path)
    return


__load()
del __load
# return  # was bare module-level return

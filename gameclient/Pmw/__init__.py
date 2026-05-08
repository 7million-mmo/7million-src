# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: Pmw\__init__.pyo
# Compiled at: 2009-05-06 08:24:24
import sys, os, re

def _hasLoader(dir):
    if re.search('^Pmw_[0-9]_[0-9](_[0-9])?$', dir) is not None:
        for suffix in ('.py', '.pyc', '.pyo'):
            path = os.path.join(_dir, dir, 'lib', 'PmwLoader' + suffix)
            if os.path.isfile(path):
                return 1

    return 0


_dir = __path__[0]
_listdir = os.listdir(_dir)
_instdirs = filter(_hasLoader, _listdir)
_instdirs.sort()
_instdirs.reverse()
_loader = 'Pmw.' + _instdirs[0] + '.lib.PmwLoader'
__import__(_loader)
_mod = sys.modules[_loader]
sys.modules['_Pmw'] = sys.modules['Pmw']
sys.modules['_Pmw'].__name__ = '_Pmw'
sys.modules['Pmw'] = _mod.PmwLoader(_dir, _instdirs, _listdir)
# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: wx\__init__.pyo
# Compiled at: 2009-05-06 09:20:22
import __version__
__version__ = __version__.VERSION_STRING
__all__ = [
 2, 
 3, 
 4, 
 5, 
 6, 
 7, 
 8, 
 9, 
 10, 
 11, 
 12, 
 13, 
 14, 
 15, 
 16, 
 17, 
 18, 
 19]
from wx._core import *
del wx
if 'wxMSW' in PlatformInfo:
    __all__ += ['activex']
import wx._core
__docfilter__ = wx._core.__DocFilter(globals())
__all__ += [name for name in dir(wx._core) if not name.startswith('_')]
# return  # was bare module-level return

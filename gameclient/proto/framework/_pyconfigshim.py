"""
Helpers to load Python 2 pickled `ConfigParser.RawConfigParser` instances
(stored in `.inc` cache files alongside the original `.ini` files) into a
Python 3 `configparser.RawConfigParser`.
"""
import io
import pickle
import logging
from collections import OrderedDict
from configparser import RawConfigParser


class _FakeRCP(object):
    def __setstate__(self, state):
        self.__dict__.update(state)


class _CompatUnpickler(pickle.Unpickler):
    def find_class(self, module, name):
        if module in ('ConfigParser', 'configparser') and name == 'RawConfigParser':
            return _FakeRCP
        if module == '__builtin__':
            module = 'builtins'
        return super().find_class(module, name)


def loadPy2ConfigPickle(data):
    """Return a Py3 RawConfigParser populated from a Py2 pickle blob, or None."""
    try:
        if isinstance(data, str):
            data = data.encode('latin-1')
        unpickler = _CompatUnpickler(io.BytesIO(data), encoding='latin-1')
        obj = unpickler.load()
    except Exception as e:
        logging.error('loadPy2ConfigPickle: unpickle failed: %s', e)
        return None
    sections = getattr(obj, '_sections', None)
    if sections is None:
        return None
    parser = RawConfigParser()
    parser.optionxform = str
    for section_name, options in sections.items():
        if section_name == 'DEFAULT':
            for k, v in options.items():
                parser.defaults()[k] = v
            continue
        parser.add_section(section_name)
        for k, v in options.items():
            # ConfigParser stores option ordering meta under '__name__' in Py2.
            if k == '__name__':
                continue
            parser.set(section_name, k, str(v) if v is not None else '')
    defaults = getattr(obj, '_defaults', None)
    if defaults:
        for k, v in defaults.items():
            parser.defaults()[k] = str(v) if v is not None else ''
    return parser

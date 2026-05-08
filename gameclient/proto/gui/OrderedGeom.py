# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\OrderedGeom.pyo
# Compiled at: 2009-12-01 03:22:47
import logging
from proto.engine.TextureModel import TextureModel

class OrderedGeom:

    def __init__(self, configPath, suffixOrder={'MO': 1}):
        self.textureModel = TextureModel(configPath)
        geoms = self.textureModel.getChildren()
        self.geom = None
        if geoms:
            numPaths = len(geoms)
            if numPaths > 0:
                if numPaths > 1:
                    if suffixOrder:
                        ordered = []
                        foundGeoms = set()
                        for suffix in list(suffixOrder.keys()):
                            for (index, geom) in enumerate(geoms):
                                if geom.getName().endswith(suffix + '.egg') and index not in foundGeoms:
                                    ordered.append((suffixOrder[suffix], geom))
                                    foundGeoms.add(index)

                        for (index, geom) in enumerate(geoms):
                            if index not in foundGeoms:
                                ordered.append((0, geom))

                        self.geom = tuple([geom for (i, geom) in sorted(ordered, key=lambda x: x[0])])
                    else:
                        self.geom = tuple(geoms)
                else:
                    self.geom = geoms[0]
            else:
                logging.error('Cannot initialize stone, because no geoms where found. From .ini file: %s', configPath)
        return

    def asTuple(self):
        if type(self.geom) == tuple:
            return self.geom
        else:
            return (
             self.geom,)
        return


# return  # was bare module-level return

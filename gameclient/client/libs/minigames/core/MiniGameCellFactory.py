# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\MiniGameCellFactory.pyo
# Compiled at: 2009-12-01 03:22:38
from proto.framework.Configurable import Configurable
from proto.gui.OrderedGeom import OrderedGeom

class MiniGameCellFactory(Configurable):

    def __init__(self, configPath):
        self.cells = []
        self.cellNames = []
        self.geometryOrder = {}
        self.effects = {}
        self.cellData = {}
        Configurable.__init__(self, configPath)
        self.initialize()
        self.loadGeometry()
        return

    def loadGeometry(self):
        cells = sorted(self.cellData.items())
        self.cells = [None]
        for (cellName, iniFile) in cells:
            geoms = OrderedGeom(iniFile, self.geometryOrder).asTuple()
            modifiedGeoms = []
            for geom in geoms:
                if geom:
                    sequenceNodes = geom.findAllMatches('**/+SequenceNode')
                    if sequenceNodes:
                        modifiedGeoms.append(sequenceNodes[0])
                        if len(sequenceNodes) > 1:
                            logging.warning('More than one sequenceNode found on geom %s - only using 1st.', geom)
                    else:
                        modifiedGeoms.append(geom)

            self.cells.append(tuple(modifiedGeoms))
            self.cellNames.append(cellName)

        return

    def getCellIndexByName(self, name):
        if name in self.cellNames:
            return self.cellNames.index(name) + 1
        else:
            return 0
        return

    def getCellByName(self, name):
        return self.cells[self.getCellIndexByName(name)]

    def loadCellsData(self, data):
        self.cellData = data
        return

    def loadGeometryOrderData(self, data):
        self.geometryOrder = data
        return


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\SelectionLogicMixin.pyo
# Compiled at: 2009-12-01 03:22:38
from proto.engine.TextureModel import TextureModel
from proto.engine.MouseCursor import MouseCursor
from client.libs.minigames.core.SimpleInterval import SimpleInterval, buildIntervalName

class SelectionLogicMixin:

    def __init__(self):
        self.currentMarkType = -1
        self.selectionModel = None
        self.areaSelection = []
        self.areaSelectionIntervalMaker = None
        self.areaSelectionInterval = None
        self.selectionCallBack = None
        self.markingColorScaleCallback = None
        self.markClickCallback = None
        self.mouseOverCellIndex = None
        self.highLightCells = False
        self.markingColorScale = None
        self.markingColorScales = None
        self.markingScale = None
        self.markingColor = None
        self.effectMarker = None
        self.markerModel = None
        self.toolMouseCursor = None
        self.normalMouseCursor = None
        return

    def resetSelectionLogic(self):
        self.mouseOverCellIndex = None
        self.stopMarking()
        self.areaSelectionInterval = None
        return

    def startMarking(self, areaTypeId, callBack=None, selectionCallBack=None, effectName=None, markingColorScaleCallback=None, startCellIndex=None):
        self.selectionCallBack = selectionCallBack
        self.markingColorScaleCallback = markingColorScaleCallback
        self.currentMarkType = areaTypeId
        self.markClickCallback = callBack
        if effectName and self.effectMarker and effectName in self.effectMarker:
            self.selectionModel = self.effectMarker[effectName]
        else:
            self.selectionModel = self.markerModel
        if effectName and self.markingColorScales and effectName in self.markingColorScales:
            self.markingColor = self.markingColorScales[effectName]
        else:
            self.markingColor = self.markingColorScale
        if startCellIndex is not None:
            self.mouseOverCellIndex = startCellIndex
            self.updateCurrentSelection()
        self.setToolMouseCursor(True)
        return

    def setToolMouseCursor(self, useTool):
        mouseCursor = MouseCursor.getSingleton()
        if mouseCursor:
            if useTool:
                if self.toolMouseCursor:
                    mouseCursor.setCurrent(self.toolMouseCursor)
            elif self.normalMouseCursor:
                mouseCursor.setCurrent(self.normalMouseCursor)
        return

    def stopMarking(self):
        self.setToolMouseCursor(False)
        self.unselectArea()
        self.currentMarkType = -1
        self.markClickCallback = None
        return

    def markingCompletedHandler(self, index):
        ret = False
        currentMarkType = self.currentMarkType
        markClickCallback = self.markClickCallback
        self.stopMarking()
        if markClickCallback:
            ret = markClickCallback(currentMarkType, index)
            if ret is None:
                ret = True
        return ret

    def updateCurrentSelection(self):
        if self.currentMarkType >= 0 and self.mouseOverCellIndex:
            self.selectArea(self.currentMarkType, self.mouseOverCellIndex, True)
        return

    def selectArea(self, areaTypeId, rootIndex, forceReselection=False, doNewSelection=True, highLightCells=False):
        grid = self._getGridToSelect()
        if grid:
            newAreaSelection = grid.getSelectionList(areaTypeId, rootIndex)
            if self.areaSelection == newAreaSelection and not forceReselection:
                return
            if len(self.areaSelection) > 0:
                self.unselectArea()
            if doNewSelection:
                self.highLightCells = highLightCells
                self.areaSelection = grid.getSelectionList(areaTypeId, rootIndex)
                self.areaSelectionInterval = grid.doGroupSelection(rootIndex, self.areaSelection, highLightCells, self.selectionModel, self.areaSelectionIntervalMaker, self.markingColor, self.markingScale, self.selectionCallBack, self.markingColorScaleCallback)
                if self.areaSelectionInterval:
                    self.areaSelectionInterval.loop()
        return

    def _getGridToSelect(self):
        return self.grid

    def unselectArea(self):
        if self.areaSelectionInterval:
            self.areaSelectionInterval.finish()
            self.areaSelectionInterval = None
        if self.grid:
            self.grid.undoGroupSelection(self.areaSelection, self.highLightCells)
        self.areaSelection = []
        return

    def enterStoneCallBack(self, cell, mouseWatcher, highLightCells=False):
        if self.currentMarkType >= 0:
            self.selectArea(self.currentMarkType, cell.cellIndex, highLightCells=highLightCells)
        self.mouseOverCellIndex = cell.cellIndex
        return

    def leaveStoneCallBack(self, cell, mouseWatcher):
        return

    def selectStoneCallBack(self, cell, mouseWatcher):
        if self.gameFinished:
            return
        if self.currentMarkType >= 0:
            if len(self.areaSelection) > 0:
                self.markingCompletedHandler(cell.cellIndex)
        return

    def setMarkingColorScale(self, colorScale):
        self.markingColorScale = colorScale
        return

    def loadMarkingColorScalesData(self, data):
        self.markingColorScales = data
        return

    def setMarkingScale(self, markingScale):
        self.markingScale = markingScale
        return

    def setMarkerModel(self, data):
        self.markerModel = TextureModel(data)
        return

    def setToolMouseCursor(self, data):
        self.toolMouseCursor = data
        return

    def setNormalMouseCursor(self, data):
        self.normalMouseCursor = data
        return

    def loadAreaSelectionIntervalData(self, data):
        self.areaSelectionIntervalMaker = SimpleInterval(buildIntervalName(self, 'areaSelection'), data)
        return

    def loadEffectMarkerData(self, data):
        self.effectMarker = {}
        for (key, value) in list(data.items()):
            model = TextureModel(value)
            if model is not None:
                model.setClipPlaneOff(10)
            self.effectMarker[key] = model

        return


# return  # was bare module-level return

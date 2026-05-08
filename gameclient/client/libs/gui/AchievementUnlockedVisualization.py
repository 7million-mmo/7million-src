# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\AchievementUnlockedVisualization.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from client.libs.gui.gamegui.AchievementUnlockedWidget import AchievementUnlockedWidget
from proto.framework.Singleton import Singleton
import client.libs.globalObjects as globalObjects

class AchievementUnlockedVisualization(Singleton):

    def __init__(self):
        self.__auWidget = AchievementUnlockedWidget('data/config/achievementUnlockedWidget.ini')
        self.__displayedWidgetPositions = []
        return

    def displayAchievementUnlockedWidget(self, medalType, name, title):
        widget = self.__auWidget.createWidget(name, title, medalType)
        if widget:
            widget.reparentTo(globalObjects.getTopLeft4by3())
            if self.__displayedWidgetPositions:
                lastWidgetPos = self.__displayedWidgetPositions[-1]
                pos = lastWidgetPos + self.__auWidget.offset
                widget.setPos(pos)
            widget.setBin('gui-popup', 2)
            newPos = widget.getPos()
            self.__displayedWidgetPositions.append(newPos)
            self.__auWidget.interval(widget, self.__displayedWidgetPositions.remove, newPos).start()
        return


# return  # was bare module-level return

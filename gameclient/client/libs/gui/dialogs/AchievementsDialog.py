# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\AchievementsDialog.pyo
# Compiled at: 2009-12-01 03:22:27
import logging
from panda3d.core import Vec3, Vec4, NodePath
from proto.framework.pcast import cast
from proto.framework.IndentedFileParser import parse, buildChildLists, ParserNode
from proto.framework.Configurable import Configurable
from proto.framework.TextCatalog import TextCatalog
from proto.engine.TextureModel import TextureModel
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.DuplicateGuiElementsMixin import DuplicateGuiElementsMixin

class AchievementsDialog(GuiBuilder, Configurable, DuplicateGuiElementsMixin):

    def __init__(self, configPath, achievementLog):
        GuiBuilder.__init__(self)
        self.windowLayout = None
        self.valueIcons = {}
        self.uncompletedColor = Vec4(1, 1, 1, 1)
        self.uncompletedTextColor = Vec4(1, 1, 1, 1)
        self.completedColor = Vec4(1, 1, 1, 1)
        self.guiElementCache = {}
        Configurable.__init__(self, configPath)
        self.initialize()
        nodes = self.readNodes(self.windowLayout)
        self.modifyNodes(nodes, achievementLog)
        nodes = buildChildLists(nodes)
        self.buildGuiElementsFromChildList(nodes, self.getConstants())
        self.updateCategoryNames(achievementLog)
        self.update(achievementLog)
        return

    def destroy(self):
        self.guiElementCache = {}
        GuiBuilder.destroy(self)
        return

    def getConstants(self):
        return {}

    def modifyNodes(self, nodes, achievementLog):
        self.modifyCategoryNodes(nodes, achievementLog)
        self.modifyAchievementNodes(nodes, achievementLog)
        return

    def modifyCategoryNodes(self, nodes, achievementLog):
        categories = achievementLog.getAchievementsCategories()
        (templateIdxStart, templateNodes) = self.extractTemplate(nodes, 'achievementCategoryTemplate')
        if templateIdxStart >= 0:
            insertIndex = templateIdxStart
            for i in range(0, len(categories) + 1):
                for (idx, templateNode) in enumerate(templateNodes):
                    node = ParserNode(templateNode)
                    if node.args.get('name', None) == 'achievementTypeChooser':
                        if i > 0:
                            node.args['textCatalog'] = 'TextCatalog.ACHIEVEMENTS'
                            node.args['textID'] = categories[i - 1]
                        node.args['extraArgs'] = [
                         i]
                    if node.parent:
                        if node.parent in templateNodes:
                            parentIndex = templateNodes.index(node.parent)
                            node.parent = nodes[insertIndex + parentIndex - idx]
                    nodes.insert(insertIndex, node)
                    insertIndex = insertIndex + 1

        else:
            logging.warning("modifyCategoryNodes 'achievementCategoryTemplate' not found in layout file")
        return

    def getElementByName(self, name):
        if name in self.guiElementCache:
            element = self.guiElementCache[name]
        else:
            element = GuiBuilder.getElementByName(self, name)
            self.guiElementCache[name] = element
        return element

    def __hasSubAchievementProgress(self, subAchievement):
        return not subAchievement.isFullAchievement and subAchievement.getAchievementType() == 'AchievementProgress'

    def modifyAchievementNodes(self, nodes, achievementLog):
        categories = achievementLog.getAchievementsCategories()
        templates = {}
        for templateName in ['AchievementMetaSub', 'AchievementBool', 'AchievementProgress', 'AchievementMeta']:
            templates[templateName] = self.extractTemplate(nodes, templateName + 'Template')

        numSubGroups = self.__getNumMetaSubGroups(templates['AchievementMeta'][1])
        nodes = buildChildLists(nodes)
        (tabTemplateIdxStart, tabTemplateNodes) = self.extractTemplate(nodes, 'achievementCategoryTabTemplate')
        if tabTemplateIdxStart >= 0:
            insertIndex = tabTemplateIdxStart
            templateParent = None
            for category in categories:
                for (idx, tabTemplateNode) in enumerate(tabTemplateNodes):
                    node = ParserNode(tabTemplateNode)
                    if node.args.get('name', None) == 'categoryTitel':
                        node.args['name'] = category + 'categoryTitel'
                    elif node.args.get('name', None) == 'achievementsList':
                        templateParent = node
                        node.args['name'] = 'achievementsList' + category
                    if node.parent:
                        if node.parent in tabTemplateNodes:
                            parentIndex = tabTemplateNodes.index(node.parent)
                            node.parent = nodes[insertIndex + parentIndex - idx]
                    nodes.insert(insertIndex, node)
                    insertIndex += 1

                achievementIDs = achievementLog.getAchievementsForCategory(category)
                for achievementID in achievementIDs:
                    achievement = achievementLog.getAchievement(achievementID)
                    if achievement:
                        templateName = achievement.getAchievementType()
                        templateNodes = templates.get(templateName, (None, None))[1]
                        subGroups = []
                        if templateNodes is not None:
                            for (idx, templateNode) in enumerate(templateNodes):
                                node = ParserNode(templateNode)
                                addNode = True
                                if node.args.get('name', None) == templateName + 'Template':
                                    node.args['name'] = 'Archievement' + str(achievementID)
                                elif node.args.get('name', None) == 'valueIcon':
                                    valueIconGeomIni = self.valueIcons.get(achievement.value, None)
                                    node.args['geom'] = (valueIconGeomIni, "{'_disabled':1}")
                                elif node.args.get('name', None) == 'achievementName':
                                    node.args['textParams'] = {'achievementName': (achievement.getName())}
                                elif node.args.get('name', None) == 'achievementDescription':
                                    node.args['textParams'] = {'achievementDescription': (achievement.getDescription())}
                                elif node.args.get('name', None) == 'achievementTitle':
                                    addNode = achievement.hasTitle()
                                    if addNode:
                                        node.args['textParams'] = {'achievementTitle': (achievement.getTitle())}
                                if not addNode:
                                    node.type = 'HorizontalGroup'
                                    node.args = {'border': 0, 'spacing': 0}
                                if node.parent:
                                    if node.parent in templateNodes:
                                        parentIndex = templateNodes.index(node.parent)
                                        node.parent = nodes[insertIndex + parentIndex - idx]
                                    elif idx == 0:
                                        node.parent = templateParent
                                nodes.insert(insertIndex, node)
                                if node.args.get('name', '').startswith('AchievementSubGroup'):
                                    subGroups.insert(0, (node, insertIndex))
                                insertIndex += 1

                        currentSubGroup = len(subGroups) - 1
                        for (groupNode, subGroupIndex) in subGroups:
                            groupInsertIndex = subGroupIndex + 1
                            for subArchievmentID in achievement.subAchievements[currentSubGroup::numSubGroups]:
                                subAchievement = achievementLog.getAchievement(subArchievmentID)
                                if subAchievement.hasName():
                                    hasSubAchievementProgress = self.__hasSubAchievementProgress(subAchievement)
                                    subTemplateNodes = templates.get('AchievementMetaSub', (None,
                                                                                            None))[1]
                                    if subTemplateNodes is not None:
                                        for (subIdx, subTemplateNode) in enumerate(subTemplateNodes):
                                            node = ParserNode(subTemplateNode)
                                            addNode = True
                                            if node.args.get('name', None) == 'subAchievementName':
                                                if hasSubAchievementProgress:
                                                    addNode = False
                                                else:
                                                    node.args['textParams'] = {'achievementName': (subAchievement.getName())}
                                            if node.args.get('name', '').startswith('subAchievementProgress'):
                                                addNode = hasSubAchievementProgress
                                            if not addNode:
                                                node.type = 'HorizontalGroup'
                                                node.args = {'border': 0, 'spacing': 0}
                                            if node.parent:
                                                if node.parent in subTemplateNodes:
                                                    parentIndex = subTemplateNodes.index(node.parent)
                                                    node.parent = nodes[groupInsertIndex + parentIndex - subIdx]
                                                elif subIdx == 0:
                                                    node.parent = groupNode
                                            nodes.insert(groupInsertIndex, node)
                                            groupInsertIndex += 1
                                            insertIndex += 1

                                currentSubGroup -= 1

        else:
            logging.warning("modifyAchievementNodes 'achievementCategoryTabTemplate' not found in layout file")
        return

    def __getNumMetaSubGroups(self, templateNodes):
        ret = 0
        if templateNodes:
            for node in templateNodes:
                if node.args.get('name', '').startswith('AchievementSubGroup'):
                    ret += 1

        return ret

    def update(self, achievementLog, achievementsToUpdate=[]):
        self.updateSummary(achievementLog)
        self.changeAchievmentOrder(achievementLog)
        if not achievementsToUpdate:
            achievementIDs = []
            categories = achievementLog.getAchievementsCategories()
            for category in categories:
                achievementIDs.extend(achievementLog.getAchievementsForCategory(category))

            achievementsToUpdate = [achievementID for achievementID in achievementIDs]
        self.updateAchievements(achievementLog, achievementsToUpdate)
        self.updateRecent(achievementLog)
        return

    def updateCategoryNames(self, achievementLog):
        categories = achievementLog.getAchievementsCategories()
        for category in categories:
            elem = self.getElementByName(category + 'categoryTitel')
            if elem:
                elem.updateTextParams(categoryName=TextCatalog.getAchievements(category))

        return

    def updateSummary(self, achievementLog):
        for (elemName, val) in zip(['numDiamonds', 'numGolds', 'numSilver', 'numBronze'], achievementLog.getAchievementsSummary()):
            elem = self.getElementByName(elemName)
            if elem:
                elem['text'] = str(val)

        elem = self.getElementByName('countLabel')
        if elem:
            (achievementsCompleted, numAchievements) = achievementLog.getAchievementsCompleted()
            elem.updateTextParams(achievementsCompleted=achievementsCompleted, numAchievements=numAchievements)
        elem = self.getElementByName('countGroup')
        if elem:
            elem.update()
        return

    def updateRecent(self, achievementLog):
        recentFrames = self.getElementsByNames(['recentReferenceFrame'])
        recentAchievementIDs = achievementLog.getRecentAchievements(len(recentFrames))
        for (idx, achievementID) in enumerate(recentAchievementIDs):
            achievement = achievementLog.getAchievement(achievementID)
            elem = self.getElementByName('Archievement' + str(achievement.stableID))
            recentFrame = recentFrames[idx]
            if elem and recentFrame:
                recentFrame['geom'] = None
                npi = NodePath('recentAchievmentInstance' + str(achievement.stableID))
                npi = elem.frame.instanceTo(npi)
                np = NodePath('recentAchievment' + str(achievement.stableID))
                npi.reparentTo(np)
                recentFrame.guiItem.setFrame(elem.frame.guiItem.getFrame())
                np.setPos(-elem.frame.getPos())
                recentFrame['geom'] = np

        recentAchievementsList = self.getElementByName('recentAchievementsList')
        if recentAchievementsList:
            recentAchievementsList.update()
        recentScrollWindow = self.getElementByName('recentScrollWindow')
        if recentScrollWindow:
            recentScrollWindow.scrolledFrame.updateCanvasSize(recentAchievementsList.getDimensions())
            recentScrollWindow.update()
        return

    def updateAchievements(self, achievementLog, achievements):
        for achievement in achievements:
            self.updateAchievement(achievement, achievementLog)

        return

    def changeAchievmentOrder(self, achievementLog):
        categories = achievementLog.getAchievementsCategories()
        for category in categories:
            achievementIDs = achievementLog.getAchievementsForCategory(category)
            elem = self.getElementByName('achievementsList' + category)
            if elem:
                newElementList = []
                for achievementID in achievementIDs:
                    achievmentElement = self.getElementByName('Archievement' + str(achievementID))
                    newElementList.append(achievmentElement)

                elem.elements = newElementList
                elem.update()

        return

    def updateAchievement(self, achievement, achievementLog):
        elem = self.getElementByName('Archievement' + str(achievement.stableID))
        if elem:
            for texteElem in elem.getAllElements(['achievementName', 'achievementTitle', 'achievementDescription', 'subAchievementName']):
                if achievement.isCompleted():
                    texteElem['text_fg'] = texteElem.getTextFg()
                else:
                    texteElem['text_fg'] = self.uncompletedTextColor

            for achievementValueIcon in elem.getAllElements(['valueIcon']):
                if achievement.isCompleted():
                    achievementValueIcon.guiItem.setState(0)
                else:
                    achievementValueIcon.guiItem.setState(1)

            for achievementDateAndTime in elem.getAllElements(['achievementDateAndTime']):
                if achievement.isCompleted():
                    achievementDateAndTime.show()
                    achievementDateAndTime.updateTextParams(date=achievement.getFormatedDateString(), time=achievement.getFormatedTimeString())
                else:
                    achievementDateAndTime.hide()

            for achievementProgress in elem.getAllElements('achievementProgress'):
                achievementProgress.update(achievement.progress)

            if achievement.getAchievementType() == 'AchievementMeta':
                subAchievmentsProgress = []
                subAchievments = []
                for subAchievmentID in achievement.subAchievements:
                    subAchievement = achievementLog.getAchievement(subAchievmentID)
                    if self.__hasSubAchievementProgress(subAchievement):
                        subAchievmentsProgress.append(subAchievement)
                    if subAchievement.hasName():
                        subAchievments.append(subAchievement)

                for (idx, subAchievementIcon) in enumerate(elem.getAllElements('subAchievementIcon')):
                    subAchievement = subAchievments[idx]
                    if subAchievement.isCompleted():
                        subAchievementIcon.guiItem.setState(2)
                    else:
                        subAchievementIcon.guiItem.setState(0)

                for (idx, subAchievementProgress) in enumerate(elem.getAllElements('subAchievementProgress')):
                    subAchievement = subAchievmentsProgress[idx]
                    subAchievementProgress.update(subAchievement.progress)

            for updateGroup in elem.getAllElements('updateGroup'):
                updateGroup.update()

            if hasattr(elem, 'fill'):
                if achievement.isCompleted():
                    elem.fill.setColorScale(self.completedColor)
                else:
                    elem.fill.setColorScale(self.uncompletedColor)
        return

    def achievementTypeChooserClickHandler(self, categoryIdx):
        elem = self.getElementByName('categorySwitch')
        if elem:
            elem.tabSelected(categoryIdx)
        return

    def closeButtonClickHandler(self):
        self.stash()
        return

    def setWindowLayout(self, configPath):
        self.windowLayout = configPath
        return

    def setCompletedColor(self, color):
        self.completedColor = color
        return

    def setUncompletedColor(self, color):
        self.uncompletedColor = color
        return

    def setUncompletedTextColor(self, color):
        self.uncompletedTextColor = color
        return

    def loadValueIconsData(self, data):
        for (key, value) in list(data.items()):
            castedKey = cast(key)
            self.valueIcons[castedKey] = value
            self.geom = TextureModel(value)

        return


# return  # was bare module-level return

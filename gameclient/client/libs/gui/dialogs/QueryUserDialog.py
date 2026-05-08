# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\QueryUserDialog.pyo
# Compiled at: 2009-12-01 03:22:27
from panda3d.core import Vec3
import logging
from proto.framework.TextCatalog import TextCatalog
from proto.framework.Configurable import Configurable
from proto.framework.IndentedFileParser import parse, buildChildLists, ParserNode
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.DuplicateGuiElementsMixin import DuplicateGuiElementsMixin

class QueryUserDialog(GuiBuilder, Configurable, DuplicateGuiElementsMixin):

    def __init__(self, configPath, style, sourceName, titleID, textID, answerList, buttonClickFallBack):
        self.sourceName = sourceName
        self.titleID = titleID
        self.textID = textID
        self.answerList = answerList
        self.buttonClickFallBack = buttonClickFallBack
        self.layoutFiles = {}
        Configurable.__init__(self, configPath)
        self.initialize()
        GuiBuilder.__init__(self)
        layoutFile = self.layoutFiles.get('%s' % style, '')
        if layoutFile:
            nodes = self.readNodes(layoutFile)
            nodes = self.modifyNodes(nodes)
            nodes = buildChildLists(nodes)
            self.buildGuiElementsFromChildList(nodes, self.getConstants())
        return

    def destroy(self):
        GuiBuilder.destroy(self)
        return

    def readNodes(self, layoutFile):
        nodes = buildChildLists(parse(layoutFile, True))
        return nodes

    def getConstants(self):
        return {'$sourceName': (self.sourceName), '$title': (self.getText(self.titleID)), 
           '$text': (self.getTextParsedForIcons(self.textID, sourceName=self.sourceName))}

    def getText(self, resourceID, **kwds):
        if resourceID:
            text = TextCatalog.getScript(resourceID, decodeStringEscape=True, **kwds)
        else:
            text = ''
        return text

    def getTextParsedForIcons(self, resourceID, **kwds):
        return self.getText(resourceID, **kwds).replace('\x06', '\x01icon\x01\x05').replace('\x07', '\x05\x02')

    def modifyNodes(self, nodes):
        nodes = DuplicateGuiElementsMixin.modifyNodes(self, nodes)
        if len(self.answerList) > 1:
            self.modifyButtonNodes(nodes, 'buttonTemplate', self.answerList[1:])
        else:
            self.modifyButtonNodes(nodes, 'buttonTemplate', [])
        if len(self.answerList) > 0:
            self.modifyButtonNodes(nodes, 'defaultButtonTemplate', [self.answerList[0]])
        else:
            self.modifyButtonNodes(nodes, 'defaultButtonTemplate', [])
        return nodes

    def modifyButtonNodes(self, nodes, buttonName, answerList):
        (templateIdxStart, templateNodes) = self.extractTemplate(nodes, buttonName)
        if templateIdxStart >= 0:
            numDuplicates = len(answerList)
            insertIndex = templateIdxStart
            for i in range(0, numDuplicates):
                (answerID,) = answerList[i]
                for (idx, templateNode) in enumerate(templateNodes):
                    node = ParserNode(templateNode)
                    if 'text' in node.args:
                        node.args['text'] = self.getText(answerID)
                    if 'command' in node.args:
                        node.args['command'] = self.buttonClickFallBack
                    if 'extraArgs' in node.args:
                        node.args['extraArgs'] = [
                         answerID]
                    if node.parent:
                        if node.parent in templateNodes:
                            parentIndex = templateNodes.index(node.parent)
                            node.parent = nodes[insertIndex + parentIndex - idx]
                    nodes.insert(insertIndex, node)
                    insertIndex = insertIndex + 1

        else:
            logging.warning("modifyItemSlotNodes '" + buttonGroupName + "' not found in ini file")
        return

    def loadLayoutFilesData(self, data):
        self.layoutFiles = data
        return


# return  # was bare module-level return

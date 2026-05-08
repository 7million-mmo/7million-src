# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\gamegui\DialogWindow.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from proto.framework.IndentedFileParser import parse, buildChildLists, copyNodeList, ParserNode
from client.libs.gui.GuiBuilder import GuiBuilder
from client.libs.gui.DuplicateGuiElementsMixin import DuplicateGuiElementsMixin

class DialogWindow(GuiBuilder, DuplicateGuiElementsMixin):

    def __init__(self, layoutFile, text, buttonTextIDs, buttonHandler, buttonHandlerParameters, descriptionText=''):
        GuiBuilder.__init__(self)
        nodes = buildChildLists(parse(layoutFile, True))
        nodes = self.modifyNodes(nodes, buttonTextIDs, buttonHandler, buttonHandlerParameters)
        nodes = buildChildLists(nodes)
        self.buildGuiElementsFromChildList(nodes, self.getConstants(text, descriptionText))
        return

    def destroy(self):
        GuiBuilder.destroy(self)
        return

    def getConstants(self, text, descriptionText):
        constants = {}
        constants['$contentText'] = text
        constants['$descriptionText'] = descriptionText
        return constants

    def modifyNodes(self, nodes, buttonTextIDs, buttonHandler, buttonHandlerParameters):
        (templateIdxStart, templateNodes) = self.extractTemplate(nodes, 'buttonTemplate')
        if templateIdxStart >= 0 and buttonTextIDs and buttonHandler and buttonHandlerParameters:
            insertIndex = templateIdxStart
            for i in range(0, len(buttonTextIDs)):
                for (idx, templateNode) in enumerate(templateNodes):
                    node = ParserNode(templateNode)
                    nodeName = node.args.get('name', None)
                    if nodeName and nodeName == 'buttonTemplate':
                        node.args['name'] = 'button' + str(i)
                        node.args['textID'] = buttonTextIDs[i]
                        node.args['command'] = buttonHandler[i]
                        if buttonHandlerParameters[i]:
                            node.args['extraArgs'] = buttonHandlerParameters[i]
                        if node.parent:
                            if node.parent in templateNodes:
                                parentIndex = templateNodes.index(node.parent)
                                node.parent = nodes[insertIndex + parentIndex - idx]
                        nodes.insert(insertIndex, node)
                        insertIndex = insertIndex + 1

        elif templateNodes is None:
            logging.warning("element name 'buttonTemplate' not found in ini file")
        return nodes


# return  # was bare module-level return

# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\DuplicateGuiElementsMixin.pyo
# Compiled at: 2009-12-01 03:22:30
import logging
from proto.framework.IndentedFileParser import parse, buildChildLists, ParserNode

class DuplicateGuiElementsMixin:

    def readNodes(self, layoutFile):
        nodes = buildChildLists(parse(layoutFile, True))
        return nodes

    def getExcludeElements(self):
        excludes = []
        return excludes

    def modifyNodes(self, nodes):
        ret = []
        excludeList = self.getExcludeElements()
        idx = 0
        while idx < len(nodes):
            node = nodes[idx]
            exclude = False
            if node and node.args and 'name' in list(node.args.keys()):
                exclude = node.args['name'] in excludeList
                if exclude:
                    idx = self._getLastChildNode(nodes, idx) - 1
            if not exclude:
                ret.append(node)
            idx = idx + 1

        return ret

    def findNodeWithName(self, name, nodes):
        for (index, node) in enumerate(nodes):
            if node and node.args and 'name' in list(node.args.keys()):
                if node.args['name'] == name:
                    return index

        return -1

    def _getLastChildNode(self, nodes, fromNodeIdx):
        if nodes[fromNodeIdx].children and len(nodes[fromNodeIdx].children) > 0:
            lastChildNode = nodes[fromNodeIdx].children[-1]()
            lastChildNodeIdx = nodes.index(lastChildNode)
            return self._getLastChildNode(nodes, lastChildNodeIdx)
        else:
            return fromNodeIdx + 1
        return

    def extractTemplate(self, nodes, templateName):
        templateIdxStart = self.findNodeWithName(templateName, nodes)
        templateNodes = None
        if templateIdxStart > 0:
            templateIdxEnd = self._getLastChildNode(nodes, templateIdxStart)
            templateNodes = []
            for idx in range(templateIdxStart, templateIdxEnd):
                templateNodes.append(nodes[idx])

            del nodes[templateIdxStart:templateIdxEnd]
        return (templateIdxStart, templateNodes)


# return  # was bare module-level return

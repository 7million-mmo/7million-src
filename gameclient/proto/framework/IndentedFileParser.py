# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\IndentedFileParser.pyo
# Compiled at: 2009-12-01 03:22:54
import re, logging, copy, weakref, codecs
from proto.framework.pcast import cast
WORD = '([A-Za-z_][a-zA-Z_0-9]*)'
OPTIONAL_WORD = WORD + '?'
LINE_RE = re.compile('(\\s*)(\\*?)\\s*' + WORD + '\\s*' + OPTIONAL_WORD + '\\s*\\:\\s*(.*)')

class ParserNode:

    def __init__(self, pn=None):
        if pn:
            self.type = pn.type
            self.free = pn.free
            self.name = pn.name
            self.args = copy.copy(pn.args)
            self.parent = pn.parent
        else:
            self.type = ''
            self.free = ''
            self.name = ''
            self.args = ''
            self.parent = None
        return

    def __str__(self):
        if self.parent:
            parentName = self.parent.name
            if not parentName:
                parentName = 'ID: ' + str(id(self.parent))
        else:
            parentName = 'None'
        return 'self: %s\ntype: %s\nfree: %s\nname: %s\nargs: %s\nparent: %s' % (id(self), self.type, self.free, self.name, self.args, parentName)


def __stripComment(line, commentHead):
    commentFound = line.find(commentHead)
    if commentFound != -1:
        line = line[:commentFound]
    return line


def parse(path, castArgs=False):
    lineNr = 0
    parents = []
    parentsIndent = [-1]
    nodes = []
    inFile = None
    if path:
        inFile = codecs.open(path, 'r', 'utf-8')
    if inFile:
        for line in inFile:
            if isinstance(line, bytes):
                line = line.decode('utf-8', errors='replace')
            lineNr += 1
            line = __stripComment(line, '#')
            line = __stripComment(line, ';')
            if line.strip():
                m = LINE_RE.match(line)
                if m:
                    pn = ParserNode()
                    nodes.append(pn)
                    (indent, pn.free, pn.type, pn.name, pn.args) = m.groups()
                    if castArgs:
                        pn.args = cast(pn.args)
                    indent = len(indent)
                    while indent <= parentsIndent[-1]:
                        parents.pop()
                        parentsIndent.pop()

                    if len(parents) > 0:
                        pn.parent = parents[-1]
                    parents.append(pn)
                    parentsIndent.append(indent)
                else:
                    logging.error("Syntax error in file '%s', line %d", path, lineNr)

    else:
        logging.error("Cannot open file '%s'", path)
    return nodes


def buildChildLists(nodes):
    for n in nodes:
        n.children = []
        if n.parent:
            n.parent.children.append(weakref.ref(n))

    return nodes


def copyNodeList(nodes):
    retNodes = []
    for (idx, templateNode) in enumerate(nodes):
        node = ParserNode(templateNode)
        if node.parent:
            if node.parent in nodes:
                parentIndex = nodes.index(node.parent)
                node.parent = retNodes[parentIndex]
        retNodes.append(node)

    retNodes = buildChildLists(retNodes)
    return retNodes


def getIndent(node):
    if node.parent:
        return getIndent(node.parent) + 1
    else:
        return 0
    return


def printNodeList(nodes):
    for node in nodes:
        indent = getIndent(node)
        print(' ' * indent * 4 + node.type + ':', node.args)

    return


# return  # was bare module-level return

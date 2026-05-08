# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\gui\utilities.pyo
# Compiled at: 2009-12-01 03:22:47


def isCursorOverGui():
    if base.win and base.mouseWatcherNode.hasMouse():
        return base.mouseWatcherNode.isOverRegion(base.mouseWatcherNode.getMouseX(), base.mouseWatcherNode.getMouseY())
    else:
        return 0
    return


def isCursorHidden():
    cursorHidden = False
    if base.win:
        props = base.win.getProperties()
        if base.mouseWatcherNode.hasMouse():
            cursorHidden = props.getCursorHidden()
    return cursorHidden


def hideAllTooltips():
    tooltips = aspect2d.findAllMatches('**/ToolTip')
    for tip in tooltips:
        tip.hide()

    return


def extractParams(kwds, prefix, cutPrefix=True):
    extracted = {}
    for (key, value) in list(kwds.items()):
        if key.startswith(prefix):
            kwds.pop(key)
            if cutPrefix:
                extracted[key[len(prefix):]] = value
            else:
                extracted[key] = value

    return extracted


def addDefaultParam(kwds, key, default):
    if key not in list(kwds.keys()):
        kwds[key] = default
    return


def mergeDictionaries(base, changes):
    merged = dict(base)
    merged.update(changes)
    return merged


# return  # was bare module-level return

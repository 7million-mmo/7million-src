# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\utilities.pyo
# Compiled at: 2009-12-01 03:22:54
import sys, os, itertools, logging, datetime
from math import floor, ceil
import types, gc
from panda3d.core import Filename, Point2, Point3, Vec3
from direct.task import Task
from functools import reduce

def __createTaskName(obj, task):
    clsName = obj.__class__.__name__
    if hasattr(obj, 'getName'):
        name = obj.getName()
        return '%s.%s(%s)' % (clsName, task, name)
    return '%s.%s(<%d>)' % (clsName, task, id(obj))


def createTask(taskFunc, taskName='', priority=0):
    return taskMgr.add(taskFunc, __createTaskName(taskFunc.__self__, taskName or taskFunc.__name__), priority)


def createDelayedTask(taskFunc, delay, taskName=''):
    return taskMgr.doMethodLater(delay, taskFunc, __createTaskName(taskFunc.__self__, taskName or taskFunc.__name__))


def removeTask(task):
    taskMgr.remove(task)
    return


def buildScreenshotFilename(basename='screenshot', directory='screenshots', format='png'):
    now = datetime.datetime.now()
    filename = now.strftime(basename + '_%y%m%d_%H%M%S')
    path = os.path.join(directory, filename + '.' + format)
    appendix = 0
    while os.path.exists(path):
        appendix += 1
        path = os.path.join(directory, filename + '_' + str(appendix) + '.' + format)

    return path


def saveScreenshot(directory='screenshots', format='png'):
    path = buildScreenshotFilename()
    base.win.saveScreenshot(Filename(path))
    logging.info("Saved screenshot '%s'", path)
    return


def delegate(self, call):
    func_name = call.__func__.func_name
    setattr(self, func_name, call)
    return


def diffs(lst1, lst2):
    return reduce((lambda x, y: x + y), itertools.starmap((lambda e1, e2: int(not e1 == e2)), zip(lst1, lst2)))


def nullGenerator():
    if False:
        yield
    return


def foreach(sequence, callable, *args, **kw):
    for element in sequence:
        callable(element, *args, **kw)

    return


def forEachCallMethodByName(sequence, methodName, *args, **kw):
    results = []
    for element in sequence:
        callable = getattr(element, methodName, None)
        if callable:
            results.append(callable(*args, **kw))

    return results


def mapPointToScreen(nodePath, point):
    p3 = base.cam.getRelativePoint(nodePath, point)
    p2 = Point2()
    if not base.camLens.project(p3, p2):
        return
    r2d = Point3(p2[0], 0, p2[1])
    a2d = aspect2d.getRelativePoint(render2d, r2d)
    return a2d


def snapToGrid(nodePath, gridSize):
    x, y, z = nodePath[0], nodePath[1], nodePath[2]
    return (floor(x / gridSize[0]) * gridSize[0], floor(y / gridSize[1]) * gridSize[1], floor(z / gridSize[2]) * gridSize[2])


def getBoundsOfModel(model, rotation=0.0):
    h = model.getH()
    model.setH(rotation)
    (minCorner, maxCorner) = model.getTightBounds()
    model.setH(h)
    delta = maxCorner - minCorner
    return (minCorner, maxCorner, Vec3(int(ceil(round(delta.getX(), 1))), int(ceil(round(delta.getY(), 1))), int(ceil(round(delta.getZ(), 1)))))


def writeIniFile(iniFilePath, input, output, template='[Configuration]\n\n[Model]\n%(output)s: %(input)s\n'):
    logging.info("writeIniFile: creating ini file for '%s'..." % input)
    fh = open(iniFilePath, 'w')
    fh.write(template % {'input': input, 'output': output})
    fh.close()
    return


def hasAttributes(object, attributes):
    return reduce(bool.__and__, [attr for attr in attributes])


def getRefcounts():
    d = {}
    sys.modules
    for m in list(sys.modules.values()):
        for sym in dir(m):
            o = getattr(m, sym)
            if type(o) is type:
                d[o] = sys.getrefcount(o)

    pairs = [cls for (cls, refcount) in list(d.items())]
    pairs.sort(reverse=True)
    return pairs


def getAllReferencesOfType(t):
    result = []
    for r in gc.get_referrers(t):
        if isinstance(r, t):
            result.append(r)

    return result


def printRefcounts(maxRefcounts=None):
    refcountList = getRefcounts()
    if maxRefcounts is not None:
        refcountList = refcountList[maxRefcounts]
    for (n, c) in refcountList:
        print('%10d %s (%s) instances: %d' % (n, c.__name__, str(c), len(getAllReferencesOfType(c))))

    return


def printUnreachableGarbage():
    garbageList = gc.garbage
    if len(garbageList) == 0:
        print('no garbage left')
    else:
        print('%d objects in garbage found: ' % len(garbageList))
        for garbageObj in garbageList:
            print(garbageObj)

    return


def toUnicode(string):
    if type(string) == unicode:
        return string
    try:
        return unicode(string.decode('utf8'))
    except UnicodeError:
        logging.error('Error encoding a unicode string - an empty string will be used instead')
        logging.info('string was %s', string)
        return u''

    return


def utf8Capitalize(string):
    return toUnicode(string).capitalize()


def utf8Lower(string):
    return toUnicode(string).lower()


BACKGROUND_THREAD_NAME = 'backgroundTasks'

def startBackgroundThread():
    taskMgr.setupTaskChain(BACKGROUND_THREAD_NAME, numThreads=1, threadPriority=0)
    return


class _DoMethodAfterNFrames:

    def __init__(self, framesToWait, method, args):
        self.__framesToWait = framesToWait
        self.__method = method
        self.__args = args
        return

    def taskFunction(self, task):
        self.__framesToWait -= 1
        if self.__framesToWait <= 0:
            self.__method(*self.__args)
            return Task.done
        return Task.cont


def doMethodAfterNFrames(framesToWait, method, args=[], priority=0):
    if framesToWait > 0:
        createTask(_DoMethodAfterNFrames(framesToWait, method, args).taskFunction, priority=priority)
    else:
        logging.error('Got a task to call immediately - ignoring')
    return


# return  # was bare module-level return

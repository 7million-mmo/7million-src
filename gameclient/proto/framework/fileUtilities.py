# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\fileUtilities.pyo
# Compiled at: 2009-12-01 03:22:54
import os, glob, fnmatch, dircache, logging, io
from hashlib import md5
from panda3d.core import VirtualFileSystem, Filename
import direct.stdpy.file

def OS_pathExists(path):
    return os.path.exists(path)


def OS_pathIsdir(path):
    return os.path.isdir(path)


def OS_getFileDate(path):
    exists = os.path.exists(path)
    date = 0
    if exists:
        stat = os.stat(path)
        date = stat.st_mtime
    return date


def OS_getFileSize(filehandle):
    # Plain os file handle: use fstat. Panda VFS / in-memory streams have
    # no real fd; fall back to a name-based stat or seek/tell.
    try:
        return os.fstat(filehandle.fileno()).st_size
    except (AttributeError, OSError, ValueError, io.UnsupportedOperation):
        pass
    name = getattr(filehandle, 'name', None) or getattr(filehandle, 'filename', None)
    if name and os.path.exists(name):
        try:
            return os.path.getsize(name)
        except OSError:
            pass
    try:
        pos = filehandle.tell()
        filehandle.seek(0, 2)
        size = filehandle.tell()
        filehandle.seek(pos)
        return size
    except Exception:
        return 0


def OS_getMatchingFiles(path, pattern):
    return glob.glob(os.path.join(path, pattern))


OS_open = __builtins__['open'] if isinstance(__builtins__, dict) else open
OS_file = __builtins__['open'] if isinstance(__builtins__, dict) else open  # 'file' removed in Py3
_vfs = VirtualFileSystem.getGlobalPtr()

def VFS_pathExists(path):
    return bool(_vfs.exists(Filename(path)))


def VFS_pathIsdir(path):
    return bool(_vfs.isDirectory(path))


def VFS_getFileDate(path):
    fh = _vfs.getFile(Filename(path), status_only=True)
    date = 0
    if fh:
        date = fh.getTimestamp()
    return date


def VFS_getFileSize(filehandle):
    # Newer direct.stdpy.file returns plain _io.TextIOWrapper /
    # StreamIOWrapper without the legacy ``filename``/``_file__stream``
    # attrs. Look up the path via ``.name`` (set by io.open) and ask the
    # VFS for its size; otherwise fall through to the OS implementation
    # which seeks/tells or fstats.
    name = getattr(filehandle, 'filename', None) or getattr(filehandle, 'name', None)
    if name:
        vfile = _vfs.getFile(Filename(name), status_only=True)
        if vfile is not None:
            return vfile.getFileSize()
    return OS_getFileSize(filehandle)


def VFS_getMatchingFiles(path, pattern):
    foundFiles = []
    result = _vfs.scanDirectory(Filename(path))
    if result:
        for i in range(result.getNumFiles()):
            filename = result.getFile(i).getFilename().getBasename()
            if fnmatch.fnmatch(filename, pattern):
                foundFiles.append(fixedJoin(path, filename))

    return foundFiles


def fixPath(path):
    return path.replace(os.sep, '/')


def fixedJoin(lhs, rhs):
    return fixPath(os.path.join(lhs, rhs))


def fileMD5(path, blocksize=1024):
    m = md5()
    if pathExists(path):
        fh = file(path, 'rb')
        data = [1]
        accumulated = 0
        while len(data) > 0:
            data = fh.read(blocksize)
            accumulated += len(data)
            m.update(data)

        fh.close()
    else:
        logging.warning("Cannot compute MD5 of '%s': the file doesn't exist", path)
    return m.digest()


__pathExistsFunc = OS_pathExists
__pathIsdirFunc = OS_pathIsdir
__getFileDateFunc = OS_getFileDate
__getFileSizeFunc = OS_getFileSize
__getMatchingFilesFunc = OS_getMatchingFiles

def pathExists(path):
    global __pathExistsFunc
    return __pathExistsFunc(path)


def pathIsdir(path):
    global __pathIsdirFunc
    return __pathIsdirFunc(path)


def getFileDate(path):
    global __getFileDateFunc
    return __getFileDateFunc(path)


def getFileSize(filehandle):
    global __getFileSizeFunc
    return __getFileSizeFunc(filehandle)


def getMatchingFiles(path, pattern):
    global __getMatchingFilesFunc
    return __getMatchingFilesFunc(path, pattern)


def switchFileFunctionsToVFS():
    global __getFileDateFunc
    global __getFileSizeFunc
    global __getMatchingFilesFunc
    global __pathExistsFunc
    global __pathIsdirFunc
    from proto.framework.Configurable import Configurable
    from proto.framework.VFSConfigurableCache import VFSConfigurableCache
    __builtins__['open'] = direct.stdpy.file.open
    __builtins__['file'] = getattr(direct.stdpy.file, 'file', direct.stdpy.file.open)
    Configurable._Configurable__cache = VFSConfigurableCache()
    __pathExistsFunc = VFS_pathExists
    __pathIsdirFunc = VFS_pathIsdir
    __getFileDateFunc = VFS_getFileDate
    __getFileSizeFunc = VFS_getFileSize
    __getMatchingFilesFunc = VFS_getMatchingFiles
    return


def switchFileFunctionsToOS():
    global __getFileDateFunc
    global __getFileSizeFunc
    global __getMatchingFilesFunc
    global __pathExistsFunc
    global __pathIsdirFunc
    from proto.framework.Configurable import Configurable, ConfigurableCache
    __builtins__['open'] = OS_open
    __builtins__['file'] = OS_file  # Py3: same as open
    Configurable._Configurable__cache = ConfigurableCache()
    __pathExistsFunc = OS_pathExists
    __pathIsdirFunc = OS_pathIsdir
    __getFileDateFunc = OS_getFileDate
    __getFileSizeFunc = OS_getFileSize
    __getMatchingFilesFunc = OS_getMatchingFiles
    return


def correctPathCase(path):
    if path and os.path.exists(path):
        path = fixPath(path)
        pathcomponents = path.split('/')
        currentPath = ''
        fixedPath = ''
        for pc in pathcomponents:
            currentPath = os.path.join(currentPath, pc)
            dirpath = os.path.split(os.path.realpath(currentPath))[0]
            if os.path.exists(dirpath):
                files = dircache.listdir(dirpath)
                if pc in files or pc == '.' or pc == '..':
                    fixedPath = os.path.join(fixedPath, pc)
                else:
                    filesLower = [filename for filename in files]
                    pcLower = pc.lower()
                    if pcLower in filesLower:
                        idx = filesLower.index(pcLower)
                        fixedPath = os.path.join(fixedPath, files[idx])
            else:
                return path

        return fixPath(fixedPath)
    return path


# return  # was bare module-level return

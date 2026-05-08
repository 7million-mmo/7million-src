# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\Resource.pyo
# Compiled at: 2009-12-01 03:22:54
import logging, re, sys, os, glob
from proto.framework.Configurable import Configurable
from proto.framework.ResourceManager import ResourceManager
from proto.framework.cast import cast
from proto.framework.fileUtilities import getFileDate, fixPath
from functools import reduce

class ExportProperty:
    FILENAME_RE = re.compile('^\\s*([^\t\n\r\x0c\x0b \\(]+)\\s*(.*)$')
    OPTION_RE = re.compile('^\\s*(?:(\\w+)\\(' + '([^\\(]*)' + '\\))\\s*(.*)$')

    def __init__(self, key=None, data=None, converter=None):
        self.outputFilename = key
        self.converter = converter
        self.inputFilename = ''
        self.options = {}
        if data:
            self.parse(data)
        return

    def generatePostEgg2Bam(self, egg2BamOptions=None):
        binary = ExportProperty(converter='Egg2Bam')
        binary.inputFilename = self.outputFilename
        binary.outputFilename = binary.inputFilename
        if egg2BamOptions:
            binary.options = egg2BamOptions
        return binary

    def generatePostBam2Pz(self):
        compress = ExportProperty(converter='Bam2Pz')
        compress.inputFilename = self.outputFilename
        compress.outputFilename = compress.inputFilename
        return compress

    def generatePostEgg2BamPz(self, egg2BamOptions=None):
        binary = self.generatePostEgg2Bam(egg2BamOptions)
        compress = binary.generatePostBam2Pz()
        return (
         binary, compress)

    def parse(self, data):
        m = ExportProperty.FILENAME_RE.match(data)
        if m:
            self.inputFilename = m.group(1)
            rest = m.group(2)
            while rest:
                m = ExportProperty.OPTION_RE.match(rest)
                if m:
                    optname = '-' + m.group(1)
                    optval = cast(m.group(2))
                    rest = m.group(3)
                    self.options[optname] = optval
                else:
                    logging.error('ResourceProporty.parse: syntax error (options format broken)')
                    rest = ''

        else:
            logging.error('ResourceProporty.parse: syntax error (naming broken)')
        return

    def getOptionsString(self):
        optionsString = ''
        for (optname, optvalue) in list(self.options.items()):
            optionsString = optionsString + ' %s %s' % (optname, optvalue)

        return optionsString

    def __str__(self):
        return 'ExportProperty <inputFile: %s, outputFile: %s, converter: %s, options: %s>' % (self.inputFilename, self.outputFilename, self.converter, self.options)


class Resource(Configurable):

    def __init__(self, configPath, forceExport=False, loadImmediate=True):
        self.__exportFailed = True
        self.__exportSteps = []
        Configurable.__init__(self, configPath)
        self.__skipExport = self.pop('skipExport', False)
        self.loaded = False
        self.initialize()
        if loadImmediate:
            self._load(forceExport)
        else:
            self.resetExportSteps()
            self.export(forceExport)
        return

    def exportFailed(self):
        return self.__exportFailed

    def addExportStep(self, exportStep):
        self.__exportSteps.append(exportStep)
        return

    def extendExportSteps(self, exportSteps):
        self.__exportSteps.extend(exportSteps)
        return

    def getExportStep(self, index):
        return self.__exportSteps[index]

    def resetExportSteps(self):
        self.__exportSteps = []
        return

    def copyTo(self, newParent, sort=0):
        model = self.__class__(self.path)
        model.reparentTo(newParent, sort)
        return model

    def _load(self, forceExport):
        if not self.loaded:
            self.resetExportSteps()
            self.export(forceExport)
            self.loaded = True
            return True
        return False

    def _unload(self):
        if self.loaded:
            self.loaded = False
            return True
        return False

    def reload(self, forceReload=False, forceExport=False):
        if forceReload and self.loaded:
            self._unload()
        self.load()
        if forceReload:
            self._load(forceExport)
        self.initialize()
        return

    def export(self, forceExport):
        result = False
        self.resetExportSteps()
        self.__exportFailed = not result
        return result


def _partitionExportSteps(exportSteps):
    chains = []
    if len(exportSteps) > 0:
        currentChain = [
         exportSteps[0]]
        for exportStep in exportSteps[1:]:
            if exportStep.inputFilename == currentChain[-1].outputFilename:
                currentChain.append(exportStep)
            else:
                chains.append(currentChain)
                currentChain = [exportStep]

        if len(currentChain) > 0:
            chains.append(currentChain)
    return chains


def _checkForNecessaryExport(chains, iniFileDate):
    result = True
    remainingSteps = []
    forceExport = False
    for chain in chains:
        if len(chain) > 0:
            outputFile = _getOutputFilename(chain[-1])
            if outputFile:
                outputDate = getFileDate(outputFile)
                if outputDate < iniFileDate:
                    forceExport = True

    if not forceExport:
        for chain in chains:
            if len(chain) > 0:
                sourceFile = chain[0].inputFilename
                outputFile = _getOutputFilename(chain[-1])
                if sourceFile and outputFile:
                    sourceDate = getFileDate(sourceFile)
                    outputDate = getFileDate(outputFile)
                    if sourceDate > outputDate:
                        remainingSteps.extend(chain)
                else:
                    result = False
            else:
                logging.warning("Resource._checkforNecessaryExport: found empty export chain '%s'", chains)

    else:
        remainingSteps = reduce(list.__add__, chains)
    return (result, remainingSteps, forceExport)


def _getOutputFilename(exportProperty):
    filename = None
    exportInfo = EXPORTINFO.get(exportProperty.converter, None)
    if exportInfo:
        (exportFunc, inputExtensions, outputExtension) = exportInfo
        (root, ext) = os.path.splitext(exportProperty.outputFilename)
        filename = root + outputExtension
    else:
        logging.warning("Resource._getOutputFilename: lookup of export information for stage '%s' failed", exportProperty.converter)
    return filename


def _buildInOutNames(exportStep, inputExtensions, outputExtension):
    inFile = None
    if len(inputExtensions) > 0:
        (inFileRoot, inFileExt) = os.path.splitext(exportStep.inputFilename)
        if inFileExt:
            if inFileExt not in inputExtensions:
                logging.error("Resource._buildInOutNames: filename '%s' has an invalid extention. Allowed extentions are '%s'.", exportStep.inputFilename, str(inputExtensions))
            else:
                inFile = exportStep.inputFilename
        elif len(inputExtensions) == 1:
            inFile = inFileRoot + inputExtensions[0]
        else:
            logging.error("Resource._buildInOutNames: ambiguous export stage with input filename '%s' without extensions specified. Possible extensions are '%s'.", exportStep.inputFilename, str(inputExtensions))
    else:
        inFile = exportStep.inputFilename
    (outFileRoot, outFileExt) = os.path.splitext(exportStep.outputFilename)
    outFile = outFileRoot + outputExtension
    return (
     inFile, outFile)


def _exportFunc_generic(converter, exportStep, forceExport, inputExtensions, outputExtension):
    (inFile, outFile) = _buildInOutNames(exportStep, inputExtensions, outputExtension)
    if inFile and outFile:
        return _exportIfSourceNewer(converter, inFile, outFile, exportStep.getOptionsString(), forceExport)
    else:
        return (
         False, False)
    return


def exportFunc_mayaToEgg(exportStep, forceExport, inputExtensions, outputExtension):
    return _exportFunc_generic('maya2egg', exportStep, forceExport, inputExtensions, outputExtension)


def exportFunc_eggToBam(exportStep, forceExport, inputExtensions, outputExtension):
    return _exportFunc_generic('egg2bam', exportStep, forceExport, inputExtensions, outputExtension)


def exportFunc_bamToBamPz(exportStep, forceExport, inputExtensions, outputExtension):
    return _exportFunc_generic('pzip', exportStep, forceExport, inputExtensions, outputExtension)


def exportFunc_optChar(exportStep, forceExport, inputExtensions, outputExtension):
    return _exportFunc_generic('egg-optchar', exportStep, forceExport, inputExtensions, outputExtension)


def exportFunc_makeFont(exportStep, forceExport, inputExtensions, outputExtension):
    return _exportFunc_generic('egg-mkfont', exportStep, forceExport, inputExtensions, outputExtension)


def exportFunc_textureCards(exportStep, forceExport, inputExtensions, outputExtension):
    (textureFile, eggFile) = _buildInOutNames(exportStep, inputExtensions, outputExtension)
    if textureFile and eggFile:
        result = False
        exported = False
        textureFileDate = 0
        if os.path.exists(textureFile):
            textureFileDate = getFileDate(textureFile)
        else:
            files = glob.glob(textureFile)
            files = [file for file in files]
            for file in files:
                textureFileDate = max(textureFileDate, getFileDate(file))

            textureFile = (' ').join(sorted(files))
            if textureFile == ' ':
                logging.warning("Resource.exportFunc_textureCards: no textures found for '%s'", exportStep.inputFilename)
                return (False, False)
        eggFileDate = getFileDate(eggFile)
        if textureFileDate and (textureFileDate > eggFileDate or forceExport):
            exported = True
            result = _export('egg-texture-cards', textureFile, eggFile, exportStep.getOptionsString())
        else:
            result = eggFileDate > 0
        return (result, exported)
    else:
        return (
         False, False)
    return


def exportFunc_pngToIco(exportStep, forceExport, inputExtensions, outputExtension):
    (inFile, outFile) = _buildInOutNames(exportStep, inputExtensions, outputExtension)
    if inFile and outFile:
        return _exportIfSourceNewer('png2ico', inFile, outFile, '', forceExport, '%s %s %s %s')
    else:
        return (
         False, False)
    return


def _exportIfSourceNewer(converter, sourceFile, targetFile, options='', forceExport=False, callformat='%s %s -o %s %s'):
    sourceFileDate = getFileDate(sourceFile)
    targetFileDate = getFileDate(targetFile)
    result = False
    exported = False
    if sourceFileDate:
        if sourceFileDate > targetFileDate or forceExport:
            result = _export(converter, sourceFile, targetFile, options, callformat)
            exported = True
        else:
            result = True
    return (
     result, exported)


def _export(converter, inputFilename, outputFilename, options='', callformat='%s %s -o %s %s'):
    result = False
    osDict = CONVERTER.get(sys.platform, None)
    if osDict:
        converterName = osDict.get(converter, None)
        if converterName:
            call = callformat % (CONVERTER[sys.platform][converter], options, outputFilename, inputFilename)
            logging.debug('Export: %s', call)
            status = os.system(call)
            result = status == 0
        else:
            logging.error("Resource._export: unsupported converter '%s'", converter)
    else:
        logging.error("Resource._export: unsupported OS '%s'", sys.platform)
    return result


EXPORTINFO = {'Export': (
            exportFunc_mayaToEgg, ('.mb', '.ma'), '.egg'), 
   'Egg2Bam': (
             exportFunc_eggToBam, ('.egg', ), '.bam'), 
   'Bam2Pz': (
            exportFunc_bamToBamPz, ('.bam', ), '.bam.pz'), 
   'TextureCards': (
                  exportFunc_textureCards, ('.jpg', '.bmp', '.tga', '.png'), '.egg'), 
   'OptChar': (
             exportFunc_optChar, ('.egg', ), '.egg'), 
   'MakeFont': (
              exportFunc_makeFont, ('.ttf', ), '.egg'), 
   'Png2Ico': (
             exportFunc_pngToIco, ('.png', ), '.ico')}
CONVERTER = {'win32': {'maya2egg': 'maya2egg2008.exe', 'egg2bam': 'egg2bam.exe', 'pzip': 'pzip.exe', 'egg-texture-cards': 'egg-texture-cards.exe', 'egg-optchar': 'egg-optchar.exe', 'egg-mkfont': 'egg-mkfont.exe', 'png2ico': 'png2ico.exe'}, 'darwin': {'maya2egg': 'maya2egg2008', 'egg2bam': 'egg2bam', 'pzip': 'pzip', 'egg-texture-cards': 'egg-texture-cards', 'egg-optchar': 'egg-optchar', 'egg-mkfont': 'egg-mkfont', 'png2ico': 'png2ico'}}
# return  # was bare module-level return

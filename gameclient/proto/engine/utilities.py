# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\engine\utilities.pyo
# Compiled at: 2009-12-01 03:22:48
import os, logging, datetime
from math import tan, radians
from panda3d.core import Texture, Vec2, Vec3, Thread, Filename, InternalName, PNMImage, BoundingBox, Point3, TextureAttrib
from proto.framework.fileUtilities import fixPath

def pnmsEqual(lhs, rhs):
    equal = True
    for func in [PNMImage.getXSize, PNMImage.getYSize, PNMImage.hasAlpha, PNMImage.getColorType, PNMImage.getType, PNMImage.getNumChannels]:
        equal = equal and func(lhs) == func(rhs)

    if equal:
        for x in range(lhs.getXSize()):
            for y in range(lhs.getYSize()):
                equal = equal and lhs.getXelA(x, y) == rhs.getXelA(x, y)
                if not equal:
                    break

            if not equal:
                break

    return equal


def getAllGeomNodes(model):
    for geomNodePath in model.findAllMatches('**/+GeomNode'):
        yield geomNodePath.node()

    return


def getAllGeoms(model, mutable=False):
    for geomNode in getAllGeomNodes(model):
        numGeoms = geomNode.getNumGeoms()
        for index in range(numGeoms):
            if mutable:
                yield geomNode.modifyGeom(index)
            else:
                yield geomNode.getGeom(index)

    return


def getAllGeomStates(model):
    for geom in getAllGeomNodes(model):
        for i in range(geom.getNumGeoms()):
            yield geom.getGeomState(i)

    return


def hasTextureAlpha(texture):
    textureFormat = texture.getFormat()
    return textureFormat in [Texture.FAlpha, Texture.FRgba, Texture.FRgba4, Texture.FRgba5, Texture.FRgba8, Texture.FRgba12, Texture.FRgba16, Texture.FRgba32, Texture.FLuminanceAlpha, Texture.FLuminanceAlphamask]


def isModelTransparent(model):
    transparents = 0
    for geomState in getAllGeomStates(model):
        textureAttrib = geomState.getAttrib(TextureAttrib.getClassType())
        if textureAttrib:
            texture = textureAttrib.getTexture()
            if texture:
                if hasTextureAlpha(texture):
                    transparents += 1

    return transparents


def getModelTextureObjects(model):
    textures = []
    texturesRS = model.findAllTextures()
    for i in range(texturesRS.getNumTextures()):
        textures.append(texturesRS.getTexture(i))

    overrides = [child for child in model.findAllMatches('**') if child.hasTexture()]
    textures.extend(overrides)
    return textures


def getModelTextures(model):
    return [texture for texture in getModelTextureObjects(model)]


def saveModelAsMayaFile(model, path, cleanup=True):
    model.writeBamFile(path + '.bam')
    logging.info("Converting '%s.bam' to '%s.egg' ...", path, path)
    os.system('bam2egg %s.bam -o %s.egg' % (path, path))
    if cleanup:
        os.remove('%s.bam' % path)
    logging.info("Converting '%s.egg' to '%s.mb' ...", path, path)
    os.system('egg2maya %s.egg -o %s.mb' % (path, path))
    if cleanup:
        os.remove('%s.egg' % path)
    return


def saveCharacter(character, directory='charactershots', format='png'):
    now = datetime.datetime.now()
    filename = now.strftime('character_%y%m%d_%H%M%S')
    filename += '%02d' % (now.microsecond / 10000)
    path = os.path.join(directory, filename)
    bakeAnimFrame(character)
    if hasattr(character, 'baseTexture'):
        character.baseTexture.write(Filename(path + '.%s' % format))
    saveModelAsMayaFile(character, path)
    return


def bakeAnimFrame(actor, anim=None, frame=None):
    if anim is None:
        anim = actor.getCurrentAnim()
    if frame is None:
        frame = actor.getCurrentFrame()
    actor.pose(anim, frame)
    actor.update()
    currentThread = Thread.getCurrentThread()
    for g in getAllGeoms(actor, mutable=True):
        g.setVertexData(g.getVertexData().animateVertices(True, currentThread))

    return


def focusModel(model, camera=None, axis=Vec3(1, 1, 1), fixPlanes=False, zoom=1.5):
    boundingVolumne = model.getBounds()
    if boundingVolumne.isInfinite():
        logging.warning('Camera.center: infinite bounding volumne')
        return
    if boundingVolumne.isEmpty():
        logging.warning('Camera.center: empty bounding volumne')
        return
    radius = boundingVolumne.getRadius()
    if base.camLens:
        fov = base.camLens.getFov()
    else:
        fov = (45, 45)
    distance = radius / tan(radians(min(fov[0], fov[1]) / zoom))
    if base.camLens and fixPlanes:
        base.camLens.setFar(max(base.camLens.getFar(), distance + radius * 1.5))
        base.camLens.setNear(max(base.camLens.getNear(), distance - radius))
    center = boundingVolumne.getCenter()
    if camera:
        camera.setPos(center + axis * distance)
        camera.setX(camera.getX() * axis[0])
        camera.setY(camera.getY() * axis[1])
        camera.setZ(camera.getZ() * axis[2])
        camera.lookAt(center.getX() * axis[0], center.getY() * axis[1], center.getZ() * axis[2])
    elif base.cam:
        base.cam.setPos(center + axis * distance)
        base.cam.setX(base.cam.getX() * axis[0])
        base.cam.setY(base.cam.getY() * axis[1])
        base.cam.setZ(base.cam.getZ() * axis[2])
        base.cam.lookAt(center.getX() * axis[0], center.getY() * axis[1], center.getZ() * axis[2])
    return


def getObjectSpaceBoundsFromGeom(nodePath, childName=None):
    if childName:
        np = nodePath.find(childName)
        if not np.isEmpty():
            nodePath = np
    (nodeBoundsMin, nodeBoundsMax) = nodePath.getTightBounds()
    nodeBoundsMin = nodePath.getRelativePoint(nodePath.getParent(), nodeBoundsMin)
    nodeBoundsMax = nodePath.getRelativePoint(nodePath.getParent(), nodeBoundsMax)
    return (nodeBoundsMin, nodeBoundsMax)


def getObjectSpaceBoundsFromCollision(nodePath):
    cols = nodePath.findAllMatches('**/+CollisionNode')
    if cols:
        c = cols[0]
        cn = c.node()
        bb = BoundingBox()
        for i in range(cn.getNumSolids()):
            cs = cn.getSolid(i)
            for v in range(cs.getNumPoints()):
                bb.extendBy(cs.getPoint(v))

        nodeBoundsMin = bb.getMin()
        nodeBoundsMax = bb.getMax()
        return (nodeBoundsMin, nodeBoundsMax)
    return (
     Vec3(0, 0, 0), Vec3(0, 0, 0))


def extendBoundsAbsolute(bounds, ex, ey, ez):
    (bmin, bmax) = bounds
    return (Point3(bmin[0] - ex, bmin[1] - ey, bmin[2] - ez), Point3(bmax[0] + ex, bmax[1] + ey, bmax[2] + ez))


def extendBoundsRelative(bounds, fx, fy, fz):
    (bmin, bmax) = bounds
    b = bmax - bmin
    ex = b[0] * fx
    ey = b[1] * fy
    ez = b[2] * fz
    return extendBoundsAbsolute(bounds, ex, ey, ez)


def resizeParticleSystem(particleSystem, nodeBounds, fractional=1.0, scale=1.0, offset=0):
    (nodeBoundsMin, nodeBoundsMax) = nodeBounds
    particles = particleSystem.getParticlesList()
    if particles:
        p = particles[0]
        emitter = p.getEmitter()
        ownVolume = calcVolume(emitter.getMinBound(), emitter.getMaxBound())
        nodeVolume = calcVolume(nodeBoundsMin, nodeBoundsMax)
        if ownVolume > 0 and nodeVolume > 0:
            factor = nodeVolume / ownVolume
            emitter.setMinBound(nodeBoundsMin)
            emitter.setMaxBound(nodeBoundsMax)
            factor = factor * (fractional ** factor * scale + offset)
            p.setPoolSize(int(p.getPoolSize() * factor))
            p.setLitterSize(int(p.getLitterSize() * factor))
    return


def calcVolume(minPoint, maxPoint):
    dims = maxPoint - minPoint
    return dims[0] * dims[1] * dims[2]


# return  # was bare module-level return

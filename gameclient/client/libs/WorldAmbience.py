# WorldAmbience -- client-side, purely cosmetic life for the generated city hubs.
#
# Loaded per sector from data/expansion/ambience/<scene>.json (written by
# tools/expansion/ambience_builder.py).  Sectors without such a file (the
# canonical cc_scene_* sectors, interiors, instances) get nothing: start() is a
# no-op.  No gameplay state, no server traffic; every entry point is guarded so
# a failure only logs and disables the ambience.
#
#   traffic      cars on precomputed right-hand lanes, car following, timed
#                signal cycles synced to lens overlays on the traffic-light
#                masts, give-way at unsignalled junctions, stop for the own
#                player, spawn/despawn outside the view inside the active radius
#   effects      fountain water (particles + ripple), neon sign glow
#                (pulse/flicker/chase), sweeping searchlights, manhole steam,
#                pigeon flocks on plazas, gulls over the water
#   audio        positional loops (traffic, fountain, casino, crowd, harbour)
#                through the SFX manager (GameOptions SFX volume / enable apply)
#
# Performance: one task; the per-frame part only touches cars (capped) and a
# handful of animated nodes; activation/LOD/audio run at 4 Hz; fountains,
# steam and searchlights are C++ particles / intervals.
import os, math, random, json, logging, time
from panda3d.core import (NodePath, Filename, VirtualFileSystem, CardMaker, GeomVertexFormat, GeomVertexData,
                          GeomVertexWriter, GeomTriangles, Geom, GeomNode, TransparencyAttrib, ColorBlendAttrib,
                          TextureStage, Vec3, Vec4, Point3, TexGenAttrib, SamplerState, Texture)

AMBIENCE_DIR = 'data/expansion/ambience'
TEX_DIR = 'data/particles/ambience'
SOUND_DIR = 'data/sounds/ambience'

ACTIVE_RADIUS = 190.0          # traffic lives inside this radius around the player
EFFECT_RADIUS = 150.0          # fountains / steam / pigeons / signs
SEARCHLIGHT_RADIUS = 900.0
MAX_CARS = 26
SIGNAL_RADIUS = 120.0
MAX_FOUNTAINS = 3              # particle fountains running at once (nearest)
MAX_STEAM = 3
MIN_SPAWN_DIST = 70.0

KIT_CARS = ['car_sedan_red', 'car_suv_black', 'car_suv_silver', 'car_wagon_tan', 'car_wagon_teal',
            'pickup_truck_blue', 'pickup_truck_red']
CANON_CARS = ['car_sedan_pink', 'car_sedan_silver', 'car_sedan_dark', 'car_suv_red']
KIT_DIR = 'data/models/world/outdoor/kit_lawford_street/'
CANON_DIR = 'data/models/world/outdoor/kit_canonical/'

_vfs = VirtualFileSystem.getGlobalPtr()


def _exists(path):
    return _vfs.exists(Filename(path))


def _readText(path):
    data = _vfs.readFile(Filename(path), True)
    if isinstance(data, bytes):
        data = data.decode('utf-8')
    return data


def _sceneOf(levelPath):
    if not levelPath:
        return None
    return os.path.basename(levelPath.rstrip('/\\'))


def _additive(np_):
    np_.setTransparency(TransparencyAttrib.MAlpha)
    np_.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha, ColorBlendAttrib.OOne))
    np_.setDepthWrite(False)
    np_.setLightOff(1)
    np_.setBin('fixed', 40)
    return np_


# ----------------------------------------------------------------------------
# lanes
# ----------------------------------------------------------------------------

class Lane:
    __slots__ = ('id', 'k', 'pts', 'cum', 'segh', 'dirs', 'length', 'next', 'v', 'j', 'g', 'exit', 'entry',
                 'node', 'turn', 'to', 'frm', 'edge', 'mid', 'nextObjs')

    def __init__(self, rec):
        self.id = rec['id']
        self.k = rec['k']
        pts = [(p[0], p[1]) for p in rec['pts']]
        self.pts = pts
        cum = [0.0]
        segh = []
        dirs = []
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            l = math.hypot(x1 - x0, y1 - y0) or 1e-6
            cum.append(cum[-1] + l)
            dirs.append(((x1 - x0) / l, (y1 - y0) / l))
            segh.append(math.degrees(math.atan2(x1 - x0, -(y1 - y0))))   # model front (-Y) toward the segment
        self.cum, self.segh, self.dirs = cum, segh, dirs
        self.length = cum[-1]
        self.next = rec.get('next', [])
        self.v = float(rec.get('v', 15.0))
        self.j = rec.get('j')
        self.g = rec.get('g', 'A')
        self.exit = bool(rec.get('exit'))
        self.entry = bool(rec.get('entry'))
        self.node = rec.get('node')
        self.turn = rec.get('turn')
        self.to = rec.get('to')
        self.frm = rec.get('from')
        self.edge = rec.get('edge')
        m = pts[len(pts) // 2]
        self.mid = m
        self.nextObjs = []


class Car:
    __slots__ = ('np', 'model', 'lane', 's', 'seg', 'v', 'vmax', 'half', 'next', 'granted', 'wait', 'h', 'x', 'y',
                 'active', 'inJunction', 'group', 'stuck')

    def __init__(self, np_, model, half):
        self.np = np_
        self.model = model
        self.half = half
        self.active = False


class Junction:
    __slots__ = ('id', 'x', 'y', 'signal', 'cycle', 'offset', 'period', 'inside')

    def __init__(self, rec):
        self.id = rec['id']
        self.x, self.y = rec['x'], rec['y']
        self.signal = bool(rec.get('signal'))
        self.cycle = rec.get('cycle') or [13.0, 3.0, 2.0, 10.0, 3.0, 2.0]
        self.offset = rec.get('offset', 0.0)
        self.period = sum(self.cycle)
        self.inside = {}            # car -> (group, edge, turn)

    def state(self, t, group):
        """'G', 'Y' or 'R' for an approach group at time t."""
        if not self.signal:
            return 'G'
        c = self.cycle
        u = (t + self.offset) % self.period
        if u < c[0]:
            a = 'G'
        elif u < c[0] + c[1]:
            a = 'Y'
        elif u < c[0] + c[1] + c[2]:
            a = 'R'
        else:
            a = None
        if group == 'A':
            return a or 'R'
        if a is not None:
            return 'R'
        u -= c[0] + c[1] + c[2]
        if u < c[3]:
            return 'G'
        if u < c[3] + c[4]:
            return 'Y'
        return 'R'


# ----------------------------------------------------------------------------
# geometry helpers
# ----------------------------------------------------------------------------

def _fan(name, radius, color, segments=12):
    fmt = GeomVertexFormat.getV3c4()
    vd = GeomVertexData(name, fmt, Geom.UHStatic)
    vw = GeomVertexWriter(vd, 'vertex')
    cw = GeomVertexWriter(vd, 'color')
    vw.addData3(0, 0, 0)
    cw.addData4(*color)
    for i in range(segments):
        a = 2 * math.pi * i / segments
        vw.addData3(math.cos(a) * radius, 0, math.sin(a) * radius)
        cw.addData4(*color)
    tris = GeomTriangles(Geom.UHStatic)
    for i in range(segments):
        tris.addVertices(0, 1 + (i + 1) % segments, 1 + i)
    g = Geom(vd)
    g.addPrimitive(tris)
    gn = GeomNode(name)
    gn.addGeom(g)
    return NodePath(gn)


def _beam(name, length, r0, r1, sides=10):
    """Open cone along +Z, alpha fading toward the tip (additive beam)."""
    fmt = GeomVertexFormat.getV3c4t2()
    vd = GeomVertexData(name, fmt, Geom.UHStatic)
    vw = GeomVertexWriter(vd, 'vertex')
    cw = GeomVertexWriter(vd, 'color')
    tw = GeomVertexWriter(vd, 'texcoord')
    rings = 6
    for k in range(rings + 1):
        f = k / float(rings)
        r = r0 + (r1 - r0) * f
        a = 0.16 * (1 - f) ** 1.6
        for i in range(sides + 1):
            t = 2 * math.pi * i / sides
            vw.addData3(math.cos(t) * r, math.sin(t) * r, length * f)
            cw.addData4(0.95, 0.93, 0.85, a)
            tw.addData2(i / float(sides), f)
    tris = GeomTriangles(Geom.UHStatic)
    row = sides + 1
    for k in range(rings):
        for i in range(sides):
            a, b = k * row + i, k * row + i + 1
            c, d = a + row, b + row
            tris.addVertices(a, b, d)
            tris.addVertices(a, d, c)
    g = Geom(vd)
    g.addPrimitive(tris)
    gn = GeomNode(name)
    gn.addGeom(g)
    np_ = NodePath(gn)
    np_.setTwoSided(True)
    return np_


def _card(name, w, h, tex=None, center=True, uv=None):
    cm = CardMaker(name)
    if uv is not None:
        cm.setUvRange(uv[0], uv[1])
    if center:
        cm.setFrame(-w / 2, w / 2, -h / 2, h / 2)
    else:
        cm.setFrame(-w / 2, w / 2, 0, h)
    np_ = NodePath(cm.generate())
    if tex is not None:
        np_.setTexture(tex, 1)
    return np_


def _sheet(name, r0, z0, r1, z1, tex, urep, vrep, sides=18, bulge=0.0):
    """Open surface of revolution from ring (r0, z0) to ring (r1, z1) with a
    slight outward bulge; U around (urep repeats), V along the fall."""
    fmt = GeomVertexFormat.getV3c4t2()
    vd = GeomVertexData(name, fmt, Geom.UHStatic)
    vw = GeomVertexWriter(vd, 'vertex')
    cw = GeomVertexWriter(vd, 'color')
    tw = GeomVertexWriter(vd, 'texcoord')
    rings = 5
    for k in range(rings + 1):
        f = k / float(rings)
        r = r0 + (r1 - r0) * f + bulge * math.sin(math.pi * f)
        z = z0 + (z1 - z0) * (f ** 1.4)
        a = 0.85 * (1.0 - 0.6 * f) * min(1.0, f * 6.0 + 0.25)
        for i in range(sides + 1):
            t = 2 * math.pi * i / sides
            vw.addData3(math.cos(t) * r, math.sin(t) * r, z)
            cw.addData4(1, 1, 1, a)
            tw.addData2(urep * i / float(sides), vrep * f)
    tris = GeomTriangles(Geom.UHStatic)
    row = sides + 1
    for k in range(rings):
        for i in range(sides):
            a_, b_ = k * row + i, k * row + i + 1
            tris.addVertices(a_, b_, b_ + row)
            tris.addVertices(a_, b_ + row, a_ + row)
    g = Geom(vd)
    g.addPrimitive(tris)
    gn = GeomNode(name)
    gn.addGeom(g)
    np_ = NodePath(gn)
    np_.setTexture(tex, 1)
    np_.setTwoSided(True)
    return np_


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------

class WorldAmbience:
    _current = None
    focusOverride = None             # NodePath used instead of the own player (tests)

    # --------------------------------------------------------------- hooks
    @classmethod
    def onSectorEnter(cls, sector):
        try:
            cls.onSectorLeave(None)
            scene = _sceneOf(sector.getLevelPath())
            if not scene:
                return
            path = '%s/%s.json' % (AMBIENCE_DIR, scene)
            if not _exists(path):
                return
            if getattr(sector, 'isInstance', lambda: False)():
                return
            cls._current = WorldAmbience(scene, path)
            cls._current.sector = sector
        except Exception:
            logging.exception('WorldAmbience: init failed; ambience disabled for this sector')
            try:
                if cls._current:
                    cls._current.destroy()
            except Exception:
                pass
            cls._current = None
        return

    @classmethod
    def onSectorLeave(cls, sector):
        cur = cls._current
        if cur is None:
            return
        if sector is not None and getattr(cur, 'sector', None) is not sector:
            return
        cls._current = None
        try:
            cur.destroy()
        except Exception:
            logging.exception('WorldAmbience: destroy failed')
        return

    @classmethod
    def onSectorHide(cls, sector, hidden):
        cur = cls._current
        if cur is not None and getattr(cur, 'sector', None) is sector:
            try:
                cur.setHidden(hidden)
            except Exception:
                logging.exception('WorldAmbience: hide failed')
        return

    @classmethod
    def get(cls):
        return cls._current

    # --------------------------------------------------------------- setup
    def __init__(self, scene, path):
        t0 = time.time()
        self.scene = scene
        self.data = json.loads(_readText(path))
        self.rng = random.Random(hash(scene) & 0xFFFFFF)
        self.t = 0.0
        self.hidden = False
        self.root = render.attachNewNode('WorldAmbience')
        self.root.setLightOff(1)
        self.taskName = 'worldAmbience-%d' % id(self)
        self.slowAcc = 0.0
        self.stats = {'frames': 0, 'time': 0.0, 'max': 0.0}
        self.particles = []
        self.intervals = []
        self.sounds = {}
        self.focus = (0.0, 0.0)
        self.texCache = {}
        self.waterRoot = None
        self.playerPos = None
        self.lanes, self.roadLanes, self.cars, self.junctions = {}, [], [], {}
        self.masts, self.fountains, self.signs, self.searchlights, self.steam, self.flocks = [], [], [], [], [], []
        self.audioEmitters = {}
        self.chaseRoot = None
        self.target = 0
        self.__ensureParticles()
        self.__initTraffic()
        for fn in (self.__initSignals, self.__initFountains, self.__initSigns, self.__initSearchlights,
                   self.__initSteam, self.__initBirds, self.__initAudio):
            try:
                fn()
            except Exception:
                logging.exception('WorldAmbience: %s failed (skipped)', fn.__name__)
        self.__updateFocus()
        self.__slowUpdate(initial=True)
        taskMgr.add(self.__task, self.taskName, sort=48)
        logging.info('WorldAmbience: %s ready in %.2fs (%d lanes, %d signals, %d fountains, %d signs, %d searchlights)',
                     scene, time.time() - t0, len(self.lanes), len(self.masts), len(self.fountains), len(self.signs),
                     len(self.searchlights))

    def destroy(self):
        taskMgr.remove(self.taskName)
        for iv in self.intervals:
            try:
                iv.finish()
            except Exception:
                pass
        self.intervals = []
        for pe in self.particles:
            try:
                pe['fx'].cleanup()
            except Exception:
                pass
        self.particles = []
        for name, rec in list(self.sounds.items()):
            try:
                rec['sound'].stop()
            except Exception:
                pass
        self.sounds = {}
        if self.root is not None:
            self.root.removeNode()
            self.root = None
        return

    def setHidden(self, hidden):
        self.hidden = hidden
        if self.root is None:
            return
        if hidden:
            self.root.stash()
            for rec in self.sounds.values():
                rec['sound'].stop()
                rec['playing'] = False
        else:
            self.root.unstash()
        return

    def tex(self, name, clamp=True):
        t = self.texCache.get(name)
        if t is None:
            t = loader.loadTexture('%s/%s' % (TEX_DIR, name))
            if clamp:
                t.setWrapU(SamplerState.WMClamp)
                t.setWrapV(SamplerState.WMClamp)
            self.texCache[name] = t
        return t

    def __ensureParticles(self):
        try:
            if not getattr(base, 'particleMgrEnabled', 0):
                base.enableParticles()
        except Exception:
            logging.exception('WorldAmbience: enableParticles failed')
        return

    # --------------------------------------------------------------- focus
    def __updateFocus(self):
        np_ = WorldAmbience.focusOverride
        if np_ is None:
            try:
                from client.libs.PlayerCharacterRegistry import getOwnPlayer
                pc = getOwnPlayer()
                if pc is not None:
                    p = pc.getPos(render)
                    self.focus = (p[0], p[1])
                    self.playerPos = self.focus
                    return
            except Exception:
                pass
            np_ = base.camera
            p = np_.getPos(render)
            self.focus = (p[0], p[1])
            self.playerPos = None
            return
        p = np_.getPos(render)
        self.focus = (p[0], p[1])
        self.playerPos = self.focus
        return

    def __camInfo(self):
        cam = base.camera
        p = cam.getPos(render)
        q = render.getRelativeVector(cam, Vec3(0, 1, 0))
        l = math.hypot(q[0], q[1]) or 1.0
        return p[0], p[1], q[0] / l, q[1] / l

    # --------------------------------------------------------------- task
    def __task(self, task):
        if self.root is None:
            return task.done
        if self.hidden:
            return task.cont
        t0 = time.perf_counter()
        try:
            dt = min(globalClock.getDt(), 0.1)
            self.step(dt)
        except Exception:
            logging.exception('WorldAmbience: update failed; ambience stopped')
            self.destroy()
            return task.done
        el = time.perf_counter() - t0
        st = self.stats
        st['frames'] += 1
        st['time'] += el
        if el > st['max']:
            st['max'] = el
        return task.cont

    def step(self, dt):
        self.t += dt
        self.__updateFocus()
        self.__updateTraffic(dt)
        self.__updateFastFx(dt)
        self.slowAcc += dt
        if self.slowAcc >= 0.25:
            self.__slowUpdate()
            self.slowAcc = 0.0
        return

    def __slowUpdate(self, initial=False):
        self.__manageCars(initial)
        for fn in (self.__updateSignals, self.__lodEffects, self.__updateAudio):
            try:
                fn()
            except Exception:
                logging.exception('WorldAmbience: %s failed; disabled', fn.__name__)
                setattr(self, '_WorldAmbience' + fn.__name__, lambda *a: None)
        return

    # ================================================================ traffic
    def __initTraffic(self):
        d = self.data
        self.lanes = {}
        for rec in d.get('lanes', []):
            if len(rec['pts']) >= 2:
                self.lanes[rec['id']] = Lane(rec)
        for L in self.lanes.values():
            L.nextObjs = [self.lanes[i] for i in L.next if i in self.lanes]
        self.roadLanes = [L for L in self.lanes.values() if L.k == 'r' and L.length > 12]
        self.junctions = dict((j['id'], Junction(j)) for j in d.get('junctions', []))
        self.density = float(d.get('density', 0.4))
        self.carRoot = self.root.attachNewNode('cars')
        self.cars = []
        self.pool = []
        self.carModels = []
        for name in KIT_CARS:
            self.__loadCarModel(KIT_DIR + name, 0.0)
        for name in CANON_CARS:
            self.__loadCarModel(CANON_DIR + name, 90.0)
        self.laneCars = {}
        self.target = 0
        # prebuild the car pool at load time (no copy/flatten while driving)
        if self.roadLanes and self.carModels:
            for i in range(MAX_CARS):
                c = self.__buildCar(i % len(self.carModels))
                c.np.stash()
                self.pool.append(c)
            self.rng.shuffle(self.pool)
        return

    def __loadCarModel(self, stem, yaw):
        for ext in ('.bam', '.bam.pz', '.egg'):
            if _exists(stem + ext):
                try:
                    m = loader.loadModel(stem + ext)
                except Exception:
                    logging.warning('WorldAmbience: cannot load %s', stem + ext)
                    return
                try:
                    from proto.engine.Model import Model
                except Exception:
                    Model = None
                mn, mx = m.getTightBounds()
                half = max(mx[0] - mn[0], mx[1] - mn[1]) / 2.0
                # dusk tone: the kit/canonical cars carry daylight vertex colours
                m.setColorScale(0.72, 0.68, 0.66, 1.0)
                self.carModels.append((m, yaw, half, mx[2]))
                return
        return

    def __makeCar(self):
        if self.pool:
            c = self.pool.pop()
            c.np.unstash()
            return c
        if not self.carModels:
            return None
        return self.__buildCar(self.rng.randrange(len(self.carModels)))

    def __buildCar(self, mi):
        m, yaw, half, height = self.carModels[mi]
        holder = self.carRoot.attachNewNode('car')
        body = m.copyTo(holder)
        body.setH(yaw)
        # head / tail lights: additive glow cards on the nose / tail (flattened
        # with the body -> ~4 geoms per car, no billboards)
        glow = self.tex('glow_bright.png')
        lights = holder.attachNewNode('lights')
        for side in (-1, 1):
            for (y, z, sz, col, h) in ((-half - 0.12, 1.05, 1.6, (1.0, 0.92, 0.7, 1), 0),
                                       (half + 0.1, 1.1, 1.1, (1.0, 0.12, 0.08, 1), 180)):
                cd = _card('lamp', sz, sz, glow)
                cd.reparentTo(lights)
                cd.setPosHpr(side * 1.35, y, z, h, 0, 0)
                cd.setColor(*col)
            # a smaller upward-tilted card so the glow also reads from above
            cd = _card('lamp', 1.2, 1.2, glow)
            cd.reparentTo(lights)
            cd.setPosHpr(side * 1.35, -half - 0.1, 1.0, 0, -60, 0)
            cd.setColor(1.0, 0.92, 0.7, 1)
        lights.setTwoSided(True)
        _additive(lights)
        holder.flattenStrong()
        c = Car(holder, m, half)
        return c

    def __spawnCar(self, lane, s):
        c = self.__makeCar()
        if c is None:
            return None
        c.lane = lane
        c.s = s
        c.seg = 0
        while c.seg < len(lane.cum) - 2 and lane.cum[c.seg + 1] < s:
            c.seg += 1
        c.vmax = lane.v * self.rng.uniform(0.85, 1.1)
        c.v = c.vmax * 0.8
        c.next = self.__pickNext(lane)
        c.granted = False
        c.wait = 0.0
        c.stuck = 0.0
        c.inJunction = None
        c.active = True
        c.h = lane.segh[c.seg]
        self.__place(c, True)
        self.cars.append(c)
        return c

    def __despawnCar(self, c):
        c.active = False
        if c.inJunction is not None:
            c.inJunction.inside.pop(c, None)
            c.inJunction = None
        c.np.stash()
        self.pool.append(c)
        return

    def __pickNext(self, lane):
        n = lane.nextObjs
        if not n:
            return None
        if len(n) == 1:
            return n[0]
        # prefer going straight a bit
        w = [3.0 if (x.turn == 'straight') else 1.0 for x in n]
        r = self.rng.random() * sum(w)
        for x, wi in zip(n, w):
            r -= wi
            if r <= 0:
                return x
        return n[-1]

    def __place(self, c, snap=False):
        L = c.lane
        cum = L.cum
        seg = c.seg
        last = len(cum) - 2
        s = c.s
        while seg < last and cum[seg + 1] < s:
            seg += 1
        c.seg = seg
        f = (s - cum[seg]) / ((cum[seg + 1] - cum[seg]) or 1e-6)
        (x0, y0), (x1, y1) = L.pts[seg], L.pts[seg + 1]
        x = x0 + (x1 - x0) * f
        y = y0 + (y1 - y0) * f
        # heading: blend toward the next segment near the segment end
        h = L.segh[seg]
        if seg < last and f > 0.5:
            h2 = L.segh[seg + 1]
            dh = (h2 - h + 180.0) % 360.0 - 180.0
            h = h + dh * (f - 0.5)
        if snap:
            c.h = h
        else:
            dh = (h - c.h + 180.0) % 360.0 - 180.0
            c.h = (c.h + dh * 0.35) % 360.0
        c.x, c.y = x, y
        c.np.setPosHpr(x, y, 0.0, c.h, 0, 0)
        return

    def __canEnter(self, c, conn):
        J = self.junctions.get(conn.node)
        if J is None:
            return True
        lane = c.lane
        grp = lane.g
        if J.signal:
            st = J.state(self.t, grp)
            if st == 'R':
                return False
            if st == 'Y' and (lane.length - c.s) > c.half + 6.0:
                return False
        for o, (og, oedge, oturn) in J.inside.items():
            if og != grp:
                return False
            if oedge != lane.edge and (conn.turn == 'left' or oturn == 'left'):
                return False
        if not J.signal and grp == 'B':
            if c.wait < 0.8:
                return False
            # yield to main-road cars close to their stop line
            for L2 in self.__approaches(J):
                if L2.g == 'A':
                    lst = self.laneCars.get(L2.id)
                    if lst and L2.length - lst[-1].s < 18.0:
                        return False
        # target lane space + merge reservation
        tgt = conn.nextObjs[0] if conn.nextObjs else None
        if tgt is not None:
            lst = self.laneCars.get(tgt.id)
            if lst:
                o = lst[0]
                if o.s < o.half + c.half + 5.0:
                    return False
                if o.v < 1.0 and o.s < o.half + 2.0 * c.half + 10.0:
                    return False        # don't block the box behind a standing queue
            for o in J.inside:
                if o.lane.k == 'c' and o.lane.to == conn.to and o is not c:
                    return False
        return True

    def __approaches(self, J):
        a = getattr(J, '_appr', None)
        if a is None:
            a = [L for L in self.roadLanes if L.j == J.id]
            try:
                J._appr = a
            except AttributeError:
                pass
        return a

    def __updateTraffic(self, dt):
        cars = self.cars
        if not cars:
            return
        laneCars = {}
        for c in cars:
            lst = laneCars.get(c.lane.id)
            if lst is None:
                laneCars[c.lane.id] = [c]
            else:
                lst.append(c)
        for lst in laneCars.values():
            if len(lst) > 1:
                lst.sort(key=lambda c: c.s)
        self.laneCars = laneCars
        pp = self.playerPos
        INF = 1e9
        dead = []
        for c in cars:
            L = c.lane
            lst = laneCars[L.id]
            gap = INF
            i = lst.index(c)
            if i + 1 < len(lst):
                o = lst[i + 1]
                gap = o.s - c.s - o.half - c.half - 2.5
            rem = L.length - c.s
            nxt = c.next
            if i + 1 >= len(lst):
                if L.k == 'r' and L.j is not None and nxt is not None and not c.granted:
                    if rem < 30.0:
                        if self.__canEnter(c, nxt):
                            c.granted = True
                        else:
                            g2 = rem - c.half - 0.6
                            if g2 < gap:
                                gap = g2
                if nxt is not None:
                    l2 = laneCars.get(nxt.id)
                    if l2:
                        o = l2[0]
                        g2 = rem + o.s - o.half - c.half - 2.5
                        if g2 < gap:
                            gap = g2
                    elif nxt.k == 'c' and nxt.nextObjs:
                        l3 = laneCars.get(nxt.nextObjs[0].id)
                        if l3:
                            o = l3[0]
                            g2 = rem + nxt.length + o.s - o.half - c.half - 2.5
                            if g2 < gap:
                                gap = g2
                elif not L.exit:
                    g2 = rem - c.half
                    if g2 < gap:
                        gap = g2
            if pp is not None:
                dx, dy = pp[0] - c.x, pp[1] - c.y
                if dx * dx + dy * dy < 900.0:
                    hr = math.radians(c.h)
                    fx, fy = math.sin(hr), -math.cos(hr)
                    fwd = dx * fx + dy * fy
                    lat = abs(dx * fy - dy * fx)
                    if fwd > 0.0 and lat < 3.4:
                        g2 = fwd - c.half - 2.5
                        if g2 < gap:
                            gap = g2
            vmax = c.vmax if L.k == 'r' else min(c.vmax, L.v)
            if gap < INF:
                vd = math.sqrt(2.0 * 7.0 * gap) if gap > 0.0 else 0.0
                if vd < vmax:
                    vmax = vd
            v = c.v
            if v < vmax:
                v = min(vmax, v + 5.0 * dt)
            else:
                v = max(vmax, v - 16.0 * dt)
            c.v = v
            if v < 0.3:
                c.wait += dt
                c.stuck += dt
            else:
                c.stuck = 0.0
                if L.k == 'r':
                    c.wait = 0.0 if rem > c.half + 3.0 else c.wait
            if c.stuck > 25.0 and not c.granted and L.k == 'r' and rem < c.half + 3.0:
                c.granted = True        # break rare deadlocks
            c.s += v * dt
            while c.s >= L.length:
                if nxt is None:
                    dead.append(c)
                    break
                c.s -= L.length
                if c.inJunction is not None:
                    c.inJunction.inside.pop(c, None)
                    c.inJunction = None
                if nxt.k == 'c':
                    J = self.junctions.get(nxt.node)
                    if J is not None:
                        J.inside[c] = (L.g, L.edge, nxt.turn)
                        c.inJunction = J
                c.lane = L = nxt
                c.seg = 0
                c.granted = False
                c.wait = 0.0
                nxt = c.next = self.__pickNext(L)
            else:
                self.__place(c)
        for c in dead:
            if c in self.cars:
                self.cars.remove(c)
                self.__despawnCar(c)
        return

    def __manageCars(self, initial=False):
        if not self.roadLanes:
            return
        fx, fy = self.focus
        R = ACTIVE_RADIUS
        R2 = R * R
        # despawn far cars
        for c in list(self.cars):
            dx, dy = c.x - fx, c.y - fy
            if dx * dx + dy * dy > (R + 25.0) ** 2:
                self.cars.remove(c)
                self.__despawnCar(c)
        # target count from lane length inside the radius
        near = []
        total = 0.0
        for L in self.roadLanes:
            dx, dy = L.mid[0] - fx, L.mid[1] - fy
            if dx * dx + dy * dy < R2:
                near.append(L)
                total += L.length
        self.target = min(MAX_CARS, int(self.density * total / 100.0))
        if len(self.cars) >= self.target or not near:
            return
        cx, cy, vx, vy = self.__camInfo()
        tries = 40 if initial else 6
        spawned = 0
        want = (self.target - len(self.cars)) if initial else min(2, self.target - len(self.cars))
        while tries > 0 and spawned < want:
            tries -= 1
            L = near[self.rng.randrange(len(near))]
            s = self.rng.uniform(4.0, max(4.5, L.length - 8.0))
            seg = min(len(L.pts) - 2, max(0, int(s / max(L.length, 1e-3) * (len(L.pts) - 1))))
            x, y = L.pts[seg]
            dx, dy = x - fx, y - fy
            d2 = dx * dx + dy * dy
            if d2 > R2:
                continue
            if not initial:
                if d2 < MIN_SPAWN_DIST * MIN_SPAWN_DIST:
                    continue
                ex, ey = x - cx, y - cy
                el = math.hypot(ex, ey) or 1.0
                if (ex * vx + ey * vy) / el > 0.35 and el < 160.0:
                    continue          # would pop in inside the view
            elif d2 < 18.0 * 18.0:
                continue
            ok = True
            for o in self.cars:
                if o.lane is L and abs(o.s - s) < o.half * 2 + 10.0:
                    ok = False
                    break
                ddx, ddy = o.x - x, o.y - y
                if ddx * ddx + ddy * ddy < 144.0:
                    ok = False
                    break
            if not ok:
                continue
            if self.__spawnCar(L, s) is not None:
                spawned += 1
        return

    # ================================================================ signals
    def __initSignals(self):
        self.masts = []
        self.mastRoot = self.root.attachNewNode('signals')
        if not self.data.get('masts'):
            return
        lens = self.__lensLayout()
        if not lens:
            return
        glow = self.tex('glow_bright.png')
        colors = {'red': (1.0, 0.12, 0.08, 1), 'amber': (1.0, 0.62, 0.08, 1), 'green': (0.3, 1.0, 0.3, 1)}
        # one flattened prototype per signal state (lit lens + halo, the two
        # others dimmed), instanced on every mast -> 2 geoms per visible mast
        DIM = 0.10
        protos = {}
        for st, active in (('G', 'green'), ('Y', 'amber'), ('R', 'red')):
            proto = NodePath('signal-%s' % st)
            discs = proto.attachNewNode('discs')
            halos = proto.attachNewNode('halos')
            for col, centers in lens.items():
                c = colors[col]
                k = 1.15 if col == active else DIM
                for (x, y, z, r) in centers:
                    f = _fan('lens', r * 1.08, (min(1, c[0] * k), min(1, c[1] * k), min(1, c[2] * k), 1))
                    f.reparentTo(discs)
                    f.setPos(x, y - 0.03, z)
                    if col == active:
                        h = _card('halo', r * 5.0, r * 5.0, glow)
                        h.reparentTo(halos)
                        h.setPos(x, y - 0.08, z)
                        h.setColor(*c)
            discs.setTwoSided(True)
            halos.setTwoSided(True)
            discs.flattenStrong()
            halos.flattenStrong()
            _additive(halos)
            protos[st] = proto
        self.signalProtos = protos
        for m in self.data['masts']:
            J = self.junctions.get(m['node'])
            if J is None or not J.signal:
                continue
            node = self.mastRoot.attachNewNode('mast')
            node.setPosHpr(m['x'], m['y'], 0.0, m['h'], 0, 0)
            states = {}
            for st, proto in protos.items():
                inst = proto.instanceTo(node)
                inst.stash()
                states[st] = inst
            node.stash()
            self.masts.append({'np': node, 'J': J, 'group': m['group'], 'states': states, 'state': None,
                               'x': m['x'], 'y': m['y'], 'on': False})
        return

    def __lensLayout(self):
        """Lens centres of the street-kit traffic_light_mast, per colour."""
        from panda3d.core import GeomVertexReader, TextureAttrib
        stem = KIT_DIR + 'traffic_light_mast'
        path = None
        for ext in ('.bam', '.egg'):
            if _exists(stem + ext):
                path = stem + ext
                break
        if path is None:
            return None
        m = loader.loadModel(path)
        out = {}
        for gnp in m.findAllMatches('**/+GeomNode'):
            gn = gnp.node()
            for i in range(gn.getNumGeoms()):
                ta = gn.getGeomState(i).getAttrib(TextureAttrib)
                name = ta.getTexture().getName() if ta and ta.getTexture() else ''
                if 'lamp_lens' not in name:
                    continue
                col = 'red' if 'red' in name else ('green' if 'green' in name else 'amber')
                r = GeomVertexReader(gn.getGeom(i).getVertexData(), 'vertex')
                pts = []
                while not r.isAtEnd():
                    v = r.getData3()
                    pts.append((v[0], v[1], v[2]))
                # cluster by x/z (one lens per head)
                clusters = []
                for p in pts:
                    for cl in clusters:
                        if abs(cl[0][0] - p[0]) < 0.8 and abs(cl[0][2] - p[2]) < 0.8:
                            cl.append(p)
                            break
                    else:
                        clusters.append([p])
                cs = []
                for cl in clusters:
                    xs = [p[0] for p in cl]
                    ys = [p[1] for p in cl]
                    zs = [p[2] for p in cl]
                    r_ = max(max(xs) - min(xs), max(zs) - min(zs)) / 2.0
                    cs.append(((min(xs) + max(xs)) / 2, min(ys), (min(zs) + max(zs)) / 2, max(0.15, r_)))
                out[col] = cs
        m.removeNode()
        return out

    def __updateSignals(self):
        fx, fy = self.focus
        R2 = SIGNAL_RADIUS * SIGNAL_RADIUS
        for m in self.masts:
            dx, dy = m['x'] - fx, m['y'] - fy
            on = dx * dx + dy * dy < R2
            if on != m['on']:
                m['on'] = on
                if on:
                    m['np'].unstash()
                else:
                    m['np'].stash()
                    if m['state'] is not None:
                        m['states'][m['state']].stash()
                    m['state'] = None
            if not on:
                continue
            st = m['J'].state(self.t, m['group'])
            if st == m['state']:
                continue
            if m['state'] is not None:
                m['states'][m['state']].stash()
            m['states'][st].unstash()
            m['state'] = st
        return

    # ================================================================ effects
    def __particle(self, kind, parent, pos, scale=1.0):
        from direct.particles.ParticleEffect import ParticleEffect
        from direct.particles import Particles, ForceGroup
        from panda3d.physics import BaseParticleRenderer, BaseParticleEmitter, LinearVectorForce
        pe = ParticleEffect()
        p = Particles.Particles('p-%s' % kind)
        p.setFactory('PointParticleFactory')
        p.setRenderer('SpriteParticleRenderer')
        fg = None
        if kind == 'jet':
            p.setEmitter('DiscEmitter')
            p.setPoolSize(36)
            p.setBirthRate(0.04)
            p.setLitterSize(2)
            p.setLitterSpread(1)
            p.factory.setLifespanBase(1.15)
            p.factory.setLifespanSpread(0.2)
            p.emitter.setEmissionType(BaseParticleEmitter.ETEXPLICIT)
            p.emitter.setRadius(0.25 * scale)
            p.emitter.setExplicitLaunchVector(Vec3(0, 0, 7.0 * math.sqrt(scale)))
            p.emitter.setAmplitude(1.0)
            p.emitter.setAmplitudeSpread(0.25)
            p.emitter.setOffsetForce(Vec3(0, 0, 0))
            fg = ForceGroup.ForceGroup('g')
            fg.addForce(LinearVectorForce(Vec3(0, 0, -20.0), 1.0, 0))
            tex, s0, s1, col = 'droplet_bright.png', 0.7, 0.4, Vec4(0.85, 0.93, 1.0, 0.8)
        elif kind == 'curtain':
            p.setEmitter('RingEmitter')
            p.setPoolSize(230)
            p.setBirthRate(0.02)
            p.setLitterSize(7)
            p.setLitterSpread(2)
            p.factory.setLifespanBase(0.9)
            p.factory.setLifespanSpread(0.15)
            p.emitter.setEmissionType(BaseParticleEmitter.ETRADIATE)
            p.emitter.setRadius(scale)
            p.emitter.setAmplitude(1.2)
            p.emitter.setAmplitudeSpread(0.3)
            p.emitter.setOffsetForce(Vec3(0, 0, 0.5))
            fg = ForceGroup.ForceGroup('g')
            fg.addForce(LinearVectorForce(Vec3(0, 0, -14.0), 1.0, 0))
            tex, s0, s1, col = 'droplet_bright.png', 0.65, 0.45, Vec4(0.8, 0.9, 1.0, 0.65)
        else:   # steam
            p.setEmitter('DiscEmitter')
            p.setPoolSize(16)
            p.setBirthRate(0.28)
            p.setLitterSize(1)
            p.setLitterSpread(0)
            p.factory.setLifespanBase(3.8)
            p.factory.setLifespanSpread(0.6)
            p.emitter.setEmissionType(BaseParticleEmitter.ETEXPLICIT)
            p.emitter.setRadius(0.7)
            p.emitter.setExplicitLaunchVector(Vec3(0.25, 0.1, 1.6))
            p.emitter.setAmplitude(1.0)
            p.emitter.setAmplitudeSpread(0.3)
            p.emitter.setOffsetForce(Vec3(0, 0, 0))
            tex, s0, s1, col = 'puff.png', 1.4, 5.5, Vec4(0.85, 0.85, 0.88, 0.55)
        p.factory.setMassBase(1.0)
        p.factory.setTerminalVelocityBase(400.0)
        p.setLocalVelocityFlag(1)
        p.setSystemGrowsOlderFlag(0)
        r = p.renderer
        r.setAlphaMode(BaseParticleRenderer.PRALPHAOUT)
        r.setUserAlpha(col[3])
        r.setTexture(self.tex(tex))
        r.setColor(col)
        r.setXScaleFlag(1)
        r.setYScaleFlag(1)
        # sprite size in world units ~ scale * 2 * texture pixels
        k = 0.5 / max(1, self.tex(tex).getXSize())
        r.setInitialXScale(s0 * k)
        r.setFinalXScale(s1 * k)
        r.setInitialYScale(s0 * k)
        r.setFinalYScale(s1 * k)
        r.setAlphaDisable(0)
        if kind != 'steam':
            r.setColorBlendMode(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha, ColorBlendAttrib.OOne)
        pe.addParticles(p)
        if fg is not None:
            pe.addForceGroup(fg)
        node = parent.attachNewNode('fx-%s' % kind)
        node.setPos(*pos)
        node.setDepthWrite(False)
        node.setBin('fixed', 30)
        node.setLightOff(1)
        rec = {'fx': pe, 'node': node, 'on': False, 'x': pos[0], 'y': pos[1]}
        self.particles.append(rec)
        return rec

    def __fxOn(self, rec, on):
        if rec['on'] == on:
            return
        rec['on'] = on
        try:
            if on:
                rec['fx'].start(parent=rec['node'], renderParent=rec['node'])
            else:
                rec['fx'].disable()
        except Exception:
            logging.exception('WorldAmbience: particle toggle failed')
        return

    def __initFountains(self):
        """Fountain water: scrolling streak sheets (one shared texture offset
        per frame for all fountains) falling off the bowls of the street-kit
        fountain, a spout column, a ripple disc and a small droplet sparkle
        (particles are kept tiny: sprite particles are CPU-expanded on some
        GL drivers)."""
        self.fountains = []
        froot = self.root.attachNewNode('fountains')
        self.waterRoot = froot
        ripple = self.tex('ripple_bright.png')
        streak = self.tex('water_streak_bright.png', clamp=False)
        for f in self.data.get('fountains', []):
            node = froot.attachNewNode('fountain')
            node.setPos(f['x'], f['y'], 0)
            node.stash()
            sc = float(f.get('s', 1.0))
            r = float(f.get('r', 5.3))
            tree = 'fountain_tree' in f.get('ref', '')
            rec = {'np': node, 'x': f['x'], 'y': f['y'], 'on': False, 'fx': []}
            water = node.attachNewNode('water')
            if tree:
                top = float(f.get('top', 7.6))
                rec['fx'].append(self.__particle('jet', node, (0, 0, top * 0.95), scale=max(0.4, sc * 0.7)))
                _sheet('spout', 0.12 * sc, top * 0.9, 0.05 * sc, top * 1.12, streak, 4, 0.6).reparentTo(water)
                rz = 0.2
            else:
                # street-kit fountain_tiered (bowl rims measured on the model, x scale)
                for (r0, z0, r1, z1, rep) in ((1.85, 7.9, 2.45, 4.75, 5), (3.48, 4.5, 3.95, 0.8, 8)):
                    _sheet('curtain', r0 * sc, z0 * sc, r1 * sc, z1 * sc, streak, rep, 1.0, bulge=0.25 * sc).reparentTo(water)
                _sheet('spout', 0.14 * sc, 9.6 * sc, 0.06 * sc, 11.4 * sc, streak, 3, 0.8).reparentTo(water)
                rec['fx'].append(self.__particle('jet', node, (0, 0, 10.4 * sc), scale=max(0.4, sc * 0.6)))
                rz = 0.85 * sc
            _additive(water)
            water.setColorScale(0.75, 0.85, 1.0, 1)
            water.flattenStrong()
            # ripple disc on the basin water
            rp = _card('ripple', r * 1.9, r * 1.9, ripple)
            rp.reparentTo(node)
            rp.setP(-90)
            rp.setZ(rz)
            _additive(rp)
            rp.setColorScale(0.6, 0.7, 0.8, 1)
            rec['ripple'] = rp
            self.fountains.append(rec)
        return

    def __initSigns(self):
        self.signs = []
        sroot = self.root.attachNewNode('signs')
        self.chaseRoot = sroot.attachNewNode('chase')
        glow = self.tex('glow_bright.png')
        chase = self.tex('chase_bright.png', clamp=False)
        for s in self.data.get('signs', []):
            node = sroot.attachNewNode('sign') if s['mode'] != 'chase' else self.chaseRoot.attachNewNode('sign')
            node.setPosHpr(s['x'], s['y'], s.get('z', 6.0) - 0.1, s['h'], 0, 0)
            col = s['color']
            w, h = s.get('w', 3.9), s.get('hgt', 0.85)
            halo = _card('halo', w * 1.7, h * 3.2, glow)
            halo.reparentTo(node)
            halo.setY(-0.06)
            halo.setColor(col[0], col[1], col[2], 0.9)
            halo.setTwoSided(True)
            halo.setDepthOffset(2)
            if s['mode'] == 'chase':
                for z in (h / 2 + 0.22, -h / 2 - 0.22):
                    strip = _card('bulbs', w + 0.4, 0.32, chase, uv=((0, 0), ((w + 0.4) / 1.0, 1)))
                    strip.reparentTo(node)
                    strip.setPos(0, -0.12, z)
                    strip.setColor(1.0, 0.9, 0.55, 1)
            _additive(node)
            node.stash()
            self.signs.append({'np': node, 'halo': halo, 'x': s['x'], 'y': s['y'], 'mode': s['mode'], 'on': False,
                               'off': 0.0, 'phase': self.rng.uniform(0, 6.28), 'level': 1.0})
        return

    def __initSearchlights(self):
        self.searchlights = []
        if not self.data.get('searchlights'):
            return
        from direct.interval.IntervalGlobal import Sequence, LerpHprInterval
        lroot = self.root.attachNewNode('searchlights')
        glow = self.tex('glow_bright.png')
        beamTex = None
        for s in self.data['searchlights']:
            base_ = lroot.attachNewNode('searchlight')
            base_.setPos(s['x'], s['y'], s['z'])
            pivot = base_.attachNewNode('pivot')
            beam = _beam("beam", 160.0, 0.6, 8.5)
            beam.reparentTo(pivot)
            _additive(beam)
            beam.setBin('fixed', 45)
            lamp = _card('lamp', 3.2, 3.2, glow)
            lamp.reparentTo(base_)
            lamp.setZ(0.6)
            lamp.setBillboardPointEye()
            _additive(lamp)
            h0 = s.get('h0', 0.0)
            sw = s.get('sweep', 55.0) / 2.0
            per = s.get('period', 9.0)
            a = Vec3(h0 - sw, -36.0, 0)
            b = Vec3(h0 + sw, -20.0, 0)
            pivot.setHpr(a)
            seq = Sequence(LerpHprInterval(pivot, per / 2.0, b, startHpr=a, blendType='easeInOut'),
                           LerpHprInterval(pivot, per / 2.0, a, startHpr=b, blendType='easeInOut'))
            seq.loop()
            try:
                seq.setT(per * s.get('phase', 0.0))
            except Exception:
                pass
            self.intervals.append(seq)
            self.searchlights.append({'np': base_, 'x': s['x'], 'y': s['y'], 'on': True, 'iv': seq})
        return

    def __initSteam(self):
        self.steam = []
        mroot = self.root.attachNewNode('manholes')
        tex = self.tex('manhole.png')
        for m in self.data.get('manholes', []):
            node = mroot.attachNewNode('manhole')
            node.setPos(m['x'], m['y'], 0.03)
            cover = _card('cover', 2.0, 2.0, tex)
            cover.reparentTo(node)
            cover.setP(-90)
            cover.setTransparency(TransparencyAttrib.MAlpha)
            cover.setDepthOffset(2)
            fx = self.__particle('steam', node, (0, 0, 0.2))
            node.stash()
            self.steam.append({'np': node, 'x': m['x'], 'y': m['y'], 'on': False, 'fx': [fx]})
        return

    def __initBirds(self):
        self.flocks = []
        broot = self.root.attachNewNode('birds')
        tex = self.tex('bird.png')
        for p in self.data.get('plazas', []):
            for sp in p.get('pigeons', [])[:2]:
                self.flocks.append(self.__makeFlock(broot, tex, sp[0], sp[1], self.rng.randint(5, 9), gull=False))
        if self.data.get('harbour'):
            for w in self.data.get('water', [])[:6]:
                self.flocks.append(self.__makeFlock(broot, tex, w[0], w[1], self.rng.randint(3, 6), gull=True))
        return

    def __makeFlock(self, parent, tex, x, y, n, gull):
        root = parent.attachNewNode('flock')
        root.setPos(x, y, 0)
        spin = root.attachNewNode('spin')
        birds = []
        for i in range(n):
            b = _card('bird', 1.0 if not gull else 2.4, 1.0 if not gull else 2.4, None, center=gull, uv=((0, 0), (0.5, 1)))
            b.reparentTo(spin)
            a = self.rng.uniform(0, 2 * math.pi)
            r = self.rng.uniform(0.5, 3.5)
            b.setPos(math.cos(a) * r, math.sin(a) * r, 0.08)
            if self.rng.random() < 0.5:
                b.setSx(-1)                 # face the other way
            b.setTwoSided(True)
            b.setBillboardAxis()
            b.setTransparency(TransparencyAttrib.MAlpha)
            if gull:
                b.setColorScale(1.6, 1.6, 1.65, 1)
            else:
                b.setColorScale(0.8, 0.78, 0.78, 1)
            birds.append((b, a, r))
        spin.setTexture(tex if gull else self.tex('pigeon.png'), 1)
        spin.setTexOffset(TextureStage.getDefault(), 0.0, 0)
        root.stash()
        f = {'np': root, 'spin': spin, 'birds': birds, 'x': x, 'y': y, 'on': False, 'gull': gull,
             'state': 'fly' if gull else 'ground', 'alt': 22.0 if gull else 0.0, 'timer': 0.0,
             'ang': self.rng.uniform(0, 360), 'rate': self.rng.uniform(18, 30) * (1 if self.rng.random() < 0.5 else -1),
             'flap': 0.0, 'radius': self.rng.uniform(10, 18) if gull else 8.0}
        if gull:
            for b, a, r in birds:
                b.setPos(math.cos(a) * f['radius'] + r, math.sin(a) * f['radius'], self.rng.uniform(-2, 2))
        return f

    def __updateFastFx(self, dt):
        t = self.t
        # chase bulbs: one texture offset for every chase strip
        if self.chaseRoot is not None:
            self.chaseRoot.setTexOffset(TextureStage.getDefault(), -(int(t * 9.0) % 4) * 0.25, 0)
        # falling water: one texture offset for every fountain sheet
        if self.fountains:
            self.waterRoot.setTexOffset(TextureStage.getDefault(), 0, -t * 1.6)
        # ripples
        for f in self.fountains:
            if f['on']:
                f['ripple'].setR(t * 12.0)
                s = 1.0 + 0.04 * math.sin(t * 3.0)
                f['ripple'].setScale(s)
        # neon at ~15 Hz
        self._neonAcc = getattr(self, '_neonAcc', 0.0) + dt
        if self._neonAcc > 0.066:
            self._neonAcc = 0.0
            rnd = self.rng.random
            for s in self.signs:
                if not s['on']:
                    continue
                m = s['mode']
                if m == 'flicker':
                    if s['off'] > 0:
                        s['off'] -= 0.066
                        lvl = 0.08 if rnd() < 0.7 else 0.9
                    else:
                        lvl = 0.9 + 0.1 * rnd()
                        if rnd() < 0.02:
                            s['off'] = rnd() * 0.6
                elif m == 'pulse':
                    lvl = 0.65 + 0.35 * math.sin(t * 1.6 + s['phase'])
                elif m == 'chase':
                    lvl = 0.85 + 0.15 * math.sin(t * 5.0 + s['phase'])
                else:
                    lvl = 0.85
                if abs(lvl - s['level']) > 0.02:
                    s['level'] = lvl
                    s['halo'].setColorScale(lvl, lvl, lvl, 1)
        # birds
        for f in self.flocks:
            if f['on']:
                self.__updateFlock(f, dt)
        return

    def __updateFlock(self, f, dt):
        f['timer'] -= dt
        st = f['state']
        pp = self.playerPos or self.focus
        if st == 'ground':
            dx, dy = pp[0] - f['x'], pp[1] - f['y']
            if dx * dx + dy * dy < 7.5 * 7.5 or f['timer'] < -60.0:
                f['state'] = 'up'
                f['timer'] = 0.0
                f['spin'].setTexture(self.tex('bird.png'), 1)
                for b, a, r in f['birds']:
                    b.setZ(0.5)
            else:
                # pecking (flock-wide frame toggle) and little hops of single birds
                if self.rng.random() < dt * 1.5:
                    f['fr'] = 0.5 - f.get('fr', 0.0)
                    f['spin'].setTexOffset(TextureStage.getDefault(), f['fr'], 0)
                if self.rng.random() < dt * 2.0:
                    b, a, r = f['birds'][self.rng.randrange(len(f['birds']))]
                    b.setZ(0.08 + self.rng.random() * 0.3)
                elif self.rng.random() < dt * 4.0:
                    b, a, r = f['birds'][self.rng.randrange(len(f['birds']))]
                    b.setZ(0.08)
                return
        # flying: flap + circle
        f['flap'] += dt
        if f['flap'] > 0.09:
            f['flap'] = 0.0
            f['fr'] = 0.5 - f.get('fr', 0.0)
            f['spin'].setTexOffset(TextureStage.getDefault(), f['fr'], 0)
        f['ang'] += f['rate'] * dt * (2.0 if st != 'fly' else 1.0)
        spin = f['spin']
        if st == 'up':
            f['alt'] = min(20.0, f['alt'] + dt * 9.0)
            if f['alt'] >= 20.0:
                f['state'] = 'fly'
                f['timer'] = self.rng.uniform(12.0, 22.0)
                for b, a, r in f['birds']:
                    b.setPos(math.cos(a) * f['radius'] + r * 0.6, math.sin(a) * f['radius'], self.rng.uniform(-1.5, 1.5))
        elif st == 'fly' and not f['gull'] and f['timer'] < 0.0:
            dx, dy = pp[0] - f['x'], pp[1] - f['y']
            if dx * dx + dy * dy > 15.0 * 15.0:
                f['state'] = 'down'
        elif st == 'down':
            f['alt'] = max(0.0, f['alt'] - dt * 6.0)
            if f['alt'] <= 0.0:
                f['state'] = 'ground'
                f['timer'] = self.rng.uniform(0, 30)
                f['fr'] = 0.0
                spin.setTexture(self.tex('pigeon.png'), 1)
                spin.setTexOffset(TextureStage.getDefault(), 0.0, 0)
                for b, a, r in f['birds']:
                    b.setPos(math.cos(a) * r, math.sin(a) * r, 0.08)
                spin.setHpr(0, 0, 0)
                spin.setZ(0)
                return
        spin.setH(f['ang'])
        spin.setZ(f['alt'] + (1.2 * math.sin(self.t * 0.7) if f['gull'] else 0.0))
        return

    # ================================================================ LOD
    def __lodEffects(self):
        fx, fy = self.focus
        R2 = EFFECT_RADIUS * EFFECT_RADIUS

        def near(x, y, r2=R2):
            dx, dy = x - fx, y - fy
            return dx * dx + dy * dy < r2

        for group, cap in ((self.fountains, MAX_FOUNTAINS), (self.steam, MAX_STEAM)):
            ranked = sorted(group, key=lambda r_: (r_['x'] - fx) ** 2 + (r_['y'] - fy) ** 2)
            allowed = set(id(r_) for r_ in ranked[:cap])
            for rec in group:
                on = id(rec) in allowed and near(rec['x'], rec['y'], (EFFECT_RADIUS * (0.8 if group is self.steam else 1.0)) ** 2)
                if on != rec['on']:
                    rec['on'] = on
                    if on:
                        rec['np'].unstash()
                    else:
                        rec['np'].stash()
                    for p in rec['fx']:
                        self.__fxOn(p, on)
        for s in self.signs:
            on = near(s['x'], s['y'], (EFFECT_RADIUS * 1.4) ** 2)
            if on != s['on']:
                s['on'] = on
                if on:
                    s['np'].unstash()
                else:
                    s['np'].stash()
        for f in self.flocks:
            on = near(f['x'], f['y'], (EFFECT_RADIUS * (1.6 if f['gull'] else 0.8)) ** 2)
            if on != f['on']:
                f['on'] = on
                if on:
                    f['np'].unstash()
                else:
                    f['np'].stash()
        for s in self.searchlights:
            on = near(s['x'], s['y'], SEARCHLIGHT_RADIUS ** 2)
            if on != s['on']:
                s['on'] = on
                if on:
                    s['np'].unstash()
                    s['iv'].resume()
                else:
                    s['np'].stash()
                    s['iv'].pause()
        return

    # ================================================================ audio
    def __initAudio(self):
        self.audioEmitters = {}
        for e in self.data.get('audio', []):
            self.audioEmitters.setdefault(e['kind'], []).append((e['x'], e['y'], e['r']))
        gains = {'traffic': 0.35, 'fountain': 0.55, 'casino': 0.45, 'crowd': 0.35, 'harbour': 0.6}
        for kind in self.audioEmitters:
            path = '%s/amb_%s.wav' % (SOUND_DIR, kind)
            if not _exists(path):
                continue
            try:
                snd = loader.loadSfx(path)
            except Exception:
                logging.warning('WorldAmbience: cannot load %s', path)
                continue
            if snd is None:
                continue
            snd.setLoop(True)
            snd.setVolume(0.0)
            self.sounds[kind] = {'sound': snd, 'gain': gains.get(kind, 0.4), 'playing': False, 'vol': 0.0}
        return

    def __updateAudio(self):
        if not self.sounds:
            return
        try:
            from proto.engine.SoundManager import SoundManager
            sm = SoundManager.getSingleton()
            muted = sm is not None and sm.isSoundOff()
        except Exception:
            muted = False
        fx, fy = self.focus
        cx, cy, vx, vy = self.__camInfo()
        rx, ry = vy, -vx               # camera right in the ground plane
        for kind, rec in self.sounds.items():
            best = 0.0
            pan = 0.0
            for (x, y, r) in self.audioEmitters.get(kind, ()):
                dx, dy = x - fx, y - fy
                d2 = dx * dx + dy * dy
                if d2 >= r * r:
                    continue
                d = math.sqrt(d2)
                g = (1.0 - d / r) ** 1.6
                if g > best:
                    best = g
                    pan = (dx * rx + dy * ry) / (d or 1.0) * min(1.0, d / 12.0)
            if kind == 'traffic':
                best *= min(1.0, 0.35 + 0.65 * len(self.cars) / 12.0)
            vol = best * rec['gain']
            if muted or self.hidden:
                vol = 0.0
            snd = rec['sound']
            if vol > 0.005:
                if not rec['playing']:
                    snd.setVolume(vol)
                    snd.setTime(random.random() * max(0.0, snd.length() - 0.1))
                    snd.play()
                    rec['playing'] = True
                elif abs(vol - rec['vol']) > 0.005:
                    snd.setVolume(vol)
                try:
                    snd.setBalance(max(-0.8, min(0.8, pan)))
                except Exception:
                    pass
            elif rec['playing']:
                snd.stop()
                rec['playing'] = False
            rec['vol'] = vol
        return

    # ================================================================ debug
    def report(self):
        st = self.stats
        n = max(1, st['frames'])
        return {'scene': self.scene, 'cars': len(self.cars), 'target': self.target, 'frames': st['frames'],
                'avg_ms': round(st['time'] / n * 1000.0, 3), 'max_ms': round(st['max'] * 1000.0, 3),
                'active_fountains': sum(1 for f in self.fountains if f['on']),
                'active_signs': sum(1 for s in self.signs if s['on']),
                'active_masts': sum(1 for m in self.masts if m['on']),
                'active_flocks': sum(1 for f in self.flocks if f['on']),
                'active_steam': sum(1 for f in self.steam if f['on']),
                'sounds': dict((k, round(v['vol'], 3)) for k, v in self.sounds.items())}

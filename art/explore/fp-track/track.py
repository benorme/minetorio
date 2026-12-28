"""Every kind of track the approved straight lacks.

One rule draws them all: the approved `straight-rail` is baked once, and its own
rails, sleepers and ballast are laid again along the centre line of each piece.
Rails become short chords between points on the line, sleepers stand square to
it, ballast is painted along it. The raised straight is made the same way, and
the raised curves are that deck laid along the same lines. See notes.md."""
import math
from bisect import bisect
import painters
from palette import PALETTE
from kit import Model
from kit.paint import Paint
from painters import T, add, bolts, box, fill, finish, frame, h01, shade, text
from rail import track as approved

painters.PAINT.add("railred")
RED = "railred"
ODD = math.atan(.5)                                              # heading of the joints between straight and diagonal: that of a half diagonal
REACH = {0: .24, 1: .43}                                         # handles, in chord lengths: at a straight or diagonal end; at an odd end
CHORDS = 5                                                       # to one curved piece: two sleepers each
H = 96                                                           # how far raised track is lifted: three tiles
SECT = ((-14, -11), (11, 14))                                    # the two rail heads, across the line (18..21 and 43..46 of 64)
PLATE, PLAIN = 5, [*range(0, 27), *range(38, 64)]                # half a fishplate; the rows of the approved rail that have none


# ---- the approved straight, baked, as the stock everything is cut from -------------
def stock():
    m = approved()
    m.bake(PALETTE, finish)
    b = m.parts[0].boxes
    return {"ballast": b[0].face, "sleepers": [q.face for q in b[1:5]], "foot": [b[5].face, b[7].face], "rail": [b[6].face, b[8].face]}


STOCK = stock()


# ---- centre lines ------------------------------------------------------------------
class Line:
    """A piece's centre line in pixels about its middle, x east and z south, from
    its ends (tiles) and the directions out of them (sixteenths, clockwise)."""

    def __init__(self, a, da, b, db):
        out = lambda d: (d // 4 * math.pi / 2 + (0, ODD, math.pi / 4, math.pi / 2 - ODD)[d % 4])      # noqa: E731
        A, B = [v * 32 for v in a], [v * 32 for v in b]
        c, ha, hb = math.dist(A, B), out(da), out(db)
        ra, rb = c * REACH[da % 2], c * REACH[db % 2]
        self.p = A, [A[0] - math.sin(ha) * ra, A[1] + math.cos(ha) * ra], [B[0] - math.sin(hb) * rb, B[1] + math.cos(hb) * rb], B
        self.h = [0.0]
        q = A
        for i in range(1, 513):
            r = self.xz(i / 512)
            self.h.append(self.h[-1] + math.dist(q, r))
            q = r
        self.length = self.h[-1]
        self.sleepers = round(self.length / 16)
        self.pitch = self.length / self.sleepers

    def xz(self, t):
        u, p = 1 - t, self.p
        return [u ** 3 * p[0][k] + 3 * u * u * t * p[1][k] + 3 * u * t * t * p[2][k] + t ** 3 * p[3][k] for k in (0, 1)]

    def at(self, s):
        """(x, z, heading clockwise from north) at a distance along the line."""
        i = min(max(bisect(self.h, s) - 1, 0), 511)
        t = min(max((i + (s - self.h[i]) / (self.h[i + 1] - self.h[i])) / 512, 0), 1)
        u, p = 1 - t, self.p
        d = [u * u * (p[1][k] - p[0][k]) + 2 * u * t * (p[2][k] - p[1][k]) + t * t * (p[3][k] - p[2][k]) for k in (0, 1)]
        return (*self.xz(t), math.atan2(d[0], -d[1]))


LINES = {"diagonal": Line((-1, 1), 10, (1, -1), 2), "half-diagonal": Line((1, 2), 7, (-1, -2), 15),
         "curved-a": Line((0, 2), 8, (-1, -3), 15), "curved-b": Line((1, 2), 7, (-2, -2), 14)}


def ramp_y(s):
    """The ramp's height at a distance from its foot, and its grade: four tiles of
    easing, eight tiles at one in four, four of easing."""
    return (s * s / 1024, s / 512) if s < 128 else (16 + (s - 128) / 4, .25) if s < 384 else (96 - (512 - s) ** 2 / 1024, (512 - s) / 512)


class Climb:
    """The ramp as a line running north, which also rises."""
    length, sleepers, pitch = 512, 32, 16

    def at(self, s):
        return 0, 256 - s, 0


# ---- laying boxes along a line -----------------------------------------------------
def turned(b, mid, size, axis, deg, faces, solid=False):
    """A whole-pixel box of `size` whose middle stands at `mid`, turned about "x" or "y"."""
    lo = [round(mid[k] - size[k] / 2 + 1e-6) for k in range(3)]
    e = [mid[k] - lo[k] - size[k] / 2 for k in range(3)]
    a = "xyz".index(axis)
    assert abs(e[a]) < .02, (mid, size)
    rot = None
    if abs(deg) > 1e-3:
        i, j = {0: (1, 2), 1: (2, 0)}[a]                         # the plane it turns in
        k = 1 / (2 * math.tan(math.radians(deg) / 2))
        o = [lo[n] + size[n] / 2 for n in range(3)]
        o[i], o[j] = o[i] + e[i] / 2 - e[j] * k, o[j] + e[j] / 2 + e[i] * k
        rot = (axis, round(deg, 5), tuple(round(v, 4) for v in o))
    else:
        assert max(map(abs, e)) < .02, (mid, size)
    q = b.box(lo, [lo[k] + size[k] for k in range(3)], None, solid=solid, rot=rot, **faces)
    q.facet, q.raw = "lrtb", True
    return q


def along(face, d, f, src):
    """Fill face f, which runs along the line, from `face`; src(a) is the row for row a, both counted from the front."""
    for j in range(f.h):
        for i in range(f.w):
            if d in ("up", "down"):
                a = src(j if d == "up" else f.h - 1 - j)
                f.set(i, j, face.px[a if d == "up" else face.h - 1 - a][i])
            else:
                a = src(i if d == "west" else f.w - 1 - i)
                f.set(i, j, face.px[j][a if d == "west" else face.w - 1 - a])


class Way:
    """Lays members and sleepers on one model along one line."""

    def __init__(self, m, b, line, cuts, y=0, grade=None):
        self.m, self.b, self.line, self.cuts, self.y, self.grade = m, b, line, cuts, y, grade
        self.cx, self.cz = m.footprint[0] * 16, m.footprint[1] * 16

    def spot(self, s, u, v):
        x, z, h = self.line.at(s)
        y, g = self.grade(s) if self.grade else (self.y, 0)
        n = math.atan(g)
        return self.cx + x + u * math.cos(h), y + v * math.cos(n), self.cz + z + u * math.sin(h) + v * math.sin(n)

    def member(self, u, v, faces, k, joints=None, ends=False):
        """The k-th chord of a member whose section is u by v (ranges across and up). `faces` are its approved faces."""
        s0, s1 = self.cuts[k], self.cuts[k + 1]
        um, vm = sum(u) / 2, sum(v) / 2
        p, q = self.spot(s0, um, vm), self.spot(s1, um, vm)
        d = [q[i] - p[i] for i in range(3)]
        L = math.dist(p, q)
        n = math.ceil(L - .02)
        slip = (n - L) / 2 / L * ((k == 0) - (k == len(self.cuts) - 2))          # the outer end of a piece is exact
        mid = [(p[i] + q[i]) / 2 + slip * d[i] for i in range(3)]
        size = u[1] - u[0], v[1] - v[0], n
        w = 16 / self.line.pitch                                 # a sleeper's bay is always 16 rows of texture

        def src(a):
            t = (s0 + (n - a - .5) / n * (s1 - s0)) * w          # distance from the start, in rows
            if joints is None:
                return 63 - int(t % 64)
            for j in joints:
                if abs(t - j * w) < PLATE:
                    return 63 - int(32 + t - j * w)
            return PLAIN[int(t % len(PLAIN))]
        made = {d_: Paint(lambda f, d_=d_: along(faces[d_], d_, f, src)) for d_ in faces if d_ in ("up", "down", "east", "west")}
        if ends:
            made.update({d_: Paint(lambda f, d_=d_: f.px.__setitem__(slice(None), [r[:] for r in faces[d_].px])) for d_ in ("north", "south")
                         if (d_ == "south" and k == 0 or d_ == "north" and k == len(self.cuts) - 2) and d_ in faces})
        axis, deg = ("x", math.degrees(math.atan2(d[1], -d[2]))) if self.grade else ("y", -math.degrees(math.atan2(d[0], -d[2])))
        return turned(self.b, mid, size, axis, deg, made)

    def sleeper(self, i, only, part=None):
        s = (i + .5) * self.line.pitch
        x, z, h = self.line.at(s)
        g = self.grade(s)[1] if self.grade else 0
        f = STOCK["sleepers"][3 - i % 4]
        made = {d: Paint(lambda q, d=d: q.px.__setitem__(slice(None), [r[:] for r in f[d].px])) for d in only}
        axis, deg = ("x", math.degrees(math.atan(g))) if self.grade else ("y", -math.degrees(h))
        turned(part or self.b, self.spot(s, 0, 3), (50, 4, 10), axis, deg, made)

    def rails(self, k, joints, ends=True):
        for i, (a, c) in enumerate(SECT):
            self.member((a - 2, c + 2), (5, 6), {"up": STOCK["foot"][i]["up"]}, k, joints)
            self.member((a, c), (5, 11), {d: v for d, v in STOCK["rail"][i].items() if d != "down"}, k, joints, ends)


def ballast(m, b, line):
    """One flat cut-out the size of the piece, painted along the line: chords would lie in one plane and flicker where they cross."""
    cx, cz = m.footprint[0] * 16, m.footprint[1] * 16
    pts = [(s, *line.at(s)) for s in (line.length * i / 96 for i in range(97))]
    lo = [min(math.floor(p[k] - 30 * abs((math.cos, math.sin)[k - 1](p[3]))) for p in pts) for k in (1, 2)]
    hi = [max(math.ceil(p[k] + 30 * abs((math.cos, math.sin)[k - 1](p[3]))) for p in pts) for k in (1, 2)]
    face, w = STOCK["ballast"]["up"], 16 / line.pitch

    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                x, z = lo[0] + i + .5, lo[1] + j + .5
                s, px, pz, h = min(pts, key=lambda p: (p[1] - x) ** 2 + (p[2] - z) ** 2)
                dx, dz = x - px, z - pz
                f_, u = dx * math.sin(h) - dz * math.cos(h), dx * math.cos(h) + dz * math.sin(h)
                s += f_
                f.set(i, j, None)
                if -1e-6 <= s <= line.length + 1e-6 and abs(u) < 30:
                    f.set(i, j, face.px[63 - int(s * w % 64)][int(u + 30)])
    q = b.box((cx + lo[0], 0, cz + lo[1]), (cx + hi[0], 2, cz + hi[1]), None, up=Paint(fn), solid=False)
    q.facet, q.raw = "lrtb", True


SHARED = {"curved-a": (6, 4), "curved-b": (5, 7)}                # sleepers a main line's own replace, at the front and at the back end: those under 9 px from its middle


def cuts_of(line, n):
    return [line.length * i / n for i in range(n + 1)]


def joints_of(line, n):
    """Fishplates hide every other bend; a piece with one chord has one in the middle, as the approved straight."""
    return [line.length / 2] if n == 1 else [line.length * i / n for i in range(1, n, 2)]


def lay_sleepers(m, way, kind, only):
    """Shape bit 1: the front end leaves another line there; bit 2: the back end does."""
    n, (a, z) = way.line.sleepers, SHARED.get(kind, (0, 0))
    parts = {}
    for i in range(n):
        codes = tuple(c for c in range(4) if not (c & 1 and i < a or c & 2 and i >= n - z))
        if kind not in SHARED:
            parts.setdefault(codes, way.b)
        elif codes not in parts:
            parts[codes] = m.part("sleepers%d" % len(parts), shapes=list(codes))
        way.sleeper(i, only, parts[codes])


def ground(name, kind, foot):
    line = LINES[kind]
    n = CHORDS if kind in SHARED else 1
    m = Model(name, foot, "track-turnout" if kind in SHARED else "none", res=32, contact=0, overhang=True)
    b = m.part("track")
    ballast(m, b, line)
    way = Way(m, b, line, cuts_of(line, n))
    lay_sleepers(m, way, kind, ("up", "north", "south", "east", "west"))
    for k in range(n):
        way.rails(k, joints_of(line, n))
    return m


# ---- the raised deck ----------------------------------------------------------------
def girder(f):
    """A plate girder from the side: top flange, web stiffened under every sleeper, a splice every two tiles."""
    for y in range(f.h):
        for x in range(f.w):
            v = .9 if y == 0 else .3 if y == 1 else -1.5 if y in (2, 3) else -.55
            q = x % 16
            if y > 1:
                v += .95 if q == 8 else -.9 if q == 9 else 0
            f.set(x, y, T("char", v))
    for x in (*range(0, 5), *range(f.w - 5, f.w)):               # the splice plate, half on each piece
        for y in range(3, f.h):
            f.set(x, y, T("char", .5 if y > 3 else 1))
            if x in (2, f.w - 3) and y % 3 == 2:
                f.set(x, y, T("steel", .4))


def fascia(inner=False):
    """The kerb that keeps the sleepers square: dark steel, a red line along its top edge."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T(RED, .3 - .3 * y) if y < 2 else T("char", .1 + (-1.1 if y == 2 else -.8 if y == f.h - 1 else 0) - (.7 if inner else 0)))
        for x in range(8, f.w, 16):                              # bolted to every sleeper
            for q in (x - 3, x + 2):
                f.set(q, 4, T("steel", .3)), add(f, q, 5, -1.2)
        for x in (0, f.w - 1):
            for y in range(1, f.h):
                add(f, x, y, -1.4)
    return Paint(fn)


def lattice(f):
    """Flat bracing between the girders: a strut at every tile, one stay between, leaning turn about."""
    for y in range(f.h):
        for x in range(f.w):
            k = (y % 32 + .5) / 32 * f.w
            k = f.w - k if y // 32 % 2 else k
            f.set(x, y, T("char", .2) if y % 32 in (0, 1, 31) or abs(x + .5 - k) < 2 else None)


def undersides(f):
    """The sleepers and the kerb from below, in one face; daylight between."""
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("char", -1.1) if 3 <= y % 16 < 13 or x < 2 or x > f.w - 3 else None)


def grating(f):
    """Open steel flooring between the sleepers, dark, level with the top of the ballast on the ground."""
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("char", -1.2 + (.7 if x % 6 == 0 else .4 if y % 4 == 1 else -.6 * h01(x // 6, y // 4, 5)) - (.7 if y % 16 in (2, 13) else 0)))


GIRDER, FLANGE, EDGE = ((-15, -10), (10, 15)), ((-17, -8), (8, 17)), ((-27, -25), (25, 27))
LEVEL = {"girder": (-14, 1), "flange": (-16, -14), "edge": (0, 8), "lattice": (-12, -11), "under": (1, 2)}      # above the lifted ground


def deck_stock():
    """The raised straight's own steelwork, painted and worn once, straight; curves are cut from it."""
    m = Model("elevated-straight-rail", (2, 2), "none", res=32, contact=0)
    b = m.part("deck")

    def one(u, v, **kw):
        q = b.box((32 + u[0], H + v[0], 0), (32 + u[1], H + v[1], 64), None, solid=False, **kw)
        q.facet = "lr"
        return q
    out = {"girder": [], "flange": [], "edge": []}
    end = fill("char", -.2) + shade(0, 0, 9, 2, .8)
    for u, w in zip(GIRDER, FLANGE):
        out["girder"].append(one(u, LEVEL["girder"], east=Paint(girder), west=Paint(girder), north=end, south=end))
        lip = fill("char", .6) + shade(0, 1, 64, 1, -.7)
        out["flange"].append(one(w, LEVEL["flange"], east=lip, west=lip, up=fill("char", -.4), down=fill("char", .7) + bolts(x=1, pitch=8, start=4) + bolts(x=-2, pitch=8, start=4)))
    tip = fill("char", .1) + box(0, 0, 2, 2, RED, .2)
    for i, u in enumerate(EDGE):
        o, n = ("west", "east") if i == 0 else ("east", "west")
        out["edge"].append(one(u, LEVEL["edge"], up=fill(RED, .5), down=fill("char", 0), south=tip, north=tip, **{o: fascia(), n: fascia(True)}))
    out["lattice"] = [one((-10, 10), LEVEL["lattice"], down=Paint(lattice))]
    out["under"] = [one((-27, 27), LEVEL["under"], up=Paint(grating), down=Paint(undersides))]
    m.bake(PALETTE, finish)
    return {k: [q.face for q in v] for k, v in out.items()}


DECK = deck_stock()
SECTS = {"girder": GIRDER, "flange": FLANGE, "edge": EDGE, "lattice": ((-10, 10),), "under": ((-27, 27),)}


def deck(way, k, skip=(("edge", "north"), ("edge", "south"), ("edge", "down")), ends=True):
    for name, sects in SECTS.items():
        for u, faces in zip(sects, DECK[name]):
            way.member(u, LEVEL[name], {d: f for d, f in faces.items() if (name, d) not in skip}, k, None, ends)


def raised(name, kind, foot):
    line = LINES[kind] if kind else Climb()
    m = Model(name, foot, "track-turnout" if kind in SHARED else "none", res=32, contact=0, overhang=bool(kind))
    b = m.part("track")
    if not kind:
        line = Line((0, 1), 8, (0, -1), 0)
    n = CHORDS if kind in SHARED else 1
    way = Way(m, b, line, cuts_of(line, n), H)
    lay_sleepers(m, way, kind, ("up", "north", "south"))
    for k in range(n):
        way.rails(k, joints_of(line, n))
        deck(way, k)
    return m


def strip():
    """Stock for the game's own laying: one approved rail, its texture rolled half a length, so that the fishplate falls at the ends."""
    m = Model("track-rail", (1, 2), "none", res=32, contact=0)
    b = m.part("rail")
    roll = lambda i: (i + 32) % 64                               # noqa: E731
    for lo, hi, faces in (((13, 5, 0), (20, 6, 64), {"up": STOCK["foot"][0]["up"]}), ((15, 5, 0), (18, 11, 64), STOCK["rail"][0])):
        made = {}
        for d, g in faces.items():
            if d == "up":
                made[d] = Paint(lambda f, g=g: [f.set(i, j, g.px[roll(j)][i]) for j in range(f.h) for i in range(f.w)] and None)
            elif d in ("east", "west"):
                made[d] = Paint(lambda f, g=g: [f.set(i, j, g.px[j][roll(i)]) for j in range(f.h) for i in range(f.w)] and None)
        q = b.box(lo, hi, None, solid=False, **made)
        q.facet, q.raw = "lrtb", True
    return m


def models():
    return [strip(), ground("diagonal-rail", "diagonal", (2, 2)), ground("half-diagonal-rail", "half-diagonal", (2, 2)),
            ground("curved-rail-a", "curved-a", (2, 6)), ground("curved-rail-b", "curved-b", (2, 5)),
            raised("elevated-straight-rail", None, (2, 2)), raised("elevated-diagonal-rail", "diagonal", (2, 2)),
            raised("elevated-half-diagonal-rail", "half-diagonal", (2, 2)),
            raised("elevated-curved-rail-a", "curved-a", (2, 6)), raised("elevated-curved-rail-b", "curved-b", (2, 5))]

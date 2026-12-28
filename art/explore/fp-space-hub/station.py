"""Space platform hub and cargo bay. Ancestor: a space station's node, with four
pressurised logistics modules berthed round it pinwheel fashion.

One berthing ring (25 px radius, axis 52 px up) is used everywhere: at the end and
on the flank of each hub module, on all four sides of a bay, and facing up as the
pod dock. The hub's rings stand 64 and 192 px along each side, a bay's 64, so two
bays to a side meet it ring to ring, and every dock falls on one four-tile grid."""
import math
import painters
from kit import Model, anim
from kit.paint import Face, Paint, at
from painters import T, add, bolts, box, fill, frame, h01, hseam, ladder, light, recess, text
from shapes import _cross, _facets, _fill, bar, cone, lamp, pipe, round_cap, sheet, vcyl

HUB, BAY = "space-platform-hub", "cargo-bay"
painters.ERA.update({HUB: painters.LATE, BAY: painters.LATE})   # built in orbit: nothing rusts, nothing is muddy
DECK, AXIS, R, RING = 16, 52, 35, 25


# ---- turning a quarter of the model into all four ----------------------------------
ROUND = {"north": "east", "east": "south", "south": "west", "west": "north", "up": "up", "down": "down"}


def _quarter(paint, d):
    """A top or underside turned a quarter clockwise, seen from above."""
    def fn(f):
        a = Face(f.h, f.w, pal=f.pal)
        paint(a)
        for j in range(f.h):
            for i in range(f.w):
                f.px[j][i] = a.px[a.h - 1 - i][j] if d == "up" else a.px[i][a.w - 1 - j]
    return Paint(fn)


class Turn:
    """A part seen through k quarter turns clockwise about the middle of a
    model `size` px across. Takes the same calls as a Part."""

    def __init__(self, part, k, size):
        self.p, self.k, self.s = part, k % 4, size

    def pt(self, c):
        for _ in range(self.k):
            c = (self.s - c[2], c[1], c[0])
        return c

    def vec(self, a):
        a = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[a] if isinstance(a, str) else a
        for _ in range(self.k):
            a = (-a[2], a[1], a[0])
        return a

    def rotated(self, axis, angle, pivot):
        return self.p.rotated(self.vec(axis), angle, self.pt(pivot))

    def box(self, lo, hi, paint, *, side=None, only=None, solid=True, glow=False, rot=None, **over):
        f = dict.fromkeys(ROUND, paint)
        if side:
            f.update(dict.fromkeys(("north", "south", "east", "west"), side))
        f.update({k: v for k, v in over.items() if v})
        f = {k: v for k, v in f.items() if v and (not only or k in only)}
        if rot:
            c = rot[2] if len(rot) > 2 and rot[2] else [(a + b) / 2 for a, b in zip(lo, hi)]
            rot = self.vec(rot[0]), rot[1], self.pt(c)
        for _ in range(self.k):
            f = {ROUND[d]: _quarter(q, d) if d in ("up", "down") else q for d, q in f.items()}
        a, b = self.pt(lo), self.pt(hi)
        return self.p.box(tuple(map(min, a, b)), tuple(map(max, a, b)), None, solid=solid, glow=glow, rot=rot, **f)


# ---- surfaces ----------------------------------------------------------------------
_CELL = {}


def _crease(x, y, s, size=6.0):
    """The folds of a blanket: flats tilted every way, lit from the top left."""
    k = _CELL.get((x, y, s))
    if k is None:
        u, v = x / size, y / size
        i, j = math.floor(u), math.floor(v)
        d = []
        for a in range(i - 1, i + 2):
            for b in range(j - 1, j + 2):
                p, q = u - a - h01(a, b, 81 + s), v - b - h01(a, b, 82 + s)
                d.append((math.hypot(p, q), h01(a, b, 83 + s), p, q))
        d.sort()
        r, h, p, q = d[0]
        t = h * math.tau
        k = _CELL[x, y, s] = .5 * (h - .5) + .95 * (p * math.cos(t) + q * math.sin(t)) + (1 if d[1][0] - r < .1 and h > .35 else 0)
    return k


def foil(d=0, s=0, tape=24):
    """Crinkled thermal blanket, its seams taped."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("foil", d + _crease(x, y, s)))
                if tape and x % tape in (tape - 3, tape - 2):
                    f.set(x, y, T("foil", d + (1.2 if x % tape == tape - 3 else -.9)))
    return Paint(fn)


def tiles(d=0, s=8):
    """White thermal tiles 50 cm square on a straight grid, fine joints, one in
    twenty a replacement. Drawn from the middle out, so a tapered face is even."""
    def fn(f):
        x0 = f.w // 2 - s // 2
        for y in range(f.h):
            for x in range(f.w):
                i, j = (x - x0) % s, y % s
                k = h01((x - x0) // s, y // s, 61)
                v = -.9 if i == 0 or j == s - 1 else (-1 if k > .95 else 0)
                f.set(x, y, T("white", d + .8 + v))
    return Paint(fn)


def panels(w=24, h=14, d=0, m="alu", bolt=True):
    """Bare aluminium shield panels, bolted at the corners."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                i, j = x % w, y % h
                v = d + .8 * (h01(x // w, y // h, 71) - .5)
                if i == 0 or j == 0:
                    v = d - 1.4
                elif i == 1 or j == 1:
                    v += .5
                if bolt and i in (3, w - 3) and j in (3, h - 3):
                    v = d + 1.6
                f.set(x, y, T(m, v))
    return Paint(fn)


def big(s, x, y, k=2, m="ink", d=0):
    """Stencil letters k times the usual size."""
    def fn(f):
        a = Face(4 * len(s), 5, pal=f.pal)
        text(s, 0, 0, m, d)(a)
        X, Y = x if x >= 0 else f.w + x, y if y >= 0 else f.h + y
        for j in range(5 * k):
            for i in range(4 * len(s) * k):
                if a.px[j // k][i // k]:
                    f.set(X + i, Y + j, T(m, d))
    return Paint(fn)


def keel(f):
    """The edge of the deck, the same on hub and bay so they run on: two
    longerons and a panel point every tile; lacing, then a loading drawer."""
    fill("graphite", -.6)(f)
    for x in range(f.w):
        k, bay = x % 32, x // 32 % 4
        for y in range(3, f.h - 3):
            u = (k - 1) / 30 * (f.h - 6)
            if bay in (0, 3):                                        # a drawer inserters can reach: black slot, lit lip
                f.set(x, y, T("ink", 0) if 6 <= k < 26 and y < 9 else T("alu", (1 if y == 9 else -.3) if 5 <= k < 27 else -.7))
                if k in (28, 29) and y == 5:
                    f.set(x, y, ("go", 0, 1))
            elif abs(y - 3 - (u if bay == 1 else f.h - 6 - u)) < 1.1:
                f.set(x, y, T("alu", .4))
            if k < 3 or k > 29:
                f.set(x, y, T("alu", -.4 if k in (0, 31) else .2))
        for y, v in ((0, 1.2), (1, .5), (2, -.6), (f.h - 3, .6), (f.h - 2, 0), (f.h - 1, -.8)):
            f.set(x, y, T("alu", v - (.7 if k in (0, 31) else 0)))


def decking(f):
    """Black tread panels in an aluminium edge."""
    for y in range(f.h):
        for x in range(f.w):
            e = min(x, y, f.w - 1 - x, f.h - 1 - y)
            if e < 5:
                f.set(x, y, T("alu", .3 if e else .9))
            elif x % 32 in (0, 31) or y % 32 in (0, 31) or e == 5:
                f.set(x, y, T("graphite", -.4))
            else:
                f.set(x, y, T("graphite", 1.3 + (.6 if (x + 2 * (y // 2 % 2)) % 4 == 0 and y % 2 == 0 else 0)))


# ---- the berthing ring, a whole face of it -----------------------------------------
def ring_face(lit=("go", 0)):
    """End on: a bright flange, a dark seal with sixteen bolts and four latches,
    a bulkhead, and a square hatch 1.3 m wide with a port in it."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x + .5 - c, y + .5 - c
                r = math.hypot(dx, dy)
                a = (math.atan2(dy, dx) / math.tau * 16 + .5) % 16
                if r > c - 2.6:
                    t = T("stainless", 1 if r > c - 1.4 else .2)
                elif r > c - 7.4:
                    big_, k = int(a) % 4 == 2, abs(a % 1 - .5)
                    t = T("stainless", .8) if big_ and k < .42 and r > c - 6.2 else T("stainless", .5) if k < .13 and c - 6 < r < c - 3.6 else T("graphite", -.5)
                elif r > c - 8.6:
                    t = T("stainless", .6)
                else:
                    t = T("white", -.3 if r > c - 9.8 else .7)
                f.set(x, y, t)
        o = int(c) - 10
        for y in range(20):
            for x in range(20):
                e = min(x, y, 19 - x, 19 - y)
                if e == 0 and (x in (0, 1, 18, 19) and y in (0, 1, 18, 19)):
                    continue
                f.set(o + x, o + y, T("ink", 0) if e == 0 else T("alu", 1.2 if e == 1 else .3 + (.5 if x % 6 == 0 or y % 6 == 0 else 0)))
        for x, y in ((3, 9), (16, 9), (9, 16), (10, 16), (3, 10), (16, 10)):
            f.set(o + x, o + y, T("safety", .6))
        for y in range(6):
            for x in range(6):
                if (x in (0, 5)) + (y in (0, 5)) < 2:
                    f.set(o + 7 + x, o + 5 + y, T("ink", 0) if x in (0, 5) or y in (0, 5) else ("cold", 5 if y < 3 else 4, 1))
        f.set(o + 21, o + 2, (*lit, 1)), f.set(o + 21, o + 3, (*lit, 1))
    return round_cap(Paint(fn), f_r(), 16)


def f_r():
    return RING - .5


# ---- round things lying down -------------------------------------------------------
def module(b, c, r, x0, x1, skin, back=None, n=16, skip=(7, 8, 9)):
    """A lying vessel along x whose two halves are each painted as one sheet:
    rows run from the top facet down to the bottom one, as seen from that side."""
    y, z = c
    h, turns = _facets(r, n)
    w = 2 * h
    memo = {}

    def lay(k, d):
        half = 0 if k <= n // 2 else 1

        def fn(f):
            if half not in memo:
                memo[half] = (back if half and back else skin)(Face(x1 - x0, w * (n // 2 + 1), pal=f.pal))
            s = memo[half]
            for j in range(f.h):
                for i in range(f.w):
                    row = k * w + (w - 1 - j if d == "north" else j)
                    col = f.w - 1 - i if d == "north" else i
                    f.px[j][i] = s.px[row][col] if not half else s.px[n * w + w - 1 - row][f.w - 1 - col]
        return Paint(fn)
    for a in turns:
        for (dy, dz), faces in (((r, h), (("up", 0), ("down", n // 2))), ((h, r), (("south", n // 4), ("north", 3 * n // 4)))):
            q = {}
            for d, k in faces:
                k = (k + round(a / (360 / n))) % n
                if k not in skip:
                    q[d] = lay(k, d)
            if q:
                b.box((x0, y - dy, z - dz), (x1, y + dy, z + dz), None, solid=False, rot=("x", a, (x0, y, z)), **q).facet = "tb"
    _fill(b, (x0, y - r, z - r), (x1, y + r, z + r), "x")


def gores(b, P, Q, r0, r1, paint, inside=None, n=16, skip=(), top=(0, 1, 0)):
    """A tapered shell round the line P to Q, r0 at P to r1 at Q, a flat gore to
    each facet, the first toward `top`. The top of each drawing is its P end."""
    ax = [q - p for p, q in zip(P, Q)]
    H = math.sqrt(sum(v * v for v in ax))
    ax = [v / H for v in ax]
    e2 = _cross(ax, top)
    l = math.sqrt(sum(v * v for v in e2))
    e2 = [v / l for v in e2]
    e1 = _cross(e2, ax)
    L = math.hypot(H, r1 - r0)
    k = math.tan(math.pi / n)
    w, h = math.ceil(2 * max(r0, r1) * k + .4), max(1, round(L + .4))
    rm = (r0 + r1) / 2
    for i in range(n):
        if i in skip:
            continue
        a = math.tau * i / n
        e = [e1[j] * math.cos(a) + e2[j] * math.sin(a) for j in range(3)]
        u = tuple((-ax[j] * H + e[j] * (r0 - r1)) / L for j in range(3))
        t = _cross(u, e)
        l = math.sqrt(sum(v * v for v in t))
        t = tuple(v / l for v in t)
        nn = _cross(t, u)
        C = [(P[j] + Q[j]) / 2 + e[j] * rm - nn[j] * .5 for j in range(3)]

        def cut(q):
            def fn(f):
                q(f)
                for y in range(f.h):
                    half = (rm + (f.h / 2 - y - .5) * (r0 - r1) / L) * k + .55
                    for x in range(f.w):
                        if abs(x + .5 - f.w / 2) > half:
                            f.set(x, y, None)
            return Paint(fn)
        sheet(b, C, t, u, w, h, cut(paint), inside and cut(inside))


def nose(b, c, r0, r1, x0, x1, paint):
    gores(b, (x0, *c), (x1, *c), r0, r1, paint)


# ---- fittings shared by both -------------------------------------------------------
def skirt(f):
    """The last stretch before a ring: a ring of tiles to each course, a joint
    down each gore; then the dark seal and bright flange."""
    k = math.tan(math.pi / 16)
    for y in range(f.h):
        half = (RING + (R - RING) * (y + .5) / f.h) * k
        for x in range(f.w):
            f.set(x, y, T("white", .85 - (1 if x + .5 - f.w / 2 > half - .6 or y % 6 == 2 else 0)))
    for x in range(f.w):
        f.set(x, 0, T("stainless", 1)), f.set(x, 1, T("stainless", 0)), f.set(x, 2, T("ink", 0))


def hips(r0, r1):
    """Flashing over the hips of an eight-sided shoulder, a rail at head and foot."""
    def fn(f):
        c, k = f.w / 2, math.tan(math.pi / 8)
        for y in range(f.h):
            half = (r1 + (r0 - r1) * (y + .5) / f.h) * k
            for x in range(f.w):
                e = half - abs(x + .5 - c)
                if e < 2.2 or y < 2 or y >= f.h - 2:
                    f.set(x, y, T("alu", .9 if e < 1.2 or y in (0, f.h - 1) else .1))
    return Paint(fn)


def dock(m, b, name, c, y0, foot=20):
    """The ring facing up, on a foil skirt: a pod sits on it between four
    guides, which open to take it and close to hold it."""
    x, z = c
    cone(b, c, foot, RING, y0, y0 + 11, foil(.1, 5, 0))
    vcyl(b, c, RING, y0 + 11, y0 + 15, fill("stainless", .2) + hseam(2), ring_face(lit=("amber", 0)), rim=False)
    g = fill("graphite", 1.4) + frame("stainless", .4, 1) + box(3, 2, 4, 1, "safety", .6)
    for i, a in enumerate(range(45, 360, 90)):
        s, c = math.sin(math.radians(a)), math.cos(math.radians(a))
        e, t = (s, 0, c), (c, 0, -s)
        u = tuple(.94 * (0, 1, 0)[k] + .34 * e[k] for k in range(3))
        foot_ = tuple((x, y0 + 12, z)[k] + e[k] * (RING - 1) for k in range(3))
        turn = (lambda v: v) if not isinstance(b, Turn) else b.vec
        p = m.part("%s_guide%d" % (name, i), anim=anim("spin", b.pt(foot_) if isinstance(b, Turn) else foot_, turn(t), "work", scale=16, wave="tri"))
        p = Turn(p, b.k, b.s) if isinstance(b, Turn) else p
        sheet(p, [(x, y0 + 17, z)[k] + e[k] * (RING + .5) for k in range(3)], t, u, 10, 13, g, g)


def radial(b, x, depth):
    """A ring on the north edge at x, its trunk running back into the hull."""
    def trunk(f):
        foil(.2, 7, 0)(f)
        for y in range(f.h):
            for i, v in ((0, 1), (1, .2), (2, -1.2), (3, .8), (4, .5), (5, -.8)):
                f.set(f.w - 1 - i, y, T("stainless" if i < 3 else "alu", v))
    _lying(b, x, depth, Paint(trunk))
    b.box((x - RING, AXIS - RING, 1), (x + RING, AXIS + RING, 2), None, north=ring_face(), solid=False).facet = "lrtb"


def _lying(b, x, depth, paint, n=16, r=RING):
    """Trunk along z from 0 to depth, axis at (x, AXIS)."""
    h, turns = _facets(r, n)

    def strip(d):
        def fn(f):
            a = Face(depth, 2 * h, pal=f.pal)
            paint(a)
            for j in range(f.h):
                for i in range(f.w):
                    # distance from the ring: the paint's right-hand end is the ring
                    q = i if d == "west" else f.w - 1 - i if d == "east" else j
                    f.px[j][i] = a.px[(j if d in ("east", "west") else i) % a.h][depth - 1 - q]
        return Paint(fn)
    for a in turns:
        for dy, dx, fs in ((r, h, ("up", "down")), (h, r, ("east", "west"))):
            b.box((x - dx, AXIS - dy, 0), (x + dx, AXIS + dy, depth), None, solid=False, rot=("z", a, (x, AXIS, 0)), **{d: strip(d) for d in fs}).facet = "lr" if dy == r else "tb"
    _fill(b, (x - r, AXIS - r, 0), (x + r, AXIS + r, depth), "z")


def bollard(b, x, z):
    """A running light at the corner, low enough to walk loads past."""
    b.box((x - 5, DECK, z - 5), (x + 5, DECK + 4, z + 5), fill("alu", .3), up=fill("alu", .7) + bolts(y=1, pitch=7, start=1) + bolts(y=-2, pitch=7, start=1))
    lamp(b, (x - 2, DECK + 4, z - 2), (x + 2, DECK + 7, z + 2), "sodium", 1)


# ---- hub ---------------------------------------------------------------------------
NAMES = ("LOG", "CTL", "HAB", "LAB")


def hull(L, name=None):
    """A hub module's skin. Plain, its outer end is at the left; named, it is the
    outward flank, seen from outside, with its outer end at the right."""
    def fn(f):
        panels(26, 14, .6)(f)
        for x in (24, 74):                                           # ring frames either side of the dock
            for y in range(f.h):
                for i, v in enumerate((-1.6, 1.2, .8, .3, -1.4)):
                    f.set(x + i, y, T("alu", v - (.9 if y % 7 == 3 and i == 2 else 0)))
        at(0, 0, 8, f.h, tiles(0, 7))(f)
        at(130, 0, 8, f.h, tiles(0, 7))(f)
        for x in range(82, 128):                                     # a hand rail for people outside
            if x % 15:
                f.set(x, 33, T("safety", .8)), add(f, x, 34, -1.1)
        if name:
            _mirror(f)
            big(name, 12, 43, 2)(f)
            text("14.2 T", 12, 58, "ink")(f)
    return Paint(fn)


def bottle(f):
    foil(.3, 11, 0)(f)
    for x in (6, 7, 8, 22, 23, 24, 38, 39, 40):
        for y in range(f.h):
            f.set(x, y, T("alu", .9 if x % 2 == 0 else .3))


def radiator(f):
    """Black fin plate with one coolant line snaking over it, a bright header
    along the root and three leaves hinged end to end."""
    fill("graphite", .1)(f)
    for y in range(f.h):
        leaf, j = y // 21, y % 21
        for x in range(f.w):
            if x < 4:
                f.set(x, y, T("alu", (.2, 1.4, .6, -.8)[x]))
            elif j == 0:
                f.set(x, y, T("ink", 0))
            elif x == f.w - 1:
                f.set(x, y, T("graphite", 2))
            elif j in (4, 9, 14, 19) and x < f.w - 4 or (x == 5 and j in (10, 11, 12, 13)) or (x == f.w - 5 and (4 <= j <= 9 or 14 <= j <= 19)):
                f.set(x, y, T("alu", -.2))
            else:
                f.set(x, y, T("graphite", .3 if x % 3 else -.7))


def cupola(f):
    """One flank of the control cupola: a tapered window in a heavy frame, dark
    desks along the sill, a lit ceiling."""
    fill("alu", .9)(f)
    c = f.w / 2
    for y in range(2, f.h - 3):
        half = 4.6 + y * .37
        for x in range(f.w):
            e = abs(x + .5 - c)
            if e < half:
                f.set(x, y, T("ink", 0) if e > half - 1 or y in (2, f.h - 4) else ("cold", 6 if y < 5 else 5 if y < 9 else 4, 1))
        for x in range(int(c) - 7, int(c) + 7):
            if y > 11 and (x // 2) % 3 and f.get(x, y) and len(f.get(x, y)) > 2:
                f.set(x, y, ("cold", 2, 1))


def hub():
    S = 256
    m = Model(HUB, (8, 8), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    b.box((0, 0, 0), (S, DECK, S), Paint(keel), up=Paint(decking))
    for k in range(4):
        q = Turn(b, k, S)
        # module: lies along the north edge, its outer end on the west one
        module(q, (AXIS, 64), R, 14, 152, hull(138), hull(138, "%s-%d" % (NAMES[k], k + 1)))
        nose(q, (AXIS, 64), RING, R, 0, 14, Paint(skirt))
        q.box((1, AXIS - RING, 64 - RING), (2, AXIS + RING, 64 + RING), None, west=ring_face(), solid=False).facet = "lrtb"
        radial(q, 64, 39)
        dock(m, q, "dock%d" % k, (64, 64), 80)
        for x in (30, 92):                                           # cradles
            q.box((x, DECK, 38), (x + 7, 30, 90), fill("alu", -.4), only=("east", "west", "north", "south"))
        bollard(q, 10, 10)
        q.box((22, DECK, 5), (36, DECK + 15, 23), fill("white", .1) + frame("alu", .4, 1), north=fill("white", .1) + frame("alu", .4, 1) + recess(3, 4, 8, 4) + box(5, 9, 4, 1, "safety", .6),
              up=fill("white", .1) + frame("alu", .4, 1) + box(3, 8, 8, 2, "alu", 1))
        pipe(q, [(149, DECK + 13, 14), (149, 50, 14), (149, 50, 34)], 3, "alu", .4)
        # nitrogen bottles in their straps
        module(q, (DECK + 13, 14), 12, 100, 146, Paint(bottle), n=8, skip=(3, 4, 5))
        for x, d in ((99, "west"), (146, "east")):
            q.box((x, DECK + 1, 2), (x + 1, DECK + 25, 26), None, solid=False, **{d: round_cap(foil(.5, 11, 0), 12, 8)}).facet = "lrtb"
        q.box((90, DECK, 26), (97, 74, 27), ladder("safety", -.2), only=("north", "south"), solid=False)
        # truss arm from the core to the edge
        lat = Paint(lambda f: [f.set(x, y, T("alu", .8 if y in (0, f.h - 2) else .2) if y < 2 or y > f.h - 3 or x % 18 < 2 or abs((x % 18) - (y if x // 18 % 2 else f.h - y)) < 1.2 else None) for y in range(f.h) for x in range(f.w)] and None)
        cap = _quarter(lat, "up")
        q.box((120, 100, 6), (136, 116, 82), None, east=lat, west=lat, up=cap, down=cap, north=fill("alu", .4) + frame("alu", 1, 2), solid=False)
        q.box((125, 105, 7), (131, 111, 82), foil(-.6, 0, 0), only=("east", "west", "up", "down"))
        lamp(q, (126, 116, 8), (130, 119, 12), "red", 0)
        for s in (-1, 1):
            x = 128 + 10 * s
            piv = (x, 114, 40)
            w = m.part("radiator_%s%d" % ("ab"[s > 0], k), anim=anim("spin", q.pt(piv), q.vec("z"), "work", scale=6 * s, wave="tri"))
            face = Paint(radiator) if s > 0 else Paint(lambda f: (radiator(f), _mirror(f), None)[-1])
            lo, hi = ((x, 113, 8), (x + 34, 115, 72)) if s > 0 else ((x - 34, 113, 8), (x, 115, 72))
            Turn(w, k, S).box(lo, hi, fill("alu", .4), up=face, down=face, rot=("z", 32 * s, piv))
    # high-gain dish on the core's shoulder, following a relay
    b.box((95, 122, 95), (100, 148, 100), fill("alu", .3) + hseam(8), up=fill("alu", .8))
    d = m.part("dish", anim=anim("spin", (97, 148, 97), (0, 1, 0), "work", scale=35, wave="tri"))
    d.box((95, 148, 95), (100, 153, 100), fill("graphite", 1))
    ax = (.58, .57, -.58)
    P, Q, F = ([v + k * a for v, a in zip((97, 153, 97), ax)] for k in (0, 5, 13))
    gores(d, P, Q, 3, 12, fill("alu", -.2) + hseam(6), fill("alu", 1.2) + hseam(6), n=12)
    bar(d, P, F, fill("graphite", 1.5), 2)
    # core: the node the four are berthed to
    C = (128, 128)
    side = Paint(lambda f: (tiles(0, 8)(f), at(0, 0, f.w, 5, fill("alu", .8) + hseam(4) + bolts(y=1, pitch=5))(f), at(0, 22, f.w, 14, foil(.2, 9))(f), None)[-1])
    vcyl(b, C, 48, 62, 124, side, n=8)
    cone(b, C, 48, 31, 124, 134, tiles(.35, 8) + hips(48, 31), n=8)
    vcyl(b, C, 31, 134, 138, fill("graphite", .6), n=8)
    cone(b, C, 31, 17, 138, 151, Paint(cupola), n=8)
    b.box((111, 151, 111), (145, 152, 145), None, up=round_cap(fill("alu", .9) + frame("alu", .5, 2) + Paint(lambda f: [f.set(x, y, ("cold", 6 if (x + y) % 11 < 3 else 5, 1)) for y in range(f.h) for x in range(f.w) if math.hypot(x + .5 - 17, y + .5 - 17) < 11] and None), 17, 8), solid=False).facet = "lrtb"
    return m


def _mirror(f):
    for row in f.px:
        row.reverse()


# ---- cargo bay ---------------------------------------------------------------------
def drum(f):
    """Unrolled, 44 px to a face, south in the middle: shield panels on the
    axes, where the rings are, and a two-leaf cargo door on each diagonal."""
    panels(22, 16, .6)(f)
    for i in range(1, 8, 2):
        at(44 * i, 0, 44, f.h, cargo_door(i // 2 + 1))(f)
    for x in range(f.w):
        for y, v in ((0, 1.4), (1, .8), (2, .3), (3, -1.5)):
            f.set(x, y, T("alu", v - (.8 if x % 6 == 2 and y == 1 else 0)))
        if x % 44 in (0, 43):
            for y in range(4, f.h):
                f.set(x, y, T("alu", .9 if x % 44 else .1))


def cargo_door(n):
    """Two leaves 1 m wide and 2.8 m high on lift-off hinges, bar locked."""
    def fn(f):
        tiles(0, 8)(f)
        X, Y, W, H = 5, 15, 34, f.h - 15
        f.rect(X - 1, Y - 1, W + 2, H + 1, T("ink", 0))
        for q in (0, 1):
            x0 = X + q * 18
            for y in range(Y, Y + H):
                for x in range(x0, x0 + 16):
                    i, j = x - x0, y - Y
                    v = 1.3 if j == 0 or i == 0 else -.6 if i == 15 or j == H - 1 else .9 - (1.1 if j % 11 == 10 else 0) + (.6 if j % 11 == 0 else 0)
                    f.set(x, y, T("alu", v))
            b = x0 + (12 if q == 0 else 3)                           # lock rod, cams, handle
            for y in range(Y + 1, Y + H - 1):
                f.set(b, y, T("stainless", 1.6)), f.set(b + 1, y, T("graphite", 0))
            for y in (Y + 3, Y + H - 5):
                f.rect(b - 1, y, 4, 2, T("graphite", .4))
            f.rect(b - 1, Y + 26, 4, 6, T("safety", .6))
            for y in (Y + 5, Y + 22, Y + H - 8):
                f.rect(x0 + (0 if q == 0 else 15), y, 1, 4, T("graphite", 0))
        big("C%d" % n, X + 19 + 5, Y + 11, 1)(f)
        light(X + 24, 8, 10, 2, "cold", 6)(f)
        text("CARGO", X, 7, "ink")(f)
    return Paint(fn)


def roof(i):
    """The shoulder: white tiles on the axes, a body radiator on each diagonal."""
    def fn(f):
        if i % 2 == 0:
            tiles(.25, 8)(f)
            text("BAY 40 T", f.w // 2 - 15, f.h - 10, "ink")(f)
        else:
            fill("graphite", .1)(f)
            for y in range(f.h):
                for x in range(f.w):
                    if y % 5 == 2:
                        f.set(x, y, T("alu", -.3))
                    elif x % 3 == 0:
                        add(f, x, y, -.8)
    return Paint(fn) + hips(53, 24)


def bay():
    S = 128
    m = Model(BAY, (4, 4), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    b.box((0, 0, 0), (S, DECK, S), Paint(keel), up=Paint(decking))
    vcyl(b, (64, 64), 53, DECK, 78, Paint(drum), n=8)
    cone(b, (64, 64), 53, 24, 78, 88, roof, n=8)
    dock(m, b, "dock", (64, 64), 86, 21)
    for k in range(4):
        q = Turn(b, k, S)
        radial(q, 64, 14)
        bollard(q, 10, 10)
    return m


def models():
    return [hub(), bay()]

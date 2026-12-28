"""The hill: a steeple-cab freight locomotive, a tower between two long falling
snouts, the same coming and going; and an open wagon cut from the same section.

Three rules make the shape. The snouts fall along the driver's line of sight,
so that he can see the coupling at either end. Every end, nose face, windscreen
and wagon end alike, leans back one in three. Nothing but the cab rises above
the wagon's rim. Both vehicles face north."""
import math
from kit import Model, anim
from kit.paint import Paint, at, flip
from painters import (T, add, bars, bolts, box, chequer, door, fan, fill, frame, h01, hazard, hseam, light, louvre, noise, pocket, recess, run, shade,
                      slots, smudge, text, vseam)
from shapes import _cross, _dot, ladder_at, lug, slope

BASE, DECK, RIM = 23, 32, 57                                     # underframe, its deck, and a wagon's rim
RAKE, LEAN = 1 / 3, 1 / 13                                       # how far an end leans back, and a side leans in
RAIL, AX = (18, 43), 19
RED = lambda d=0: fill("railred", d)                             # noqa: E731
DK = lambda d=0: fill("char", d)                                 # noqa: E731


# ---- planes at any angle -------------------------------------------------------------
def sub(p, q):
    return tuple(a - b for a, b in zip(p, q))


def mad(p, v, k):
    return tuple(a + b * k for a, b in zip(p, v))


def unit(v):
    l = math.sqrt(_dot(v, v))
    return tuple(a / l for a in v)


def block(b, C, t, u, dims, solid=False, **paints):
    """A box of whole-pixel size centred on C, its own x along t, y along u and
    south along t x u. Placed on the grid so that one turn brings it home."""
    n = _cross(t, u)
    R = [[t[k], u[k], n[k]] for k in range(3)]
    ang = math.acos(max(-1, min(1, (R[0][0] + R[1][1] + R[2][2] - 1) / 2)))
    if ang < 1e-3:
        ax = (0, 1, 0)
    elif ang > math.pi - 1e-3:
        d = [math.sqrt(max(0, (R[k][k] + 1) / 2)) for k in range(3)]
        m = d.index(max(d))
        ax = tuple(d[k] if k == m else (R[m][k] + R[k][m]) / 4 / d[m] for k in range(3))
    else:
        s = 2 * math.sin(ang)
        ax = (R[2][1] - R[1][2]) / s, (R[0][2] - R[2][0]) / s, (R[1][0] - R[0][1]) / s
    best = None
    for dx in range(-3, 4):
        for dy in range(-3, 4):
            for dz in range(-3, 4):
                lo = tuple(round(C[k] - dims[k] / 2) + v for k, v in enumerate((dx, dy, dz)))
                e = tuple(C[k] - lo[k] - dims[k] / 2 for k in range(3))
                q = _dot(e, e) if ang < 1e-3 else abs(_dot(e, ax)) + .002 * math.sqrt(_dot(e, e))
                if best is None or q < best[0]:
                    best = q, lo, e
    _, lo, e = best
    rot = None
    if ang >= 1e-3:
        al = _dot(e, ax)
        e = [e[k] - al * ax[k] for k in range(3)]
        q, f = _cross(ax, e), 1 / (2 * math.tan(ang / 2)) if ang < math.pi - 1e-3 else 0
        rot = ax, round(math.degrees(ang), 5), tuple(round(lo[k] + dims[k] / 2 + e[k] / 2 + q[k] * f, 4) for k in range(3))
    x = b.box(lo, tuple(lo[k] + dims[k] for k in range(3)), None, solid=solid, rot=rot, **paints)
    x.facet, x.plain = "lrtb", True
    return x


def plate(b, pts, paint, up=(0, 1, 0), along=None, grow=.5, thick=1, proud=0, heart=(32, 36, 96), inward=False, edges=None):
    """A flat panel with corners pts, facing away from `heart`. Its texture stands
    `up`, or runs `along` an edge. Slanting edges are cut in the texture: lay an
    `edge` over them. `edges` paints the sides of a thick one."""
    pts = list(pts)
    n = unit(_cross(sub(pts[1], pts[0]), sub(pts[2], pts[1])))
    if (_dot(n, sub(pts[0], heart)) < 0) != inward:
        pts, n = pts[::-1], tuple(-c for c in n)
    if along:
        t = unit(sub(along, tuple(c * _dot(along, n) for c in n)))
        u = _cross(n, t)
        if u[1] < 0:
            t, u = tuple(-c for c in t), tuple(-c for c in u)
    else:
        u = unit(sub(up, tuple(c * _dot(up, n) for c in n)))
        t = _cross(u, n)
    P = [(_dot(p, t), _dot(p, u)) for p in pts]
    x0, x1, y0, y1 = min(p[0] for p in P), max(p[0] for p in P), min(p[1] for p in P), max(p[1] for p in P)
    w, h = max(1, round(x1 - x0)), max(1, round(y1 - y0))
    cx, cy, d = (x0 + x1) / 2, (y0 + y1) / 2, _dot(pts[0], n)
    C = tuple(t[k] * cx + u[k] * cy + n[k] * (d + proud - thick / 2) for k in range(3))
    loop = list(zip(P, P[1:] + P[:1]))

    def cut(f):
        paint(f)
        for j in range(f.h):
            for i in range(f.w):
                x, y = cx + i + .5 - f.w / 2, cy + f.h / 2 - j - .5
                for (ax, ay), (bx, by) in loop:
                    ex, ey = bx - ax, by - ay
                    if (ex * (y - ay) - ey * (x - ax)) / math.hypot(ex, ey) < -grow:
                        f.set(i, j, None)
                        break
    more = dict(up=edges, down=edges) if edges else {}
    return block(b, C, t, u, (w, h, thick), south=Paint(cut), **more)


def edge(b, p, q, n, paint, w=3, d=3, proud=1, ends=1, cap=None):
    """A square bar laid along a crease from p to q; n is the way it faces."""
    v = unit(sub(q, p))
    n = unit(sub(n, tuple(c * _dot(n, v) for c in v)))
    t = _cross(v, n)
    L = round(math.dist(p, q) + 2 * ends)
    C = mad(tuple((a + c) / 2 for a, c in zip(p, q)), n, proud - d / 2)
    return block(b, C, t, v, (w, L, d), south=paint, east=paint, west=paint, **(dict(up=cap, down=cap) if cap else {}))


def rot180(paint):
    def fn(f):
        paint(f)
        f.px = [r[::-1] for r in f.px[::-1]]
    return Paint(fn)


class End:
    """One end of a vehicle, drawn as the front. The back is the same, turned half
    round: `mid` is the middle of its length."""
    SWAP = {"north": "south", "south": "north", "east": "west", "west": "east"}

    def __init__(self, b, back, mid):
        self.b, self.back, self.mid = b, back, mid

    def on(self, part):
        return End(part, self.back, self.mid)

    def at(self, p):
        return (64 - p[0], p[1], 2 * self.mid - p[2]) if self.back else tuple(p)

    def vec(self, v):
        return (-v[0], v[1], -v[2]) if self.back else tuple(v)

    def box(self, lo, hi, paint, **kw):
        if self.back:
            a, c = self.at(lo), self.at(hi)
            lo, hi = (c[0], a[1], c[2]), (a[0], c[1], a[2])
            kw = {self.SWAP.get(k, k): (rot180(v) if k == "up" and v else v) for k, v in kw.items()}
            if "only" in kw:
                kw["only"] = [self.SWAP.get(k, k) for k in kw["only"]]
        return self.b.box(lo, hi, paint, **kw)

    def plate(self, pts, paint, up=(0, 1, 0), along=None, **kw):
        return plate(self.b, [self.at(p) for p in pts], paint, self.vec(up), along and self.vec(along), heart=(32, 36, self.mid), **kw)

    def edge(self, p, q, n, paint, **kw):
        return edge(self.b, self.at(p), self.at(q), self.vec(n), paint, **kw)

    def block(self, C, t, u, dims, **kw):
        return block(self.b, self.at(C), self.vec(t), self.vec(u), dims, **kw)


# ---- what both vehicles share ---------------------------------------------------------
def wheel(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            spoke = 3.2 < r < c - 2.4 and int(math.degrees(math.atan2(y + .5 - c, x + .5 - c)) // 30) % 3 == 0
            f.set(x, y, None if r > c + .1 else T("steel", 1.2) if r > c - 1.5 else T("iron", -1.6) if spoke else T("steel", .8) if r < 1.6 else T("iron", .3 if r > c - 2.4 else -.2))


def truck(m, b, z, name, axles):
    """Wheels inside a deep plate frame: a box on each axle end, coil springs between."""
    for i, q in enumerate(axles):
        a = m.part("%s%d" % (name, i), anim=anim("spin", (32, AX, q), (1, 0, 0), "travel", scale=-360))
        for x in RAIL:
            a.box((x, AX - 8, q - 8), (x + 3, AX + 8, q + 8), None, east=Paint(wheel), west=Paint(wheel), solid=False).facet = "lrtb"
        a.box((21, AX - 2, q - 2), (43, AX + 2, q + 2), fill("steel", -1.6), only=("north", "south"))
    z0, z1 = axles[0] - 8, axles[-1] + 8
    for x0, x1, d in ((8, 12, "west"), (52, 56, "east")):
        b.box((x0, 19, z0), (x1, 24, z1), DK(.4), **{d: DK(.4) + shade(0, 0, 99, 1, .8) + bolts(y=2, pitch=6, start=3)}, down=DK(-1))
        for q in axles:
            jb = fill("iron", .7) + box(2, 3, 4, 3, "steel", .3) + bolts(y=0, pitch=5, start=1)
            b.box((x0 - 2, 14, q - 4), (x1 + 2, 23, q + 4), fill("iron", .2), only=(d, "north", "south", "down"), **{d: jb})
        for p, q in zip(axles, axles[1:]):
            c = (p + q) // 2
            b.box((x0 - 1, 15, c - 3), (x1 + 1, 21, c + 3), DK(-.6), only=(d, "north", "south", "down"), **{d: DK(-.4) + slots((1.2, -1.4))})


def coupling(e, num, plough=False):
    """The end of the underframe: a deep beam and a knuckle coupling that meets the next
    vehicle's half way; under it an engine carries a plough, a wagon its air hoses."""
    face = DK(.2) + shade(0, 0, 60, 1, .9) + shade(0, 8, 60, 1, -.8) + hazard(1, 2, 8, 6, 3) + hazard(-2, 2, 8, 6, 3) + bolts(y=2, pitch=4, start=13) + text(num, 12, 4) + box(38, 5, 6, 1, "steel", .4)
    e.box((4, BASE, -8), (60, DECK, -7), None, only=("north",), north=face, solid=False)
    e.box((28, 24, -12), (36, 30, -8), fill("iron", -.4), only=("east", "west", "up", "down"))
    e.box((26, 22, -16), (38, 32, -11), fill("iron", .5), north=fill("iron", .3) + box(5, 1, 3, 8, "ink", 0) + box(1, 1, 3, 8, "steel", .3), up=fill("iron", .9) + box(8, 1, 2, 2, "steel", .8))
    if not plough:
        for x in (21, 41):
            e.box((x, 17, -10), (x + 2, 24, -8), fill("rubber", 1.3), only=("north", "east", "west", "down"))
        return
    blade = DK(.3) + shade(0, 0, 60, 1, .8) + bolts(y=2, pitch=6) + box(0, -1, 60, 2, "steel", .1) + smudge(14, 11, 16, 6, -.9) + run(7, 3, 6) + run(20, 3, 5)
    for s in (1, -1):
        v = [(32 + s * x, y, z) for x, y, z in ((0, BASE, -9), (27, BASE, -3), (27, 12, -7), (0, 12, -13))]
        e.plate(v, blade), e.plate(v, DK(-1.4), inward=True, proud=1)


def underframe(b, z0, z1, marks):
    """One straight channel from coupling to coupling. It is the line that runs down a whole train."""
    s = DK(.1) + shade(0, 0, 220, 1, 1.1) + shade(0, 1, 220, 1, -1) + shade(0, 7, 220, 1, .5) + shade(0, 8, 220, 1, -.7) + marks
    b.box((4, BASE, z0), (60, DECK, z1), DK(.1), east=s, west=s, up=DK(.5) + chequer(), down=DK(-1.2))


# ---- the locomotive ----------------------------------------------------------------------
ROOF, ZR = 86, 80                                                # the top of the cab's plates, and of its windscreen
NY, CY, ZN = 45, 61, 1.                                         # a snout's height at the nose and at the cab; the nose face's top edge
A0, A1, CH = 11, 15, 8                                           # half width of a snout's top at either end; its shoulder


def cabz(y):
    return ZR - (ROOF - y) * RAKE


def cabx(y):
    return 27.3 - (y - DECK) * LEAN


def nosez(y):
    return ZN - (NY - y) * RAKE


SLOPE = ((A1 - A0) / (cabz(CY) - ZN), (CY - NY) / (cabz(CY) - ZN), 1)          # the way every long line of a snout runs


def to_nose(p):
    """Slide a point along the snout until it lies on the raked nose face."""
    return mad(p, SLOPE, (nosez(p[1]) - p[2]) / (1 - SLOPE[1] * RAKE))


def glaze(x, y, w, h, wiper=False):
    """A pane in a rubber seal: dark inside, sky along its top, one raking reflection."""
    def fn(f):
        f.rect(x - 1, y - 1, w + 2, h + 2, T("rubber", -.6))
        for j in range(h):
            for i in range(w):
                r = i + j
                f.set(x + i, y + j, ("glass", 1 + (j < 3) + (j < 1) + (1 if w * .45 < r < w * .45 + 4 else 0)))
        for i in range(w):
            add(f, x + i, y + h + 1, .8)
        if wiper:
            f.rect(x + w // 2, y + h - 7, 1, 7, T("ink", 0))
    return Paint(fn)


def loco():
    m = Model("locomotive", (2, 6), "none", res=32, contact=0, overhang=True, pose={"work": .3})
    b = m.part("body")
    marks = pocket(97, y=3, w=14, h=4) + bolts(y=4, pitch=11, start=8) + vseam(72, 135)
    underframe(b, -8, 200, marks)
    truck(m, b, 33, "axle_a", (12, 33, 54)), truck(m, b, 159, "axle_b", (138, 159, 180))
    # fuel tank between the trucks, its ends raked like everything else
    for s in (1, -1):
        X = lambda z, y: (32 + s * 25, y, z)                      # noqa: E731, B023
        t = DK(.2) + hseam(3) + vseam(20, 40) + text("DIESEL", 33, 4) + box(5, 3, 4, 5, "steel", .1) + run(6, 8, 5, "oil")
        plate(b, [X(66, BASE), X(126, BASE), X(121, 12), X(71, 12)], t, heart=(32, 18, 96))
    for z, y in ((66, 71), (126, 121)):
        plate(b, [(7, BASE, z), (57, BASE, z), (57, 12, y), (7, 12, y)], DK(-.2), heart=(32, 18, 96))
    b.box((7, 12, 71), (57, 23, 121), None, down=DK(-1.2))
    for back in (0, 1):
        end(m, b, End(b, back, 96), back)
    # roof: a pale cap that keeps the sun off, its number read from above
    c0, c1 = ZR - 3, 195 - ZR
    b.box((7, ROOF, c0), (57, ROOF + 2, c1), DK(.4), down=DK(-1.4))
    num = Paint(lambda f: big("07", f.w // 2 - 7, f.h // 2 - 5)(f))
    b.box((10, ROOF + 2, c0 + 3), (54, ROOF + 4, c1 - 3), fill("cream", -.1), up=fill("cream", 0) + vseam(11, 32) + bolts(y=1, pitch=6) + bolts(y=-3, pitch=6) + num)
    for x in (15, 47):                                           # horns over the leading screen
        b.box((x, ROOF + 4, c0 + 4), (x + 2, ROOF + 6, c0 + 11), DK(.6), north=fill("steel", .8))
    return m


def big(s, x, y):
    """The number at twice size, for the roof."""
    from painters import _G

    def fn(f):
        X = x
        for c in s:
            for j, r in enumerate(_G[c]):
                for i, q in enumerate(r):
                    if q == "#":
                        f.rect(X + i * 2, y + j * 2, 2, 2, T("ink", 0))
            X += 8
    return Paint(fn)


def end(m, b, e, back):
    """A snout, its nose, and that end of the cab."""
    coupling(e, "07", True)
    zc = 78
    T0 = (A0, NY, ZN)
    S0 = to_nose((A0 + CH, NY - CH, ZN))
    T1, S1 = mad(T0, SLOPE, zc - ZN), mad(S0, SLOPE, zc - S0[2])
    nf = _cross(sub(S1, S0), (1 / 8, -1, 0))                      # the flank leans in one in eight
    nf = nf if nf[0] > 0 else tuple(-c for c in nf)
    foot = lambda z: (S0[0] + (nf[1] * (S0[1] - 31) + nf[2] * (S0[2] - z)) / nf[0], 31, z)      # noqa: E731
    D0, D1 = foot(nosez(31)), foot(zc)
    W = lambda p, s: (32 + s * p[0], p[1], p[2])                 # noqa: E731
    # flanks: x counts from the nose
    skin = RED(-.2) + vseam(27, 50) + shade(0, -6, 90, 3, -.3) + shade(0, -4, 90, 4, -.7)
    skin = skin + (louvre(53, 18, 14, 9) + box(47, 19, 2, 3, "ink", 0) + box(24, 22, 2, 3, "ink", 0) if not back else recess(30, 18, 38, 9, "char", -1) + louvre(30, 18, 38, 9))
    for s in (1, -1):
        e.plate([W(p, s) for p in (S0, S1, D1, D0)], flip(skin) if s > 0 else skin, grow=.7)
        eave = (.75, -.75, 0)                                    # the shoulder plate laps over the flank and hides its cut edge
        strip = RED(.05) + shade(0, 0, 99, 1, .3) + shade(0, -2, 99, 1, .4)
        e.plate([W(p, s) for p in (mad(T0, SLOPE, 1.2), T1, mad(S1, eave, 1), mad(mad(S0, SLOPE, 1.2), eave, 1))], strip, along=(s * SLOPE[0], SLOPE[1], 1), thick=2, proud=.6, edges=RED(-.4))
        e.edge(W(S0, s), W(T0, s), (s, 1, -.7), RED(.35), w=2, d=2, proud=.8, ends=.2), e.edge(W(D0, s), W(S0, s), (s, 0, -.8), RED(.25), w=2, d=2, proud=.8, ends=.2)
    e.edge(W(T0, 1), W(T0, -1), (0, 1, -1), RED(.45), w=2, d=2, proud=.3, ends=0)
    face = RED(0) + shade(0, -3, 60, 3, -.5)
    e.plate([W(p, 1) for p in (T0, S0, D0)] + [W(p, -1) for p in (D0, S0, T0)], face)
    # one lamp bar across the nose, the same dark band as the windscreen above it; lit at the leading end
    lit = light(2, 1, 4, 4, "sodium", 1) + light(7, 1, 4, 4, "sodium", 1) if not back else box(2, 1, 4, 4, "glass", 0) + light(7, 1, 4, 4, "red", 0)
    bar = DK(-.7) + shade(0, 0, 40, 1, 1) + slots((0,)) + at(12, 1, 8, 4, DK(-1.4) + slots((.9, -1))) + lit + flip(lit)
    e.box((16, 33, -6), (48, 39, 2), DK(-.2), only=("north", "east", "west", "up"), north=bar, up=DK(.2))
    top = box(1, 1, 4, 3, "glass", 1) + box(7, 1, 4, 3, "glass", 1) if back else light(1, 1, 4, 3, "sodium", 1) + light(7, 1, 4, 3, "sodium", 1)
    e.box((26, ROOF - 5, ZR - 5), (38, ROOF, ZR), DK(-.2), only=("north", "east", "west", "down"), north=DK(-.6) + top)
    # snout top: lids that lift off between the shoulders
    n = unit(_cross((0, SLOPE[1], 1), (1, 0, 0)))
    n = n if n[1] > 0 else tuple(-c for c in n)
    u = unit((0, -SLOPE[1], -1))                                 # texture stands up toward the nose
    e.plate([W(T0, 1), W(T1, 1), W(T1, -1), W(T0, -1)], DK(-.7), up=(0, 0, -1))
    mid = lambda k, h=0.: mad((32, T0[1] + SLOPE[1] * k, ZN + k), n, h)          # noqa: E731
    lid = DK(.25) + frame("char", .55, 1) + bolts(x=1, pitch=6) + bolts(x=-2, pitch=6)
    if not back:
        air = lid + at(4, 5, 12, 20, DK(-1.6) + slots((1.1, -.6, -1.2)))
        exh = lid + hseam(14) + smudge(11, 28, 12, 12, -1.4) + box(9, 5, 4, 2, "ink", 0) + box(9, 19, 4, 2, "ink", 0)
        for k, w, q in ((18.5, 20, air), (49.5, 22, exh)):
            e.block(mid(k, .1), (1, 0, 0), u, (w, 31, 2), south=q, east=DK(-.2), west=DK(-.2), up=DK(-.2), down=DK(-.2))
        # the exhaust stands in the angle under the screen, where it breaks neither the slope nor the view
        pipe = fill("iron", -.2) + shade(0, 0, 30, 1, .8) + smudge(8, 1, 12, 5, -1)
        e.box((24, 56, 65), (40, 64, 72), pipe, only=("north", "east", "west", "up"), up=fill("iron", .3) + box(2, 1, 5, 3, "ink", 0) + box(9, 1, 5, 3, "ink", 0))
    else:
        for i, (k, w, r) in enumerate(((18.5, 20, 9), (49.5, 22, 10))):
            ring = lid + disc(r - 1, -1.9) + ring_(r - 1, r + .2, "steel", -.4)
            e.block(mid(k, .1), (1, 0, 0), u, (w, 31, 2), south=ring, east=DK(-.2), west=DK(-.2), up=DK(-.2), down=DK(-.2))
            f = m.part("fan%d" % i, anim=anim("spin", tuple(round(c, 3) for c in e.at(mid(k, 1.3))), tuple(round(c, 5) for c in e.vec(n)), "work", scale=400))
            e.on(f).block(mid(k, 1.3), (1, 0, 0), u, (2 * r - 4, 2 * r - 4, 1), south=fan("steel", -1.4, 6))
    # cab: two leaning ends, two leaning sides, four posts
    c = lambda y, s: (32 + s * cabx(y), y, cabz(y))              # noqa: E731
    scr = RED(0) + box(0, 6, 60, 17, "char", -1) + glaze(9, 8, 17, 13, True) + glaze(30, 8, 17, 13, True) + run(12, 24, 7) + run(44, 24, 6)
    e.plate([c(ROOF, 1), c(ROOF, -1), c(DECK, -1), c(DECK, 1)], scr)
    z0, z1 = cabz(DECK), cabz(ROOF)

    def side(f):
        """Door on the left, window on the right, under one dark band."""
        o = f.w // 2
        (RED(0) + box(0, 6, 80, 17, "char", -1) + shade(0, -4, 80, 4, -.4))(f)
        (door(o - 16, 4, 15, 49, handle=False) + glaze(o - 14, 8, 11, 13) + glaze(o + 3, 8, 13, 13) + box(o - 3, 29, 2, 4, "ink", 0) + box(o - 18, 27, 1, 25, "steel", .5)
         + text("07", o + 6, 30) + text("118T", o + 4, 44) + run(o + 15, 24, 9))(f)
    e.plate([(32 + cabx(DECK), DECK, z0), (32 + cabx(DECK), DECK, 192 - z0), (32 + cabx(ROOF), ROOF, 192 - z1), (32 + cabx(ROOF), ROOF, z1)], Paint(side))
    for s in (1, -1):
        e.edge(c(DECK, s), c(ROOF, s), (s, 0, -1), RED(.35), w=3, d=3, ends=0)
    # steps under the cab door and at the deck's corner, where the shunter rides, with a rail to hold
    e.box((60, 12, 97), (61, 32, 111), Paint(steps), only=("east", "west"), solid=False)
    for x in (60, 3):
        e.box((x, 12, -6), (x + 1, BASE, 5), Paint(steps), only=("east", "west"), solid=False)
        e.box((x - 1 if x > 30 else x + 1, DECK, -7), (x if x > 30 else x + 2, DECK + 12, 5), Paint(hoop), only=("east", "west"), solid=False)


def steps(f):
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("steel", .3) if x in (0, f.w - 1) else T("steel", 0 if y % 7 == 5 else -1.2) if y % 7 in (5, 6) else None)


def hoop(f):
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("steel", -.3 if y == 0 else -1.2) if y == 0 or x in (0, f.w - 1) else None)


def disc(r, d):
    return Paint(lambda f: [f.set(x, y, T("char", d)) for y in range(f.h) for x in range(f.w) if math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) < r] and None)


def ring_(r0, r1, mat, d):
    return Paint(lambda f: [f.set(x, y, T(mat, d)) for y in range(f.h) for x in range(f.w) if r0 <= math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) < r1] and None)


# ---- the wagon -----------------------------------------------------------------------------
def wagon():
    m = Model("cargo-wagon", (2, 5), "none", res=32, contact=0, overhang=True, pose={"progress": .8})
    b = m.part("body")
    underframe(b, -8, 168, pocket(81, y=3, w=14, h=4) + bolts(y=4, pitch=11, start=8))
    truck(m, b, 30, "axle_a", (18, 42)), truck(m, b, 130, "axle_b", (118, 142))
    b.box((12, 14, 62), (52, BASE, 98), DK(0), east=DK(.1) + frame("char", .5, 1) + bolts(y=3, pitch=6), west=DK(.1) + frame("char", .5, 1) + bolts(y=3, pitch=6))
    X = lambda y, k=0.: 27 - k - (y - DECK) * LEAN               # noqa: E731
    Z = lambda y, k=0.: -3 + k + (y - DECK) * RAKE               # noqa: E731
    top = RIM - 1
    posts = (18, 43, 68, 92, 117, 142)

    def sheeted(f):
        """Side plates between the posts: dished a little, dirty at the foot."""
        o = f.w // 2 - 80                                        # where the footprint's edge falls
        (RED(-.25) + bolts(y=3, pitch=6) + shade(0, -4, 200, 4, -.8) + shade(0, -9, 200, 5, -.4))(f)
        for z in posts:
            for j in range(f.h):
                for i, v in ((-3, -.3), (-4, -.5), (4, -.9), (5, -.6), (6, -.3)):
                    add(f, o + z + i, j, v)
        (smudge(o + 55, 27, 30, 9, -.8) + smudge(o + 130, 27, 24, 8, -.8) + run(o + 31, 4, 14) + run(o + 128, 4, 18) + run(o + 84, 4, 9)
         + text("W12", o + 49, 8) + text("80T", o + 49, 15) + box(o + 100, 8, 10, 7, "ink", 0) + box(o + 101, 9, 8, 1, "stencil", -.6) + box(o + 101, 11, 6, 1, "stencil", -.6) + box(o + 101, 13, 7, 1, "stencil", -.6))(f)
    sd = Paint(sheeted)
    en = RED(-.15) + bolts(y=3, pitch=6) + shade(0, -4, 200, 4, -.8) + shade(0, -9, 200, 5, -.4) + text("W12", 23, 11)
    ins = DK(-.6) + smudge(80, 22, 90, 16, -.8) + vseam(28, 56, 84, 112, 140)
    post = RED(.35) + bolts(y=2, pitch=9, start=1) + bolts(y=-3, pitch=9, start=1)
    for back in (0, 1):
        e = End(b, back, 80)
        coupling(e, "12")
        e.plate([(32 + X(DECK), DECK, Z(DECK)), (32 + X(DECK), DECK, 160 - Z(DECK)), (32 + X(top), top, 160 - Z(top)), (32 + X(top), top, Z(top))], sd)
        e.plate([(32 + X(DECK, 3), DECK, Z(DECK, 3)), (32 + X(DECK, 3), DECK, 160 - Z(DECK, 3)), (32 + X(top, 3), top, 160 - Z(top, 3)), (32 + X(top, 3), top, Z(top, 3))], ins, inward=True)
        c = lambda y, s, k=0.: (32 + s * X(y, k), y, Z(y, k))    # noqa: E731
        e.plate([c(top, 1), c(top, -1), c(DECK, -1), c(DECK, 1)], en)
        e.plate([c(top, 1, 3), c(top, -1, 3), c(DECK, -1, 3), c(DECK, 1, 3)], ins, inward=True)
        for s in (1, -1):
            e.edge(c(DECK, s), c(top, s), (s, 0, -1), RED(.35), w=3, d=3, ends=0)
        for x in (20, 44):                                       # end posts
            e.edge((x, DECK, Z(DECK)), (x, top, Z(top)), (0, 0, -1), post, w=4, d=3, proud=3, ends=0)
        for z in posts:                                          # side posts
            e.edge((32 + X(DECK), DECK, z), (32 + X(top), top, z), (1, 0, 0), post, w=4, d=3, proud=3, ends=0)
        x1 = round(32 + X(top) + 4)
        e.box((x1 - 6, top - 3, 2), (x1, RIM + 1, 158), RED(.2), up=RED(-.35) + bolts(x=2, pitch=8), west=RED(-.8), down=RED(-1))
        e.box((64 - x1, top - 3, 2), (x1, RIM + 1, 8), RED(.2), up=RED(-.35) + bolts(y=2, pitch=8), south=RED(-.8), down=RED(-1))
        ladder_at(b, *[(p if not back else q) for p, q in (((60, 13, 146), (3, 13, 6)), ((61, 55, 154), (4, 55, 14)))], "steel", 0)
    b.box((8, 33, 0), (56, 34, 160), None, up=DK(-1) + vseam() + hseam(40, 80, 120), solid=False)
    for z in (52, 104):
        b.box((10, 52, z), (54, 56, z + 4), DK(.3), only=("up", "north", "south", "down"), up=DK(.6))
    # the load, a separate part that rises as the wagon fills
    ld = m.part("load", anim=anim("slide", (0, 0, 0), (0, 1, 0), "progress", scale=20, offset=-20))

    def ore(f):
        for y in range(f.h):
            for x in range(f.w):
                k = noise(x, y, 3.2, 9)                          # lumps, rust-stained here and there
                f.set(x, y, T("rust" if noise(x, y, 7, 6) > .62 and h01(x // 2, y // 2, 6) > .3 else "stone", 3.2 * (k - .5) - .5 + (.9 if h01(x // 2, y // 2, 4) > .86 else 0)))
    slope(ld, (9, 3), (55, 157), 48, 9, (15, 20), Paint(ore))
    ld.box((23, 56, 22), (41, 57, 138), None, up=Paint(ore), solid=False)
    return m


def models():
    return [loco(), wagon()]

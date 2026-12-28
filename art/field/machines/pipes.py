"""The pipe, and what is made to its size: centre 12 above the ground, bore radius 10,
clamps radius 12. Other modules draw connections with `clamp`, `facet` and `round_disc`."""
import math
from kit import anim, Model
from kit.paint import Face, Paint
from painters import _G, add, bolts, box, fill, frame, grate, h01, hazard, hseam, noise, planks, pocket, run, smudge, T, text, vseam
from shapes import _cross, _dot, cone, handrail, hcyl, ladder_at, lug, ring_, round_cap, sheet, skid, vcyl


# ==== pipe ==== from fp-pipe-c/pipe.py
# Quick-coupled field pipeline: spiral-welded lengths, grooved clamp couplings,
# cast long-sweep fittings, on notched cribbing and steel stands.
#
# The pipe is a true sixteen-sided barrel (r 10, facets of exactly 4 px); the
# clamps have twelve sides. What faces the ground is left out.

CX, CY, R, RC, W = 16, 12, 10, 12, 3        # centre, height, pipe and clamp radii, half a clamp's width
IN = W - 1                                  # pipes run a pixel into their clamps
CODES = {"north": 1, "east": 2, "south": 4, "west": 8}
LOW = 4                                     # nothing is drawn below this height but feet
UNDER = 6                                   # facets each way from the top: 135 degrees


def _x(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def facet(p, C, lat, phi, r, w, L, tone, half=None):
    """One flat of a barrel. C: its axis point, lat: the horizontal across the
    axis, phi from the top toward lat. `tone(a, s)`: a along the axis from C,
    s round the barrel from the top, in px."""
    s, c = math.sin(phi), math.cos(phi)
    n = (lat[0] * s, c, lat[2] * s)
    k = -1 if phi > 1e-6 else 1
    u = tuple(k * v for v in (lat[0] * c, -s, lat[2] * c))
    t = _x(u, n)
    ax = _x(lat, (0, 1, 0))                 # which way along the axis counts up
    way = 1 if sum(i * j for i, j in zip(t, ax)) > 0 else -1

    def fn(f):
        for j in range(f.h):
            v = f.h / 2 - j - .5            # up the sheet
            for i in range(f.w):
                a = i + .5 - f.w / 2
                if half and abs(a) > half(s * r + k * v * c) + .55:
                    continue
                f.set(i, j, T(*tone(way * a, phi * r + k * v)))
    x = sheet(p, [C[q] + n[q] * (r - .5) for q in range(3)], t, u, L, w, Paint(fn))
    x.clean = True                          # its wear is drawn here, along the pipe, not scattered by the finish
    return x


def barrel(p, axis, a0, a1, tone, r=R, n=16, w=4, under=UNDER, skip=(), start=None):
    """Facets of a straight pipe. `start(k)` may shorten facet k at a0 (a branch
    leaving a run). `tone(a, s)` has a in the tile's own pixels."""
    lat = (1, 0, 0) if axis == "z" else (0, 0, 1)
    d = 1 if _x(lat, (0, 1, 0))[2 if axis == "z" else 0] > 0 else -1
    for k in range(-under, under + 1):
        if k in skip:
            continue
        b0, b1 = (a0, a1) if not start else start(k)
        m = (b0 + b1) / 2
        C = (CX, CY, m) if axis == "z" else (m, CY, CX)
        facet(p, C, lat, 2 * math.pi * k / n, r, w, b1 - b0, lambda a, s, m=m: tone(m + d * a, s))
    for i in range(1, 4):                   # unseen solid, so that neighbours are shaded by it
        e = (3, 5, 8)[i - 1]
        h = int(math.sqrt((r - 1) ** 2 - e * e))
        lo, hi = ((CX - e, CY - h, a0), (CX + e, CY + h, a1)) if axis == "z" else ((a0, CY - h, CX - e), (a1, CY + h, CX + e))
        p.box(lo, hi, None)


# ---- surfaces ------------------------------------------------------------------------
def letters(s, a, y):
    """Stencil on the upper flank, right way up from either side: a set of (along, round)."""
    return {(a + 4 * q + i, y + j) for q, c in enumerate(s) for j, r in enumerate(_G[c]) for i, v in enumerate(r) if v == "#"}


def welded(mark, seed, band=True, flip=False):
    """Spiral-welded pipe: one turn of the seam to a tile, a stencilled length
    number on each flank, the fluid band, scrapes and mud low down."""
    ink = letters(mark, 0, 0)

    def tone(a, s):
        turn = (s - 2 * a + 12) % 64
        i, j = int(math.floor(a)), int(math.floor(s))
        d = .35 + .5 * (noise(a, s * 4, 9, seed) - .5) - .5 * (h01(j, i // 9, seed) > .9)
        if turn < 2:
            d += 1.0                        # the bead
        elif turn < 4:
            d -= 1.1
        if band and 6 <= a < 9:
            return "green", 1.1 - .05 * max(0, abs(s) - 12)
        x = i - 15 if (s < 0) != flip else 25 - i
        if (x, int(math.floor(abs(s))) - 9) in ink:
            return "stencil", .1 + .8 * h01(x, j, 5)
        low = abs(s) - 15
        if low > 0:
            q = noise(a, s, 4, seed)
            if q + low * .05 > 1.02:
                return "dirt", .6 * q
            if h01(j, i // 7, seed) > .86:
                return "steel", 1.0         # scraped bright, along the pipe
            d -= .09 * low
        return "alu", d
    return tone


def cast(seed, part=True):
    """A cast fitting: dark skin, a parting line at mid height, mud below."""
    def tone(a, s):
        d = .5 + .45 * (noise(a, s, 5, seed) - .5) - .6 * (h01(int(math.floor(a)), int(math.floor(s)), seed) > .95)
        if part and 15 <= abs(s) < 16:
            d += .9
        if abs(s) > 18 and noise(a, s, 4, seed + 3) + (abs(s) - 18) * .05 > .95:
            return "dirt", .2
        return "steel", d - 1.3
    return tone


def ground(axis, a, lo=1, hi=31):
    return ((lo, 0, a - 4), (hi, 5, a + 4)) if axis == "z" else ((a - 4, 0, lo), (a + 4, 5, hi))


def crib(p, axis, a):
    """A notched timber the pipe lies in."""
    lo, hi = ground(axis, a)
    p.box(lo, hi, planks(0, "h", 3), up=planks(.6, "v" if axis == "x" else "h", 4))


def stand(p, lo, hi, rot=None):
    p.box(lo, hi, fill("char", .3) + bolts(y=1, pitch=5), up=fill("char", .8) + bolts(y=1, pitch=5), rot=rot)


# ---- the clamp -----------------------------------------------------------------------
def clamp(p, axis, a0, a1, faces, lugs=(4, 3), cx=CX):
    """A clamp's ring over a0 to a1 with two bolted lugs on a slanting split.
    `faces`: +1 or -1, the open ends to close. `cx`: the pipe's centre line, across it."""
    lat = (1, 0, 0) if axis == "z" else (0, 0, 1)
    m, L = (a0 + a1) / 2, a1 - a0
    C = (cx, CY, m) if axis == "z" else (m, CY, cx)
    for k in range(-4, 5):
        facet(p, C, lat, math.pi * k / 6, RC, 7, L, lambda a, s: ("char", 1.1))
    names = ("north", "south") if axis == "z" else ("west", "east")
    for sg in faces:
        a = a1 - 2 if sg > 0 else a0 + 1    # a pixel inside the ring's lip
        lo, hi = ((cx - RC, LOW, a), (cx + RC, CY + RC, a + 1)) if axis == "z" else ((a, LOW, cx - RC), (a + 1, CY + RC, cx + RC))
        nm = names[sg > 0]
        edge = a1 == 32 if sg > 0 else a0 == 0
        if edge:                            # the mouth: gasket and a dark bore
            pt = round_cap(fill("char", .6) + round_disc(10, "rubber", 0) + round_disc(8.6, "ink", 0), RC + .25, 12)
        else:
            pt = ring_(round_cap(fill("char", .8), RC + .25, 12), R - 2)
        p.box(lo, hi, None, solid=False, **{nm: upper(pt)}).facet = "lrtb"
    for sg, n in ((1, lugs[0]), (-1, lugs[1])):
        clamp_lug(p, axis, a0, a1, sg, n, faces, cx)


def upper(paint):
    """A disc painted whole, cut off level where the clamp's plates stop."""
    def fn(f):
        f.px = paint(Face(2 * RC, 2 * RC, pal=f.pal)).px[:f.h]
    return Paint(fn)


def round_disc(r, m, d):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                if math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) < r:
                    f.set(x, y, T(m, d))
    return Paint(fn)


def clamp_lug(p, axis, a0, a1, sg, n, faces, cx):
    """The bolt pad: high on the east or south, low on the other side."""
    r0, r1 = RC - 1, RC + (2 if sg > 0 else 1)
    def side(f):
        fill("char", 1.4)(f)
    def top(f):
        fill("char", 1.8)(f)                # a dark split between the halves, a bright bolt across it
        for y in range(f.h):
            for x in range(f.w):
                q = x if f.w == 6 else y
                if q in (2, 3):
                    f.set(x, y, T("ink", 0))
        i, j = (1, f.h // 2) if f.w == 6 else (f.w // 2, 1)
        for q in range(1, 5):
            f.set(*((q, j) if f.w == 6 else (i, q)), T("steel", 1.4))
    lo, hi = ((cx - 3, CY + r0, a0), (cx + 3, CY + r1, a1)) if axis == "z" else ((a0, CY + r0, cx - 3), (a1, CY + r1, cx + 3))
    ang = 50 if sg > 0 else -130
    # about z, east tips toward up, so the pad's own top goes west for a positive angle
    rot = ("z", -ang, (cx, CY, 0)) if axis == "z" else ("x", ang, (0, CY, cx))
    flank = ("west", "east") if axis == "z" else ("north", "south")
    ends = ("north", "south") if axis == "z" else ("west", "east")
    inner = [ends[f > 0] for f in faces if not (a1 == 32 if f > 0 else a0 == 0)]
    keep = ["up", *inner, *flank] if n == 4 else [*inner[:n - 2], flank[1]]
    p.box(lo, hi, Paint(side), up=Paint(top), only=keep, solid=False, rot=rot).facet = "lrtb"


# ---- the shapes ----------------------------------------------------------------------
def end(p, side):
    """The open end of a line: a length that stops at a clamped blanking cap."""
    axis = "z" if side in ("north", "south") else "x"
    low = side in ("north", "west")
    a0, a1 = (IN, 21) if low else (11, 32 - IN)
    barrel(p, axis, a0, a1, welded("", 5, band=False))
    c0, c1 = (20, 26) if low else (6, 12)
    clamp(p, axis, c0, c1, (-1 if low else 1,))
    blank(p, axis, c1 if low else c0, low)
    crib(p, axis, 11 if low else 21)


def blank(p, axis, a, up):
    nm = {("z", True): "south", ("z", False): "north", ("x", True): "east", ("x", False): "west"}[axis, up]
    c = a - 2 if up else a + 1
    lo, hi = ((CX - RC, LOW, c), (CX + RC, 2 * RC, c + 1)) if axis == "z" else ((c, LOW, CX - RC), (c + 1, 2 * RC, CX + RC))
    pt = fill("char", 1) + round_disc(9.6, "char", -1.6) + round_disc(8.5, "alu", -.9) + round_disc(5.6, "alu", -.2) + round_disc(2.3, "char", .4) + round_disc(1.2, "steel", 1)
    p.box(lo, hi, None, solid=False, **{nm: upper(round_cap(pt, RC + .25, 12))}).facet = "lrtb"


def elbow(p, sx, sz, segs=4):
    """Long-sweep cast elbow about the tile corner between its two mouths."""
    bx, bz = (32 - W if sx > 0 else W), (W if sz < 0 else 32 - W)
    step = math.pi / 2 / segs
    rad = (16 - W) * math.cos(step / 2)
    tone = cast(8)
    for i in range(segs):
        th = (i + .5) * step
        out = (-sx * math.cos(th), 0, -sz * math.sin(th))
        C = (bx + out[0] * rad, CY, bz + out[2] * rad)
        for k in range(1 - UNDER, UNDER + 1):
            phi = math.pi * k / 8
            half = lambda l: (rad + l) * math.tan(step / 2)        # noqa: E731
            top = half(R * math.sin(phi) + 2 * abs(math.cos(phi)))
            facet(p, C, out, phi, R, 4, max(1, math.ceil(2 * top + .6)), lambda a, s, i=i: tone(a + 9 * i, s), half)
    for a, b in ((4, 9), (6, 7)):           # solid for shading
        x0, z0 = 16 + sx * 3, 16 + sz * 3
        p.box((x0 - a, CY - b, z0 - a), (x0 + a, CY + b, z0 + a), None)
    x, z = round(bx - sx * rad * .74), round(bz - sz * rad * .74)
    stand(p, (x - 12, 0, z - 5), (x + 12, 4, z + 5), rot=("y", 45 if sx * sz > 0 else -45, (x, 0, z)))


def branch(p, side, tone):
    """A branch leaving a run of its own bore: each facet starts at the mitre."""
    axis = "z" if side in ("north", "south") else "x"
    low = side in ("north", "west")

    def start(k):
        ph = math.pi * abs(k) / 8
        off = max(0, R * math.sin(ph) - 2 * abs(math.cos(ph))) if k else 2
        o = int(off)
        return (IN, 16 - o) if low else (16 + o, 32 - IN)
    barrel(p, axis, 16, 16, tone, start=start)


def pipe():
    m = Model("pipe", (1, 1), "pipe", res=32, contact=0)
    for axis, codes, mark, seed in (("z", [5], "L14", 1), ("x", [10], "L27", 2)):
        p = m.part("run_" + axis, shapes=codes)
        barrel(p, axis, IN, 32 - IN, welded(mark, seed, flip=axis == "x"))
        crib(p, axis, 16)
    for side, c in CODES.items():
        end(m.part("end_" + side, shapes=[c]), side)
    for c, sx, sz in ((3, 1, -1), (6, 1, 1), (12, -1, 1), (9, -1, -1)):
        elbow(m.part("elbow_%d" % c, shapes=[c]), sx, sz)
    for c, axis, side in ((7, "z", "east"), (13, "z", "west"), (11, "x", "north"), (14, "x", "south")):
        p = m.part("tee_%d" % c, shapes=[c])
        barrel(p, axis, IN, 32 - IN, cast(3))
        branch(p, side, cast(4))
        stand(p, (6, 0, 6), (26, 4, 26))
    p = m.part("cross", shapes=[15])
    barrel(p, "z", IN, 32 - IN, cast(3), under=4)
    barrel(p, "x", IN, 32 - IN, cast(4), under=4, skip=(0,))
    for a, b in ((IN, 14), (18, 32 - IN)):
        facet(p, ((a + b) / 2, CY, CX), (0, 0, 1), 0, R, 4, b - a, cast(5))
    stand(p, (5, 0, 5), (27, 4, 27))
    p = m.part("spool", shapes=[0])         # one length on its own, blanked at both ends
    barrel(p, "z", 7, 25, welded("", 5, band=False))
    crib(p, "z", 16)
    for a, up in ((3, False), (23, True)):
        clamp(p, "z", a, a + 6, (-1 if up else 1,))
        blank(p, "z", a + 6 if up else a, up)

    def arm(p, side, lugs=(4, 3)):
        low = side in ("north", "west")
        clamp(p, "z" if side in ("north", "south") else "x", *((0, W) if low else (32 - W, 32)), (1, -1), lugs)

    for side, c in CODES.items():
        arm(m.part("arm_" + side, shapes=[q for q in range(15) if q & c]), side)
        arm(m.part("cross_" + side, shapes=[15]), side, (4, 2))
    return m


# ==== storage-tank ==== from bw-field/utility.py
# Pole, substation, chest, pipe, tank and beacon.


def staves():
    """Bolted staves: a double flange down every joint, two rows of bolts."""
    def fn(f):
        for x in range(0, f.w, 18):
            for y in range(4, 46):
                add(f, x, y, -1.3), add(f, x + 1, y, .7), add(f, x + 2, y, .3)
                if y % 4 == 0:
                    add(f, x + 1, y, .9), add(f, x + 2, y + 1, -1)
        for y in (3, 17, 31, 45):
            for x in range(2, f.w, 4):
                add(f, x, y + 2, 1.1)
    return Paint(fn)


def tank():
    m = Model("storage-tank", (3, 3), "none", res=32, contact=0, pose={"progress": .6})
    b = m.part("body")
    skid(b, (1, 1), (95, 95), 0, 4, "char", up=fill("char", 0) + grate() + frame("alu", -.6, 4), ns=pocket(24, -35, y=1, h=2, c="alu"), ew=pocket(24, -35, y=1, h=2, c="alu"))
    # shell unrolled: 16 sheets of 18, south at 144
    sh = (fill("alu", -.6) + hseam(3, 17, 31, 45) + staves()
          + box(0, 46, 300, 14, "char", 0) + box(0, 0, 300, 2, "char", .5) + bolts(y=57, pitch=7) + text("T1", 167, 21) + sum_([run(x, y, n, w=1 + x % 2) for x, y, n in ((155, 4, 24), (170, 18, 20), (199, 4, 30), (212, 32, 13), (186, 32, 13), (130, 4, 22), (20, 4, 24), (70, 18, 25), (261, 4, 20))]))
    vcyl(b, (48, 48), 44, 4, 64, sh, fill("alu", -.4) + smudge(48, 48, 40, 40, .3))
    vcyl(b, (48, 48), 35, 64, 67, fill("alu", -.7), fill("alu", -.2) + sum_([vseam(17, 35, 53)]) + hseam(22, 46) + bolts(x=15, pitch=5) + bolts(x=51, pitch=5))
    for x, z in ((20, 48), (75, 48), (48, 20)):
        lug(b, x, 67, z, "z", "char", 1.4, 8)
    vcyl(b, (48, 48), 15, 67, 70, fill("char", .3) + bolts(y=1, pitch=4), fill("char", .6) + bolts(y=5, pitch=5, start=8))
    vcyl(b, (48, 48), 4, 70, 76, fill("char", .4), fill("char", .6), n=8)
    b.box((70, 67, 50), (80, 71, 60), fill("char", .4), up=fill("char", .6) + box(4, 2, 2, 6, "steel", 0))
    handrail(b, (30, 64, 88), (66, 81, 89))
    ladder_at(b, (36, 4, 93), (45, 80, 94))
    for y in (24, 50):
        b.box((37, y, 91), (38, y + 1, 93), fill("char")), b.box((43, y, 91), (44, y + 1, 93), fill("char"))
    gauge = fill("stencil", 0) + Paint(lambda f: [f.rect(1, y, 5 if y % 10 == 2 else 3, 1, T("ink")) for y in range(2, f.h, 5)] and None)
    b.box((54, 10, 92), (60, 58, 94), fill("char", 0), south=gauge)
    for c, ax, lo, hi, a in (((12, 16), "z", (8, 4, 0), (24, 20, 2), (2, 18)), ((12, 80), "z", (72, 4, 94), (88, 20, 96), (78, 94)),
                             ((12, 16), "x", (0, 4, 8), (2, 20, 24), (2, 18)), ((12, 80), "x", (94, 4, 72), (96, 20, 88), (78, 94))):
        hcyl(b, ax, c, 6, *a, lambda q: ("steel", -.8), n=8)
        b.box(lo, hi, fill("steel", -.8) + bolts(y=1, pitch=6, d=1.5) + bolts(y=-3, pitch=6, d=1.5))
    g = m.part("gauge", anim=anim("slide", (0, 0, 0), (0, 1, 0), "progress", scale=40))
    g.box((52, 11, 94), (62, 14, 95), fill("orange", 1))
    return m


def sum_(ps):
    out = ps[0]
    for p in ps[1:]:
        out = out + p
    return out


# ==== offshore-pump ==== from fp-offshore-pump-c/volute.py
# Offshore pump C: a dewatering set. One big volute casing on a skid, its bell
# mouthed suction trunk plunging into the lake, its valve on the shore flange.
# North is the water end.

YC, ZC = 22, 8                                         # the pump shaft
OX, OY = 16, 12                                        # centre line of Field Plant's pipes
CX0, CX1 = 11, 25                                      # the casing's two cheeks
TY, TZ = 25, -21                                       # suction trunk: height of its top, middle of its drop
X_ = (1, 0, 0)


# ---- shapes ------------------------------------------------------------------------
def tube(b, a, c, r, surf, n=12, sides=None, planes=None, clean=False):
    """An n-sided tube from a to c in the plane across x, or along x. `surf(k, s, q, X)`
    gives a texel: side k (0 on top), s px from a, q px off that side's middle."""
    d = [j - i for i, j in zip(a, c)]
    L = math.sqrt(_dot(d, d))
    u = tuple(v / L for v in d)
    sd = X_ if abs(u[0]) < .5 else (0, 0, 1)
    v = _cross(u, sd)
    half = r * math.tan(math.pi / n)
    w = max(1, math.ceil(2 * half - .15))
    for k in sides or range(n):
        th = math.tau * k / n + 2e-4 * (k - n / 2)
        e = tuple(v[j] * math.cos(th) + sd[j] * math.sin(th) for j in range(3))
        t = _cross(u, e)
        spot = lambda x, s, e=e, t=t: tuple(a[j] + e[j] * r + t[j] * x + u[j] * s for j in range(3))     # noqa: E731
        lo, hi = 0, L
        if planes:
            ends = [[_dot([o - z for o, z in zip(o_, spot(x, 0))], m) / _dot(u, m) for x in (-half, half)] for o_, m in planes]
            lo, hi = min(ends[0]), max(ends[1])
        h, mid = max(1, math.ceil(hi - lo - .02)), (lo + hi) / 2

        def paint(f, k=k, spot=spot, h=h, mid=mid):
            for j in range(f.h):
                for i in range(f.w):
                    x, s = i + .5 - f.w / 2, mid + h / 2 - j - .5
                    X = spot(x, s)
                    if planes and any(g * _dot([p - o for p, o in zip(X, o_)], m) > .55 for g, (o_, m) in zip((-1, 1), planes)):
                        continue
                    f.set(i, j, T(*surf(k, s, x, X)))
        c_ = spot(0, mid)
        sheet(b, [c_[j] - e[j] * .5 for j in range(3)], t, u, w, h, Paint(paint)).clean = clean


def disc(b, axis, c, r, paint, sign, n=12):
    """A flat round face. It lies a pixel inside its rim (at c), which hides the steps in its edge."""
    a = "xz".index(axis) * 2
    c = tuple(v - sign * (i == a) for i, v in enumerate(c))
    lo, hi = [round(v - r) for v in c], [round(v + r) for v in c]
    lo[a], hi[a] = (c[a] - 1, c[a]) if sign > 0 else (c[a], c[a] + 1)
    name = {("x", 1): "east", ("x", -1): "west", ("z", 1): "south", ("z", -1): "north"}[axis, sign]
    b.box(lo, hi, None, solid=False, **{name: round_cap(paint, r + .1, n)}).facet = "lrtb"


def rad(deg):
    """The snail: tight at the tongue (0, south), widest at the bottom (270)."""
    return 12.5 + 7.5 * deg / 270

SPIRAL = [(ZC + rad(a) * math.cos(math.radians(a)), YC + rad(a) * math.sin(math.radians(a))) for a in [22.5 * i for i in range(13)]]
OUT_Z = 21                                             # where the throat meets the valve
POLY = SPIRAL + [(OUT_Z, 2), (OUT_Z, YC)]


def inside(z, y, grow=.2):
    """In the casing's outline, a little generous: its edge hides behind the rim."""
    hit, near = False, 9
    for (a, b), (c, d) in zip(POLY, POLY[1:] + POLY[:1]):
        if (b > y) != (d > y) and z < (c - a) * (y - b) / (d - b) + a:
            hit = not hit
        t = max(0, min(1, ((z - a) * (c - a) + (y - b) * (d - b)) / max(1e-9, (c - a) ** 2 + (d - b) ** 2)))
        near = min(near, math.hypot(z - a - t * (c - a), y - b - t * (d - b)))
    return hit or near < grow


# ---- surfaces ----------------------------------------------------------------------
Z0, Z1, Y0, Y1 = -11, 21, 2, 38
COVER = 9


def cheek(east):
    """The casing's side: the water passage swelling round the cover, shaded as
    a rounded cast channel, with a split flange down its outside."""
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                z, y = (Z1 - i - .5) if east else (Z0 + i + .5), Y1 - j - .5
                if not inside(z, y):
                    continue
                dz, dy = z - ZC, y - YC
                q, a = math.hypot(dz, dy), math.degrees(math.atan2(dy, dz)) % 360
                R = rad(a) if a <= 270 else 99
                throat = dz > 0 and y < YC and a > 270
                if throat:
                    t = (YC - y) / 20                           # the outlet runs on level to the valve
                    q = COVER + 1.5 if q < COVER + 1.5 else q
                else:
                    t = (q - COVER) / max(1, R - COVER)
                k = 1.4 - 4.2 * abs(t - .42) ** 1.3 + (.5 if dy > 6 else -.4 if dy < -8 else 0)
                if q < COVER + 1.1:
                    k = -2.2                                    # the shadow round the cover
                if R - q < 1.5 and not throat:
                    k = 1.7                                     # the casting's outer lip
                elif R - q < 2.8 and not throat or throat and y < Y0 + 4:
                    k = -1.5                                    # and the groove inside it
                if throat and z > OUT_Z - 2:
                    k = 1.2
                f.set(i, j, T("water", k))
    return Paint(fn)


def back(f):
    """West cheek: bolted stuffing-box cover, the shaft going in."""
    cheek(False)(f)
    for j in range(f.h):
        for i in range(f.w):
            q = math.hypot(Z0 + i + .5 - ZC, Y1 - j - .5 - YC)
            if q < 9.5 and f.get(i, j):
                f.set(i, j, T("char", 1.2 if q > 8.5 else -1.5 if q < 5 else .3))


def drop(f):
    """The bolted cover, stencilled with the mark for water."""
    c = f.w / 2
    for j in range(f.h):
        for i in range(f.w):
            x, y = i + .5 - c, j + .5 - c
            q = math.hypot(x, y)
            f.set(i, j, T("water", 1 if q > c - 1.4 else -1.3 if c - 3.6 < q < c - 2.6 else .1))
    for k in range(12):
        a = math.tau * (k + .5) / 12
        i, j = int(c + (c - 1.9) * math.cos(a)), int(c + (c - 1.9) * math.sin(a))
        f.set(i, j, T("steel", 1.6))
    rows = (1, 1, 2, 2, 3, 4, 4, 4, 4, 3, 2)
    for j, w in enumerate(rows):
        for i in range(-w, w):
            wave = i == 2 and 5 <= j <= 7 or j == 8 and 0 <= i <= 1         # the glint cut out of the stencil
            if not wave:
                f.set(int(c) + i, int(c) - 5 + j, T("stencil", .9 - .8 * (h01(i, j, 5) > .8)))


def rim(f):
    """The casing's edge: cast paint, a bolted split flange down the middle."""
    for j in range(f.h):
        for i in range(f.w):
            m = abs(i + .5 - f.w / 2)
            k = 1.2 if m < 1 else -1.4 if m < 2 else .9 if m > f.w / 2 - 1 else .1
            f.set(i, j, T("water", k))
    for i in (f.w // 2 - 4, f.w // 2 + 3):
        f.set(i, f.h // 2, T("steel", 1.4))
        add(f, i, f.h // 2 + 1, -1)


def flange_rim(m="steel", d=-.3):
    return lambda k, s, x, X: (m, d + (.8 if s < 1 else 0)) if not 1 <= s < 2 else ("char", -1.6)


def galv(k, s, x, X):
    return "galv", .35 + .9 * (noise(k * 6 + x + 40, s, 6, 3) - .5)


def trunk_skin(total, s0):
    """Galvanised trunk; a stencilled arrow along its back says which way the water goes."""
    def fn(k, s, x, X):
        S = s0 + s
        if abs(s - .5) < .6 and s0 > 0:
            return "galv", -1.6                         # the lobster-back welds
        return galv(k, S, x, X)
    return fn


def slats(k, s, x, X):
    """Trash screen: flat bars on hoops, the dark behind them; weed below."""
    if s < 1.5 or 5 <= s < 6:
        return "galv", 1.2
    if int(x + 40) % 2:
        return "ink", 0
    return ("galv", .4) if X[1] > -1 else ("char", .6)


def bore(f):
    c = f.w / 2
    fill("steel", -.7)(f)
    for j in range(f.h):
        for i in range(f.w):
            q = math.hypot(i + .5 - c, j + .5 - c)
            if q < 8:
                f.set(i, j, T("ink"))
            elif q < 9:
                add(f, i, j, 1.2)
    for k in range(12):
        a = math.tau * (k + .5) / 12
        f.set(int(c + 10.3 * math.cos(a)), int(c + 10.3 * math.sin(a)), T("steel", 1.6))


def handwheel(f):
    c = f.w / 2
    for j in range(f.h):
        for i in range(f.w):
            x, y = i + .5 - c, j + .5 - c
            q = math.hypot(x, y)
            on = c - 2 < q < c + .2 or q < 1.6 or (q < c and min(abs(x), abs(y)) < 1)
            f.set(i, j, ("valve", 2 if q > c - 1.2 or q < 1.6 else 1) if on else None)


# ---- the machine -------------------------------------------------------------------
def pump():
    m = Model("offshore-pump", (1, 1), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    # skid, reaching out over the bank on two short piles
    skid(b, (-2, -9), (30, 28), 0, 5, "char", up=fill("char", .2) + grate() + hazard(0, 0, 32, 3),
         ns=hazard(0, 1, 32, 3), ew=pocket(6, -15, y=1, h=3, w=9, c="water"))
    for x in (-1, 25):
        b.box((x, -5, -8), (x + 4, 0, -4), fill("char", .4), only=("north", "east", "west") if x > 0 else ("north", "west"))
    # casing
    for (z0, y0), (z1, y1) in list(zip(SPIRAL, SPIRAL[1:]))[:10]:
        L = math.hypot(z1 - z0, y1 - y0)
        u = (0, (y1 - y0) / L, (z1 - z0) / L)
        e = (0, -u[2], u[1])
        sheet(b, ((CX0 + CX1) / 2, (y0 + y1) / 2 - e[1] * .5, (z0 + z1) / 2 - e[2] * .5), X_, u, CX1 - CX0, math.ceil(L), Paint(rim))
    b.box((CX1 - 2, Y0, Z0), (CX1 - 1, Y1, Z1), None, east=cheek(True), solid=False).facet = "lrtb"
    b.box((CX0 + 1, Y0, Z0), (CX0 + 2, Y1, Z1), None, west=Paint(back), solid=False).facet = "lrtb"
    b.box((CX0 + 2, 3, -3), (CX1 - 2, 34, 16), None)                                                    # unseen: shades what stands by it
    tube(b, (CX1 - 1, YC, ZC), (CX1 + 3, YC, ZC), COVER, lambda k, s, x, X: ("water", .9 if s > 3 else -.3), 12)
    disc(b, "x", (CX1 + 3, YC, ZC), COVER, Paint(drop), 1)
    lug(b, 17, 36, 5, "x")
    # suction: nozzle, elbow, drop, bell, trash screen
    R = -12 - TZ
    n, O = 3, (OX, TY - R, TZ + R)
    pt = [(OX, O[1] + R * math.sin(math.pi / 2 * i / n), O[2] - R * math.cos(math.pi / 2 * i / n)) for i in range(n + 1)]
    tn = [(0, math.cos(math.pi / 2 * i / n), math.sin(math.pi / 2 * i / n)) for i in range(n + 1)]
    for i in range(n):
        tube(b, pt[i], pt[i + 1], 8, trunk_skin(0, 5 * i), 12, planes=((pt[i], tn[i]), (pt[i + 1], tn[i + 1])))
    tube(b, (OX, TY, -12), (OX, TY, -8), 10, flange_rim("water", .3), 12)
    disc(b, "z", (OX, TY, -12), 10, fill("water", .5) + bolts(y=1, pitch=3), -1), disc(b, "z", (OX, TY, -8), 10, fill("water", 0), 1)
    tube(b, (OX, TY, -8), (OX, TY, 0), 8, lambda k, s, x, X: ("water", .2), 12, sides=range(-3, 4))
    tube(b, (OX, 13, TZ), (OX, O[1], TZ), 8, galv, 12)
    cone(b, (OX, TZ), 12, 8, 5, 13, fill("water", .3) + bolts(y=1, pitch=3) + box(0, -2, 9, 2, "water", 1.3), n=12)
    tube(b, (OX, -5, TZ), (OX, 5, TZ), 13, lambda k, s, x, X: slats(k, 10 - s, x, X), 12)
    b.box((OX - 13, 3, TZ - 13), (OX + 13, 4, TZ + 13), None, up=ring_(round_cap(fill("safety", .4), 12.6, 12), 10, 12), solid=False).facet = "lrtb"
    # discharge: gate valve between two flanges, on the pipes' own centre line
    up = range(-4, 5)
    for z0 in (21, 29):
        tube(b, (OX, OY, z0), (OX, OY, z0 + 3), 12, flange_rim(), 12, sides=up)
    disc(b, "z", (OX, OY, 24), 12, fill("steel", -.6), 1)
    disc(b, "z", (OX, OY, 29), 12, fill("steel", -.8), -1), disc(b, "z", (OX, OY, 32), 12, Paint(bore), 1)
    tube(b, (OX, OY, 24), (OX, OY, 29), 10, lambda k, s, x, X: ("water", .2), 12, sides=range(-3, 4))
    b.box((10, 20, 23), (22, 31, 30), fill("water", 0) + bolts(y=1, pitch=4), south=fill("water", 0) + text("2T", 3, 1), up=fill("steel", 0) + bolts(y=1, pitch=3) + bolts(y=-3, pitch=3))
    b.box((15, 31, 24), (17, 36, 26), fill("steel", .8), only=("north", "south", "east", "west"))
    b.box((9, 36, 18), (23, 37, 32), None, up=Paint(handwheel), down=Paint(handwheel), solid=False)
    # motor on its stool
    b.box((-2, 5, 2), (7, 17, 14), fill("char", .2) + box(2, 6, 5, 6, "ink"), only=("west", "north", "south"))
    tube(b, (-4, YC, ZC), (6, YC, ZC), 8, lambda k, s, x, X: ("galv", .8 if int(s) % 2 else -1.6) if 2 < s < 9 else ("char", 1), 12, sides=range(2, 11))
    disc(b, "x", (-4, YC, ZC), 8, Paint(lambda f: [f.set(i, j, T("char", 1.4) if math.hypot(i + .5 - 8, j + .5 - 8) > 6 or j % 2 == 0 else T("ink")) for j in range(f.h) for i in range(f.w)] and None), -1)
    disc(b, "x", (6, YC, ZC), 8, fill("char", .6), 1)
    b.box((-2, 29, 4), (4, 34, 12), fill("char", .8), up=fill("char", 1) + bolts(y=1, pitch=3))
    # the coupling, turning in the gap between motor and casing
    c = m.part("coupling", anim=anim("spin", (0, YC, ZC), X_, "work", scale=360))
    tube(c, (6, YC, ZC), (11, YC, ZC), 5, lambda k, s, x, X: ("ink", 0) if 2 <= s < 3 else ("safety", .6) if k % 4 == 0 else ("steel", .5), 8)
    return m


MODELS = {
    "pipe": pipe,
    "storage-tank": tank,
    "offshore-pump": pump,
}

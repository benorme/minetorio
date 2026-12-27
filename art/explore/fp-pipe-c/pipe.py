"""Quick-coupled field pipeline: spiral-welded lengths, grooved clamp couplings,
cast long-sweep fittings, on notched cribbing and steel stands.

The pipe is a true sixteen-sided barrel (r 10, facets of exactly 4 px); the
clamps have twelve sides. What faces the ground is left out."""
import math
from kit import Model
from kit.paint import Face, Paint
from painters import _G, T, add, bolts, fill, h01, noise, planks
from shapes import ring_, round_cap, sheet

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
def housing(a, s):
    return "char", 1.0 + (.5 if abs(a) > 1 else 0)


def clamp(p, axis, a0, a1, faces, lugs=(4, 3)):
    """A clamp's ring over a0 to a1 with two bolted lugs on a slanting split.
    `faces`: +1 or -1, the open ends to close."""
    lat = (1, 0, 0) if axis == "z" else (0, 0, 1)
    m, L = (a0 + a1) / 2, a1 - a0
    C = (CX, CY, m) if axis == "z" else (m, CY, CX)
    for k in range(-4, 5):
        facet(p, C, lat, math.pi * k / 6, RC, 7, L, lambda a, s: ("char", 1.1))
    names = ("north", "south") if axis == "z" else ("west", "east")
    for sg in faces:
        a = a1 - 2 if sg > 0 else a0 + 1    # a pixel inside the ring's lip
        lo, hi = ((CX - RC, LOW, a), (CX + RC, CY + RC, a + 1)) if axis == "z" else ((a, LOW, CX - RC), (a + 1, CY + RC, CX + RC))
        nm = names[sg > 0]
        edge = a1 == 32 if sg > 0 else a0 == 0
        if edge:                            # the mouth: gasket and a dark bore
            pt = round_cap(fill("char", .6) + round_disc(10, "rubber", 0) + round_disc(8.6, "ink", 0), RC + .25, 12)
        else:
            pt = ring_(round_cap(fill("char", .8), RC + .25, 12), R - 2)
        p.box(lo, hi, None, solid=False, **{nm: upper(pt)}).facet = "lrtb"
    for sg, n in ((1, lugs[0]), (-1, lugs[1])):
        lug(p, axis, a0, a1, sg, n, faces)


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


def lug(p, axis, a0, a1, sg, n, faces):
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
    lo, hi = ((CX - 3, CY + r0, a0), (CX + 3, CY + r1, a1)) if axis == "z" else ((a0, CY + r0, CX - 3), (a1, CY + r1, CX + 3))
    ang = 50 if sg > 0 else -130
    # about z, east tips toward up, so the pad's own top goes west for a positive angle
    rot = ("z", -ang, (CX, CY, 0)) if axis == "z" else ("x", ang, (0, CY, CX))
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


def models():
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
    return [m]

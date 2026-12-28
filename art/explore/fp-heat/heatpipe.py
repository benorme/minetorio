"""Heat pipe: a quad-bundle busbar. Four square copper bars are clamped round a
hot core, with an air gap between each pair, so the core shows as a thin line
along the top and along both flanks. Fin plates sit on the bars, each length
ends in a bolted splice plate, and a steel cradle keeps it off the ground.

Everything that gives light is in parts called `core...`, which the game can
brighten and dim by themselves; the bars in front of it are cut open."""
import math
import painters
from kit import Model
from kit.paint import Paint
from painters import T, bolts, fill, h01, noise

painters.TILES.add("heat-pipe")
HW, Y0, Y1, SLOT = 9, 5, 19, 2                # half width of the bundle, its foot and top, half the slot
SEAM = (11, 13)                               # the gap between the lower and upper bars
CORE = Y1 - 2                                 # height of the hot face under the slot
CU = "busbar"
BIT = {"north": 1, "east": 2, "south": 4, "west": 8}
CORNERS = {3: (32, 0, 0), 9: (0, 0, 90), 12: (0, 32, 180), 6: (32, 32, 270)}      # turning point, where the bend starts
R0, R1 = 16 - HW, 16 + HW


# ---- surfaces: each is a function of where along the run (a) and how far from its middle (s)
def bar_top(a, s):
    """Drawn copper from above: a square bar with its outer arris lit, burnt dark
    where it faces the core. No grain and no nails: they read as planks."""
    r = abs(s)
    if r < SLOT:
        return None
    d = {2: -1.7, 3: -.3, 7: .2, 8: 1.5}.get(int(r), 0 if r < 8 else 1.5)
    return T(CU, d - max(0, noise(a, 0 if s < 0 else 9, 8, 3) - .5) * 1.8)          # heat tint, in bands across the bar


def bar_side(a, y):
    if SEAM[0] <= y < SEAM[1]:
        return None
    k = y - SEAM[1] if y >= SEAM[1] else y - Y0      # height in its own bar
    return T(CU, {0: -1.2, 4: .1, 5: 1.2}.get(k, 0) - max(0, noise(a, 4 if y > 12 else 0, 9, 8) - .5) * 1.4)


def hot(a, s, width=SLOT):
    """The core: a stack of glowing slugs, orange along the crown, red at the lips."""
    k = 2.3 - 1.1 * (abs(s) > width / 2) + .9 * (noise(a, 3, 6, 11) - .5) - 1.0 * (int(a) % 4 == 0)
    return "fire", max(0, min(3, int(k + .5))), 1


def plan(lo, fn):
    """Paint an up face by world place."""
    return Paint(lambda f: [f.set(i, j, fn(lo[0] + i + .5, lo[2] + j + .5)) for j in range(f.h) for i in range(f.w)] and None)


def wall(lo, hi, d, fn):
    """Paint a side face by (along, height)."""
    def go(f):
        for j in range(f.h):
            for i in range(f.w):
                a = {"south": lo[0] + i, "north": hi[0] - 1 - i, "west": lo[2] + i, "east": hi[2] - 1 - i}[d]
                f.set(i, j, fn(a, hi[1] - 1 - j))
    return Paint(go)


def put(p, axis, a, l, y, z=None, **kw):
    """A box given as (along), (across), (height) of a run along x or z."""
    lo, hi = ((l[0], y[0], a[0]), (l[1], y[1], a[1])) if axis == "z" else ((a[0], y[0], l[0]), (a[1], y[1], l[1]))
    return p.box(lo, hi, None, **kw), lo, hi


SIDES = {"z": ("west", "east"), "x": ("north", "south")}
ENDS = {"z": ("north", "south"), "x": ("west", "east")}


def bundle(p, c, axis, a0, a1, top=True, sides=(0, 1)):
    """The four bars over a0 to a1, and the core that shows through them."""
    b, lo, hi = put(p, axis, (a0, a1), (16 - HW, 16 + HW), (Y0, Y1), solid=False)
    if top:
        b.paint["up"] = plan(lo, lambda x, z: bar_top(z, x - 16) if axis == "z" else bar_top(x, z - 16))
    for k in sides:
        d = SIDES[axis][k]
        b.paint[d] = wall(lo, hi, d, bar_side)
    b.clean, b.facet = True, "lr"
    if top:
        q, lo, hi = put(c, axis, (a0, a1), (12, 20), (CORE - 1, CORE), solid=False, glow=True)
        q.paint["up"] = plan(lo, lambda x, z: hot(z, x - 16) if axis == "z" else hot(x, z - 16))
    q, lo, hi = put(c, axis, (a0, a1), (16 - HW + 1, 16 + HW - 1), (SEAM[0] - 1, SEAM[1] + 1), solid=False, glow=True)
    for k in sides:
        d = SIDES[axis][k]
        q.paint[d] = wall(lo, hi, d, lambda a, y: hot(a + 7, 0 if y in SEAM else 1.4, 1.2))


# ---- hardware
def fin_paint(f):
    for j in range(f.h):
        for i in range(f.w):
            f.set(i, j, T(CU, -1.2 + (.9 if j == 0 else 0)))


FIN = Paint(fin_paint)


def fin(p, axis, a, rot=None, l=(4, 28), n=2):
    b, *_ = put(p, axis, (a, a + n), l, (7, 16), rot=rot)
    b.paint.update({d: FIN for d in ("north", "south", "east", "west")}, up=fill(CU, .3))
    b.clean, b.facet = True, "lrtb"


STEEL = fill("char", .5)


def splice(p, c, axis, low):
    """Half of a bolted joint: the plate at the tile's edge."""
    a = (0, 3) if low else (29, 32)
    b, *_ = put(p, axis, a, (5, 27), (3, 21), solid=False)              # its mouth has a hole in it
    b.paint.update(up=STEEL + bolts(y=1, pitch=5) if axis == "z" else STEEL + bolts(x=1, pitch=5))
    for d in SIDES[axis]:
        b.paint[d] = STEEL + bolts(x=1, pitch=5, start=3)
    b.paint[ENDS[axis][low]] = STEEL + corners_
    out = ENDS[axis][not low]
    b.paint[out] = STEEL + mouth_
    q, lo, hi = put(c, axis, (1, 2) if low else (30, 31), (5, 27), (3, 21), solid=False, glow=True)
    q.paint[out] = Paint(lambda f: [f.set(i, j, ("fire", 2 if 9 <= i < 13 and 7 <= j < 11 else 1, 1)) for i in range(22) for j in range(18)] and None)
    b.clean = True


def _corners(f):
    for x in (1, f.w - 3):
        for y in (2, f.h - 4):
            f.rect(x, y, 2, 2, T("steel", .6)), f.set(x, y + 1, T("steel", -1)), f.set(x + 1, y + 1, T("steel", -1))


corners_ = Paint(_corners)


def _mouth(f):
    """The bundle in section: four bars, a dark gap between them, and a hole in
    the middle where the core's own slug shows."""
    for j in range(f.h):
        for i in range(f.w):
            x, y = abs(i + .5 - f.w / 2), abs(21 - j - .5 - 12)
            if x < 3 and y < 3:
                f.set(i, j, None)
            elif x < HW and y < 7:
                f.set(i, j, T("ink", 0) if x < 1 or y < 1 or max(x, y) < 4 else T(CU, 1.0 if y > 6 or x > HW - 1 else .2))


mouth_ = Paint(_mouth)


def cradle(p, axis, a=16, rot=None, w=4):
    """A steel saddle: a foot on the ground and a post each side."""
    foot = fill("char", .1)
    b, *_ = put(p, axis, (a - w, a + w), (2, 30), (0, 4), rot=rot)
    b.paint.update({d: foot for d in ("north", "south", "east", "west")}, up=fill("char", .5) + bolts(y=1, x=None, pitch=4))
    for l in ((3, 7), (25, 29)):
        b, *_ = put(p, axis, (a - w + 1, a + w - 1), l, (4, 17), rot=rot)
        b.paint.update({d: fill("char", .4) + (bolts(x=2, pitch=5, start=3) if d in SIDES[axis] else fill("char", .4)) for d in ("north", "south", "east", "west")}, up=fill("char", 1.1))


# ---- the shapes
def run(m, code, axis):
    p, c = m.part("run_" + axis, shapes=[code]), m.part("core_" + axis, shapes=[code])
    cradle(p, axis)
    for a in (5, 9, 21, 25):
        fin(p, axis, a)
    bundle(p, c, axis, 0, 32)


def bend(m, code):
    px, pz, start = CORNERS[code]
    p, c = m.part("bend_%d" % code, shapes=[code]), m.part("core_bend_%d" % code, shapes=[code])
    x0, z0 = px - 25 if px else 0, pz - 25 if pz else 0
    ang = lambda x, z: math.degrees(math.atan2(z - pz, x - px))                    # noqa: E731
    mid = (x0, Y1 - 1, z0), (x0 + 25, Y1, z0 + 25)
    turn = lambda a: ("y", start + a, (px, 0, pz))                                 # noqa: E731

    def face(fn):
        return lambda x, z: fn(math.radians(ang(x, z)) * 16 + 64, math.hypot(x - px, z - pz) - 16)
    cut = lambda fn, w: lambda a, s: fn(a, s) if abs(s) < w else None              # noqa: E731
    p.box(*mid, None, up=plan(mid[0], face(cut(bar_top, HW + .3))), solid=False).facet = "lrtb"
    q = p.boxes[-1]
    q.clean = True
    lo = (x0, CORE - 1, z0)
    c.box(lo, (x0 + 25, CORE, z0 + 25), None, up=plan(lo, face(cut(hot, 4))), solid=False, glow=True)
    for r, n, inner in ((R1, 4, False), (R0, 2, True)):
        for i in range(n):
            a = 90 / n * (i + .5)
            w = max(1, math.ceil(r * math.tan(math.radians(45 / n)) - .05))
            lo, hi = ((px - r, Y0, pz - w), (px - r + 1, Y1, pz + w)) if not inner else ((px - r - 1, Y0, pz - w), (px - r, Y1, pz + w))
            d = "east" if inner else "west"
            x = p.box(lo, hi, None, solid=False, rot=turn(a), **{d: wall(lo, hi, d, lambda t, y, i=i: bar_side(t + 9 * i, y))})
            x.clean, x.facet = True, "lr"
            o = 1 if inner else -1
            lo, hi = (lo[0] - o, SEAM[0] - 1, lo[2]), (hi[0] - o, SEAM[1] + 1, hi[2])
            c.box(lo, hi, None, solid=False, glow=True, rot=turn(a), **{d: wall(lo, hi, d, lambda t, y, i=i: hot(t + 9 * i, 0 if y in SEAM else 1.4, 1.2))})
    # fins and cradle stand on radii of the bend; across the run is x here
    for a in (16, 29, 61, 74):
        lo, hi = (px - 28, 7, pz - 1), (px - 4, 16, pz + 1)
        b = p.box(lo, hi, None, up=fill(CU, .3), side=FIN, rot=turn(a))
        b.clean, b.facet = True, "lrtb"
    foot = fill("char", .1)
    b = p.box((px - 30, 0, pz - 4), (px - 4, 4, pz + 4), None, side=foot, up=fill("char", .5) + bolts(y=1, pitch=4), rot=turn(45))
    for l in ((3, 7), (25, 28)):
        p.box((px - 32 + l[0], 4, pz - 3), (px - 32 + l[1], 17, pz + 3), None, side=fill("char", .4), up=fill("char", 1.1), rot=turn(45))


def end(m, code):
    """The bundle stops in a bolted block."""
    side = next(s for s, b in BIT.items() if b == code)
    axis, low = "z" if side in ("north", "south") else "x", side in ("north", "west")
    p, c = m.part("end_%d" % code, shapes=[code]), m.part("core_end_%d" % code, shapes=[code])
    at = lambda a, b: (a, b) if low else (32 - b, 32 - a)                          # noqa: E731
    bundle(p, c, axis, *at(0, 22))
    for a in (4, 18):
        fin(p, axis, at(a, a + 2)[0])
    cradle(p, axis, 13 if low else 19, w=3)
    block(p, axis, at(21, 27), low)


def block(p, axis, a, low):
    b, *_ = put(p, axis, a, (5, 27), (0, 21))
    b.paint.update({d: STEEL + bolts(x=1, pitch=5) + bolts(x=-2, pitch=5) for d in ("north", "south", "east", "west")}, up=STEEL + corners_)
    b.paint[ENDS[axis][low]] = STEEL + corners_ + painters.recess(6, 5, 10, 9, "char", -.6)


def lone(m):
    p, c = m.part("lone", shapes=[0]), m.part("core_lone", shapes=[0])
    bundle(p, c, "z", 6, 26)
    for a in (9, 21):
        fin(p, "z", a)
    cradle(p, "z", w=3)
    block(p, "z", (3, 8), False), block(p, "z", (24, 29), True)


def node(m, code):
    """Tee or cross: the slots meet over a cast foot with four bolted posts."""
    p, c = m.part("node_%d" % code, shapes=[code]), m.part("core_node_%d" % code, shapes=[code])
    on = {s: bool(code & b) for s, b in BIT.items()}

    def near(x, z):
        """(along, off-centre) of the arm this spot belongs to; None beyond the bars."""
        x, z = x - 16, z - 16
        best = []
        if on["north"] and z <= abs(x) or on["south"] and -z <= abs(x) or (on["north"] and on["south"]):
            ok = on["north"] if z < 0 else on["south"]
            if ok or abs(z) < HW:
                best.append((abs(x) if ok or abs(z) < SLOT else max(abs(x), abs(z)), z, x))
        if on["east"] or on["west"]:
            ok = on["west"] if x < 0 else on["east"]
            if ok or abs(x) < HW:
                best.append((abs(z) if ok or abs(x) < SLOT else max(abs(x), abs(z)), x, z))
        return min(best) if best else None

    def top(x, z):
        q = near(x, z)
        return bar_top(q[1] + 16, q[0]) if q and q[0] < HW else None

    def core(x, z):
        q = near(x, z)
        return hot(q[1] + 16, q[0]) if q and q[0] < 4 else None
    lo = (0, Y1 - 1, 0)
    x = p.box(lo, (32, Y1, 32), None, up=plan(lo, top), solid=False)
    x.clean, x.facet = True, "lrtb"
    lo = (0, CORE - 1, 0)
    c.box(lo, (32, CORE, 32), None, up=plan(lo, core), solid=False, glow=True)
    p.box((18 - HW, Y0, 18 - HW), (14 + HW, Y1 - 4, 14 + HW), None)
    for s in BIT:
        axis, low = "z" if s in ("north", "south") else "x", s in ("north", "west")
        if on[s]:
            bundle(p, c, axis, *((0, 16 - HW) if low else (16 + HW, 32)), top=False)
        else:                                       # the closed side: one long flank
            other = "x" if axis == "z" else "z"
            bundle(p, c, other, 16 - HW, 16 + HW, top=False, sides=(0 if low else 1,))
    p.box((3, 0, 3), (29, 4, 29), fill("char", .1), up=fill("char", .4))
    for x in (3, 25):
        for z in (3, 25):
            p.box((x, 4, z), (x + 4, 18, z + 4), fill("char", .4), up=fill("char", 1) + Paint(lambda f: f.rect(1, 1, 2, 2, T("steel", .3))))


def models():
    m = Model("heat-pipe", (1, 1), "pipe", res=32, contact=0)
    run(m, 5, "z"), run(m, 10, "x"), lone(m)
    for c in BIT.values():
        end(m, c)
    for c in CORNERS:
        bend(m, c)
    for c in (7, 11, 13, 14, 15):
        node(m, c)
    for s, b in BIT.items():
        on = [c for c in range(16) if c & b]
        splice(m.part("splice_" + s, shapes=on), m.part("core_splice_" + s, shapes=on), "z" if s in ("north", "south") else "x", s in ("north", "west"))
    return [m]

"""Heat: the copper busbar, and the machines that take heat from it or give it."""
import math
import painters
from kit import anim, Model
from kit.paint import Face, Paint
from painters import (
    add, bars, bolts, box, chequer, door, fan, fill, frame, h01, hseam, ladder, light, noise, planks, pocket, readout, ribs, run as run_painter,
    shade, slots, smudge, T, text)
from shapes import _cross, _dot, annulus, bar, cone, hcyl, ladder_at, lug, round_cap, sheet, skid, vcyl
from machines import pipes


# ==== heat-pipe ==== from fp-heat/heatpipe.py
# Heat pipe: a quad-bundle busbar. Four square copper bars are clamped round a
# hot core, with an air gap between each pair, so the core shows as a thin line
# along the top and along both flanks. Fin plates sit on the bars, each length
# ends in a bolted splice plate, and a steel cradle keeps it off the ground.
#
# Everything that gives light is in parts called `core...`, which the game can
# brighten and dim by themselves; the bars in front of it are cut open.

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


def heat_pipe():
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
    return m


# ==== heat-exchanger ==== from fp-heat/exchanger.py
# Heat exchanger: a horizontal shell-and-tube steam generator, skid-mounted.
#
# The heat pipe's copper comes in at the middle of the south side, turns up and
# over into a bolted nozzle. Water enters one channel head and leaves the other.
# Steam rises through a row of five risers into a header and falls to the north.

CY, CZ = 36, 33


class Shift:
    """Draws a one-tile drawing's boxes somewhere else in a larger model."""

    def __init__(self, p, dx, dz):
        self.p, self.d = p, (dx, 0, dz)

    def box(self, lo, hi, paint, rot=None, **kw):
        mv = lambda q: tuple(a + b for a, b in zip(q, self.d))   # noqa: E731
        return self.p.box(mv(lo), mv(hi), paint, rot=rot and (rot[0], rot[1], mv(rot[2])), **kw)


def disc(b, x, r, d, paint):
    """A flat round face across the shell's axis, one quad."""
    q = b.box((x, CY - r, CZ - r), (x + 1, CY + r, CZ + r), None, solid=False, **{d: round_cap(paint, r + .6, 16)})
    q.facet = "lrtb"


def bolt_ring(n, r, d=1.6):
    def fn(f):
        for k in range(n):
            a = math.tau * (k + .5) / n
            x, y = int(f.w / 2 + r * math.cos(a)), int(f.h / 2 + r * math.sin(a))
            add(f, x, y, d), add(f, x, y + 1, -1.2)
    return Paint(fn)


def circle_line(r, d=-1.2, w=1):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2)
                if r - w <= q < r:
                    add(f, x, y, d)
    return Paint(fn)


def elbow(b, x, c, rad, r, tone, segs=3):
    """An eight-sided pipe bend in the north-south plane, from level (coming
    from the south) to hanging. `c` is the turning point (y, z)."""
    step = math.pi / 2 / segs
    w = round(2 * r * math.tan(math.pi / 8) + .2)
    for i in range(segs):
        th = (i + .5) * step
        e, t = (0, math.cos(th), -math.sin(th)), (0, -math.sin(th), -math.cos(th))      # outward, and along the pipe
        C = [x, c[0] + e[1] * rad, c[1] + e[2] * rad]
        for k in range(8):
            ph = math.pi * k / 4
            n = [e[q] * math.cos(ph) + (math.sin(ph) if q == 0 else 0) for q in range(3)]
            u = _cross(n, t)
            half = lambda v: (rad + r * math.cos(ph) + v * _dot(u, e)) * math.tan(step / 2)      # noqa: E731, B023

            def fn(f, half=half, i=i):
                for j in range(f.h):
                    h = half(f.h / 2 - j - .5)
                    for q in range(f.w):
                        a = q + .5 - f.w / 2
                        if abs(a) <= h + .95:
                            f.set(q, j, T(*tone(a, i)))
            L = max(1, math.ceil(2 * max(half(-w / 2), half(w / 2)) + 1.6))
            sheet(b, [C[q] + n[q] * (r - .5) for q in range(3)], t, u, L, w, Paint(fn))
    b.box((x - 4, c[0] + rad - 6, c[1] - rad - 4), (x + 4, c[0] + rad + 3, c[1]), None)


def heat_block(b, c):
    """The four bars turn up the shell's flank and over into the nozzle."""
    X0, X1, Z0, Z1, TOP = 48 - HW, 48 + HW, 46, 61, 50
    lo, hi = (X0, 5, Z0), (X1, TOP, Z1)
    seam = lambda z, y: 11 <= y < 13 and z >= 53 or 53 <= z < 55 and 11 <= y < 44 or 42 <= y < 44 and z < 55       # noqa: E731

    def side(z, y):
        if seam(z, y):
            return None
        near = seam(z, y - 1), seam(z, y + 1), seam(z + 1, y), seam(z - 1, y)
        d = .5 if near[0] else -1.2 if near[1] else -.6 if near[2] else .3 if near[3] else 0
        d += 1.2 if y == TOP - 1 else .9 if z == Z1 - 1 else 0
        return T(CU, d - max(0, noise(z, y, 8, 4) - .5) * 1.4)
    q = b.box(lo, hi, None, solid=False, up=plan(lo, lambda x, z: bar_top(z, x - 48)),
              south=wall(lo, hi, "south", lambda x, y: bar_top(y, x + .5 - 48)),
              east=wall(lo, hi, "east", side), west=wall(lo, hi, "west", side))
    q.clean = True
    b.box((X0 + 2, 5, Z0), (X1 - 2, TOP - 3, Z1 - 3), None)
    lo, hi = (44, 19, Z1 - 3), (52, TOP - 1, Z1 - 2)
    c.box(lo, hi, None, south=wall(lo, hi, "south", lambda x, y: hot(y, x + .5 - 48)), solid=False, glow=True)
    lo, hi = (44, TOP - 3, Z0), (52, TOP - 2, Z1 - 1)
    c.box(lo, hi, None, up=plan(lo, lambda x, z: hot(z, x - 48)), solid=False, glow=True)
    lo, hi = (X0 + 1, 10, Z0), (X1 - 1, 45, Z1 - 1)
    glow = lambda z, y: hot(y + z, 0 if seam(z, y) else 1.4, 1.2)             # noqa: E731
    c.box(lo, hi, None, east=wall(lo, hi, "east", glow), west=wall(lo, hi, "west", glow), solid=False, glow=True)
    for y in (23, 28, 33, 38):
        q = b.box((X0 - 3, y, 48), (X1 + 3, y + 2, 58), None, up=fill(CU, .3), side=FIN, solid=False)
        q.clean, q.facet = True, "lrtb"
    splice(Shift(b, 32, 32), Shift(c, 32, 32), "z", False)


def exchanger():
    m = Model("heat-exchanger", (3, 2), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    ol = lambda d=.1: fill("kiosk", d)                           # noqa: E731
    gr = lambda d=.6: fill("graphite", d)                        # noqa: E731
    # skid: a graphite bed with two bays; the heat pipe comes in between them
    def web(f):
        fill("graphite", .9)(f)
        for x in range(f.w):
            add(f, x, 0, 1.2), add(f, x, 1, -.8), add(f, x, f.h - 1, .5)
    web = Paint(web)
    deck = gr(1.0) + frame("graphite", 1.6, 1)
    b.box((14, 0, 8), (82, 8, 44), web, up=deck, north=web + pocket(6, -17, y=2, h=4, c="kiosk"))
    for x in (14, 60):
        b.box((x, 0, 44), (x + 22, 8, 60), web, up=deck, south=web + pocket(5, y=2, h=4, c="kiosk"))
    for x in (22, 68):                                           # saddles
        b.box((x, 8, 16), (x + 6, 27, 50), gr(1.2) + ribs(10, 2, .7), east=gr(1.2) + ribs(10, 2, .7), west=gr(1.2) + ribs(10, 2, .7))
    # shell: clad in sheet, strapped every block
    def clad(a):
        k = a % 16
        return ("stainless", -1.7) if k in (0, 1) else ("kiosk", -.7 if k == 2 else .3)
    hcyl(b, "x", (CY, CZ), 20, 16, 80, clad, n=16)
    # channel heads: body flange, channel, bolted cover; the water main bolts on below
    for s in (0, 1):
        at = lambda a, z: (a, z) if s == 0 else (96 - z, 96 - a)                   # noqa: E731
        out, inn = ("west", "east") if s == 0 else ("east", "west")
        hcyl(b, "x", (CY, CZ), 25, *at(12, 16), lambda a: ("char", 1.4 if a in (0, 3) else -.4 if a in (1, 2) else .8), n=16)
        fl = fill("char", .9) + bolt_ring(24, 22.5)
        disc(b, at(12, 13)[0], 25, out, fl), disc(b, at(15, 16)[0], 25, inn, fl)
        hcyl(b, "x", (CY, CZ), 20, *at(5, 12), lambda a: ("kiosk", .3), n=16)
        cover = ol(.25) + circle_line(20.4, .8) + bolt_ring(16, 17.5) + circle_line(14.5) + circle_line(13.5, .5)
        cover += text("HX", 16, 13) + text("21T", 14, 21) if s else text("HX", 16, 13) + text("21T", 14, 21)
        disc(b, at(5, 6)[0], 20, out, cover)
        cast = ol(.1) + bolts(y=2, pitch=5) + bolts(x=1, pitch=5, start=6) + bolts(x=-2, pitch=5, start=6)
        lo, hi = at(3, 14)
        b.box((lo, 0, 37), (hi, 27, 59), cast, up=ol(.5) + bolts(y=-3, pitch=4),
              south=ol(.1) + shade(2, 3, 7, 19, -.5) + text("H", 4, 4) + text("2", 4, 10) + text("O", 4, 16))
        pipes.clamp(Shift(b, 64 * s, 32), "x", *((0, 3) if s == 0 else (29, 32)), (-1,) if s == 0 else (1,), (4, 2))
    # steam: five risers, the header, the main down the north side
    st = lambda d=-.6: fill("stainless", d)                      # noqa: E731
    for x in (24, 36, 48, 60, 72):
        vcyl(b, (x, CZ), 5, 54, 72, st(-.8) + hseam(4), n=8)
        b.box((x - 7, 54, CZ - 7), (x + 7, 58, CZ + 7), fill("char", .9), up=fill("char", 1.2) + bolts(y=1, pitch=4), solid=False)
    hcyl(b, "x", (75, CZ), 7, 16, 80, lambda a: ("stainless", -1.6 if a in (0, 1, 18, 19, 42, 43, 62, 63) else -.2), n=8)
    for x, d in ((16, "west"), (79, "east")):
        b.box((x, 68, CZ - 7), (x + 1, 82, CZ + 7), None, solid=False, **{d: round_cap(st(-.6) + circle_line(5), 7, 8)}).facet = "lrtb"
    steam = lambda a, i=0: ("stainless", -.3)       # noqa: E731
    hcyl(b, "z", (75, 48), 7, 20, 28, lambda a: ("stainless", -.3), n=8)
    elbow(b, 48, (64, 20), 11, 7, steam)
    vcyl(b, (48, 9), 7, 22, 64, st(-.4) + hseam(6, 28), n=8)
    b.box((38, 1, 3), (58, 23, 18), fill("char", .6) + bolts(y=1, pitch=4) + bolts(x=1, pitch=4) + bolts(x=-2, pitch=4), up=fill("char", .9))
    pipes.clamp(Shift(b, 32, 0), "z", 0, 3, (-1,), (4, 2))
    b.box((40, 42, 1), (56, 54, 17), fill("char", .8) + bolts(y=1, pitch=4) + bolts(y=-3, pitch=4), up=fill("char", 1.1))     # stop valve and its actuator
    b.box((56, 43, 4), (68, 53, 14), ol(.3) + frame("kiosk", .8, 1), north=ol(.3) + frame("kiosk", .8, 1) + light(2, 3, 2, 2, "go", 0), up=ol(.6))
    # heat
    b.box((33, 16, 44), (63, 55, 54), ol(.2) + bolts(y=1, pitch=4) + bolts(x=1, pitch=4) + bolts(x=-2, pitch=4), up=ol(.5) + bolts(y=-2, pitch=4))
    heat_block(b, m.part("core"))
    b.box((38, 72, 40), (57, 78, 41), None, south=text("STEAM", 0, 0, "ink", 0), solid=False).raw = True       # stencilled on the lagging
    # safety valves on the header, a ladder up the north side
    for x in (62, 72):
        b.box((x - 3, 81, CZ - 3), (x + 3, 87, CZ + 3), fill("char", .8) + bolts(y=1, pitch=3), up=fill("char", 1.1))
        b.box((x - 2, 87, CZ - 2), (x + 2, 93, CZ + 2), fill("steel", -.4) + hseam(2), up=fill("steel", .2))
    ladder_at(b, (18, 8, 8), (27, 60, 9), "char", 1.6)
    # local panel, level glass
    b.box((16, 8, 50), (32, 34, 60), ol(.2), south=ol(.2) + door(1, 1, 14, 24) + Paint(lambda f: [f.px[3 + j].__setitem__(slice(4, 12), r) for j, r in enumerate(readout(2)(painters.Face(8, 5, pal=f.pal)).px)] and None) + bars(2, -4, -4, 2, 6), up=ol(.6))
    b.box((65, 28, 50), (70, 54, 55), fill("char", .8), south=fill("char", .8) + light(2, 3, 1, 20, "cold", 5) + light(2, 3, 1, 8, "cold", 2), up=fill("char", 1.1))
    # circulating pump: a canned motor with its fan on top
    vcyl(b, (74, 55), 5, 8, 32, fill("char", .8) + painters.slots((.5, -.8), "v") + hseam(16), fill("char", .3), n=8)
    r = m.part("fan", anim=anim("spin", (74, 33, 55), (0, 1, 0), "work", scale=360))
    r.box((70, 33, 51), (78, 34, 59), None, up=fan("steel", 0, 4), solid=False)
    for x in (18, 76):
        lug(b, x, 56, CZ - 12, "z", "char", 1.4, 8), lug(b, x, 56, CZ + 12, "z", "char", 1.4, 8)
    return m


# ==== heating-tower ==== from fp-heating-tower/tower.py
# Heating tower: a vertical tube-wall refuse burner. Four corner hoppers feed
# one tall fire; its wall is a cage of upright tubes with the fire showing between
# them, white at the grate and red under the hood. The tubes give their heat to a
# ring main hung round the top, and four lagged downcomers stand clear of the
# wall and bring it to a copper terminal in the middle of each side.

W, C = 96, (48, 48)
SIDES_TOWER = ("south", "east", "north", "west")
ol = lambda d=.1: fill("kiosk", d)                               # noqa: E731
ch = lambda d=.3: fill("char", d)                                # noqa: E731


# ---- one side drawn, four built ------------------------------------------------------
def turned(paint, k):
    """A top face drawn for the south side, laid on side k."""
    def fn(f):
        w, h = (f.w, f.h) if k % 2 == 0 else (f.h, f.w)
        g = Face(w, h, pal=f.pal)
        paint(g)
        for j in range(h):
            for i in range(w):
                x, y = [(i, j), (j, w - 1 - i), (w - 1 - i, h - 1 - j), (h - 1 - j, i)][k]
                f.set(x, y, g.px[j][i])
    return Paint(fn)


def put_tower(p, k, lo, hi, paint, up=None, only=None, **kw):
    """A box given for the south side, a quarter turn about the middle for each k."""
    pts = []
    for x, z in ((lo[0], lo[2]), (hi[0], hi[2])):
        pts.append([(x, z), (z, W - x), (W - x, W - z), (W - z, x)][k])
    (a, b), (c, d) = pts
    turn = lambda s: SIDES_TOWER[(SIDES_TOWER.index(s) + k) % 4] if s in SIDES_TOWER else s          # noqa: E731
    sides = {turn(s): kw.pop(s) for s in SIDES_TOWER if s in kw}
    return p.box((min(a, c), lo[1], min(b, d)), (max(a, c), hi[1], max(b, d)), paint, up=turned(up, k) if up else None,
                 only=[turn(s) for s in only] if only else None, **sides, **kw)


# ---- surfaces ------------------------------------------------------------------------
Y0_TOWER, YG, YH = 6, 32, 88                       # deck, foot of the fire cage, foot of the hood


def wall_tower(f):
    """The shell unrolled, ten px to a flat, south at 80. Three flats in four
    are bare tubes with the fire between them; the fourth is a bolted casing."""
    for y in range(f.h):
        h = Y0_TOWER + f.h - 1 - y                 # height above the ground
        for x in range(f.w):
            q = (x + 5) % 40                 # 0 to 9: the casing, 10 to 39: the cage
            if q < 10 or h < YG or h >= YH:
                f.set(x, y, T("kiosk", .5 if h >= YH else (.5 if q == 0 else -.9 if q == 9 else .1) if h >= YG else -.4))
                continue
            t = (h - YG) / (YH - YG)
            if x % 10 in (1, 2, 7, 8):       # between two tubes
                mid = 1 - abs(q - 24.5) / 15
                k = 3.4 - 3.4 * t + .9 * mid + 1.6 * (noise(x // 2 * 7, y, 9, 4) - .5)
                f.set(x, y, ("fire", max(0, min(4, int(k))), 1))
            else:
                lit = {0: -.2, 9: -.2, 3: -.7, 6: -.7, 4: .8, 5: .4}[x % 10]
                f.set(x, y, T("iron", lit + .5 * (noise(x // 5 * 9, y, 9, 2) - .5)))


def pad(f):
    """The contact a heat pipe is bolted against: a copper block, deeply grooved,
    in a steel flange; the heat shows only down in the middle grooves."""
    fill("char", .5)(f)
    for x in (1, f.w - 3):
        for y in (1, f.h // 2 - 1, f.h - 3):
            f.rect(x, y, 2, 2, T("steel", .4)), f.rect(x, y + 1, 2, 1, T("steel", -1))
    for y in range(3, f.h - 3):
        for x in range(4, f.w - 4):
            g = (x - 4) % 4
            if g == 3 or y in (3, f.h - 4):
                mid = abs(x + .5 - f.w / 2) < 4 and 5 < y < f.h - 6
                f.set(x, y, ("fire", 1 if 6 < y < f.h - 7 else 0, 1) if mid and g == 3 else T("ink", 0))
            else:
                f.set(x, y, T("contact", (.9, .3, -.5)[g] + .5 * (noise(x, y, 5, 3) - .5)))


def coal(f):
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("rubber", 2.8 * (h01(x // 2, y // 2, 4) - .4)))


def rubbish(seed):
    """What people throw in: coal, offcuts, ash."""
    def fn(f):
        coal(f)
        for n in range(9):
            x, y = int(h01(n, seed, 61) * f.w), int(h01(n, seed, 62) * f.h)
            m = ("crate", "canvas", "timber")[int(h01(n, seed, 63) * 2.9)]
            w, h = (7, 2) if h01(n, seed, 64) > .5 else (2, 7)
            f.rect(x, y, w, h, T(m, -.9)), f.rect(x, y, w if w == 7 else 1, 1 if w == 7 else h, T(m, .1))
    return Paint(fn)

YR, YS = 84, 178                             # middle of the ring main, top of the stack


def tower():
    m = Model("heating-tower", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    pk = pocket(9, -20, y=1, h=3, c="kiosk")
    skid(b, (2, 2), (94, 94), 0, 6, "char", up=ch(.2) + chequer() + smudge(46, 46, 44, 44, -1.2), ns=pk, ew=pk)

    # the burner: shell, three buckstays girdling it
    neck = bolts(y=5, pitch=5) + bolts(y=13, pitch=5) + hseam(8)
    vcyl(b, C, 25, Y0_TOWER, 104, Paint(wall_tower) + neck)
    for y in (YG - 3, 48, 67):
        vcyl(b, C, 27, y, y + 3, ch(.5) + bolts(y=1, pitch=5))
        annulus(b, C, 27, 24, y + 2, up=ch(.8)), annulus(b, C, 27, 24, y, down=ch(-1))

    # hood, stack
    vcyl(b, C, 27, 101, 107, ol(.2) + box(0, 0, 200, 3, "char", .4) + bolts(y=1, pitch=5))
    annulus(b, C, 27, 24, 101, down=ol(-1.4))
    n0 = len(b.boxes)
    cone(b, C, 27, 12, 107, 127, lambda i: ol(.5 - .3 * (i % 3 == 1)) + bolts(y=2, pitch=4) + bolts(y=-3, pitch=4) + smudge(6, 0, 8, 12, -1) + run_painter(4 + i % 3, 3, 9 + 3 * (i % 4)))
    for q in b.boxes[n0:]:                   # its stains are drawn here, running down from the stack
        q.clean = True
    vcyl(b, C, 14, 126, 129, ch(.5) + bolts(y=1, pitch=4), ch(.6), n=8, down=("char", -1), rim=False)
    st = fill("iron", .4) + hseam(17, 34) + smudge(40, 0, 80, 18, -2) + run_painter(12, 4, 18) + run_painter(52, 18, 12) + run_painter(70, 5, 22) + run_painter(33, 35, 12)
    vcyl(b, C, 12, 129, YS, st, n=8)
    vcyl(b, C, 14, YS - 4, YS, ch(.5) + bolts(y=1, pitch=4), n=8, down=("char", -1))
    annulus(b, C, 14, 9, YS - 1, up=ch(.5) + smudge(14, 14, 16, 16, -1.4), n=8)
    cone(b, C, 11, 11, YS - 11, YS, None, n=8, inside=Paint(lambda f: f.rect(0, 0, f.w, f.h, T("oil", -1)) or f.rect(0, 6, f.w, 5, ("fire", 0, 1))))
    b.box((37, YS - 11, 37), (59, YS - 10, 59), None, up=round_cap(Paint(lambda f: f.rect(0, 0, f.w, f.h, ("fire", 1, 1))), 11, 8), solid=False)

    # ring main: eight mitred lengths of the same pipe as the downcomers
    weld = Paint(lambda f: [add(f, x, y, v) for y in range(f.h) for x, v in ((0, .9), (1, -1), (f.w - 1, .5))] and None)
    y = YR
    cone(b, C, 40, 43, y - 5, y - 2, ol(-.5) + weld, n=8)
    cone(b, C, 43, 43, y - 2, y + 2, ol(.4) + weld, n=8)
    cone(b, C, 43, 40, y + 2, y + 5, ol(.9) + weld, n=8)
    annulus(b, C, 40, 36, y + 4, up=ol(1), n=8), annulus(b, C, 40, 34, y - 5, down=ol(-1), n=8)
    cone(b, C, 35, 37, y - 5, y + 5, None, n=8, inside=ol(-.5))
    for a in (45, 135, 225, 315):            # the tubes' four risers into it
        b.box((44, y - 4, 70), (52, y + 4, 84), ol(-.1), up=ol(.4), down=ol(-1.2), only=("up", "down", "east", "west"), solid=False, rot=("y", a, (48, 0, 48)))
        s, c = math.sin(math.radians(a)), math.cos(math.radians(a))
        bar(b, (48 + 12 * s, YS - 14, 48 + 12 * c), (48 + 38 * s, y + 4, 48 + 38 * c), fill("steel", -1), 1, 1)

    for k in range(4):
        # downcomer, its guide, and the terminal
        x, z = [(48, 86), (86, 48), (48, 10), (10, 48)][k]
        lag = fill("alu", -.9) + hseam(17, 30, 52) + slots((0,) * 4 + (-.5,), "v") + box(0, 7, 40, 3, "char", .4)
        vcyl(b, (x, z), 5, 20, YR - 3, lag, n=8)
        b.box((x - 4, 20, z - 4), (x + 4, YR - 3, z + 4), None, side=ch(-1), only=SIDES_TOWER, solid=False).raw = True      # shows in the joints between the flats
        put_tower(b, k, (41, 54, 79), (55, 57, 93), ch(.5) + bolts(y=1, pitch=4), up=ch(.9), down=ch(-1))
        put_tower(b, k, (45, 54, 73), (51, 56, 79), ch(.2), up=ch(.5), down=ch(-1), only=("up", "down", "east", "west"))
        put_tower(b, k, (39, 6, 78), (57, 22, 90), ol(.1) + bolts(y=1, pitch=5) + bolts(y=-3, pitch=5), up=ol(.5) + bolts(y=1, pitch=5) + bolts(y=-3, pitch=5))
        put_tower(b, k, (40, 5, 90), (56, 19, 93), fill("contact", -.3) + slots((.8, -1.2, .2), "v"), up=fill("contact", .4), only=("up", "east", "west"))
        put_tower(b, k, (37, 3, 93), (59, 21, 96), ch(.6), up=ch(.9) + bolts(y=1, pitch=5), south=Paint(pad))
        # hopper
        cx, cz = [(79, 79), (79, 17), (17, 17), (17, 79)][k]
        b.box((41, 8, 68), (55, 25, 84), ol(-.2) + hseam(6), up=ol(.2), only=("up", "east", "west"), solid=False, rot=("y", 45 + 90 * k, (48, 0, 48)))
        ash = ch(.2) + box(None, 3, 12, 4, "ink") + light(None, 4, 10, 2, "fire", 1) + bolts(y=1, pitch=5)
        put_tower(b, k, (69, 6, 69), (89, 15, 89), ch(.1), south=ash, east=ash)
        face = ol(.3) + bolts(y=2, pitch=4) + Paint(lambda f: [add(f, x + i, y, v) for x in (f.w // 2 - 8, f.w // 2 + 6) for y in range(f.h) for i, v in ((0, .8), (1, -1.1))] and None)
        cone(b, (cx, cz), 9, 14, 15, 33, lambda i: face + (text("H1", 11, 8) if i in (0, 2) else text("22T", 9, 8)), n=4)
        for sx, sz in ((1, 1), (1, -1), (-1, 1), (-1, -1)):      # angle iron down the corners a player can see
            if (cx + 9 * sx - 48) ** 2 + (cz + 9 * sz - 48) ** 2 > 1300:
                bar(b, (cx + 9 * sx, 15, cz + 9 * sz), (cx + 14 * sx, 33, cz + 14 * sz), ch(.8), 3, 1)
        b.box((cx - 15, 32, cz - 15), (cx + 15, 36, cz + 15), ch(.5) + bolts(y=1, pitch=5), up=ch(.9) + Paint(lambda f: f.rect(3, 3, 24, 24, None)), down=ch(-1.2), solid=False)
        cone(b, (cx, cz), 12, 13, 31, 36, None, n=4, inside=ch(-.8))
        b.box((cx - 12, 32, cz - 12), (cx + 12, 33, cz + 12), None, up=rubbish(k), solid=False)
        a, dx, dz = 360 * h01(k, 0, 5), round(8 * h01(k, 0, 6)) - 4, round(8 * h01(k, 0, 7)) - 4      # one end standing out of the heap
        b.box((cx + dx - 2, 31, cz + dz - 7), (cx + dx + 2, 36, cz + dz + 7), planks(-1.4), only=("up", "north", "south", "east", "west"), solid=False, rot=("y", a, (cx + dx, 31, cz + dz)))
        x, z = [(48, 72), (72, 48), (48, 24), (24, 48)][k]
        lug(b, x, 102, z - 1, "x" if k % 2 == 0 else "z", "char", 1.4, 8)

    for z, d in ((93, "south"), (3, "north")):                   # rungs, deck to ring main and hood to stack head
        b.box((55, 6, z), (63, YR + 6, z + 1), ladder("safety", -.8), only=("north", "south"), solid=False)
    b.box((62, 121, 45), (63, YS - 2, 51), ladder("safety", -.8), only=("east", "west"), solid=False)

    # the draught cap: one lid on a hinge, held open by its counterweight, nodding with the draught
    p = m.part("cap", anim=anim("swing", (48, YS + 2, 34), (1, 0, 0), "work", scale=-9, offset=-50, wave="tri", rate=2))
    vcyl(p, C, 14, YS, YS + 2, ch(.7), ch(.7) + frame("char", 1, 2) + box(None, None, 5, 28, "char", 1.2), n=8, rim=False)
    p.box((34, YS, 34), (62, YS + 1, 62), None, down=round_cap(ch(.4) + frame("char", .9, 2) + box(None, None, 3, 28, "char", 1) + smudge(14, 14, 13, 13, -1.4), 14.9, 8), solid=False)
    for x in (43, 50):
        p.box((x, YS + 1, 21), (x + 3, YS + 4, 50), fill("steel", -1))
    p.box((41, YS - 2, 15), (55, YS + 6, 22), fill("iron", .6) + bolts(y=1, pitch=5))
    return m


MODELS = {
    "heat-pipe": heat_pipe,
    "heat-exchanger": exchanger,
    "heating-tower": tower,
}

"""Brow: a freight diesel drawn as one wedge driven into a level hull.

The wedge is the brow. Its thick end overhangs the windscreens; its two crests
run straight back, falling and closing in, until they die on the hull's deck at
the wagon's rim height. Nothing here is cut on the slant: every plane is the
face of a solid box turned into place, so every crease is a true edge.
The locomotive faces north."""
import math
from kit import Model, anim
from kit.paint import Paint, at
import painters as PT
from painters import (T, add, bars, bolts, box, chequer, door, fan, fill, frame, h01, hseam, light, louvre, noise, pocket, recess, ribs, run, shade,
                      slots, smudge, text, vseam)
from shapes import lug

PT.PAINT.add("railred")
from rail import track                                           # noqa: E402  (Field Plant's own, unchanged)

RED = "railred"
RAIL, TOP, R = (18, 43), 11, 8                                   # west edge of each rail head, rail top, wheel radius
AX = TOP + R
SILL, WAIST = 29, 53                                             # where the red hull starts and stops, on engine and wagon alike
LEAN, SHOULDER = 9, 30                                           # degrees in from upright: hull side, and the dark band over it
r_ = lambda d=0.: fill(RED, d)                                   # noqa: E731
k_ = lambda d=0.: fill("char", d)                                # noqa: E731


# ---- solid boxes, turned -------------------------------------------------------------
def _mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def turn(pitch=0, yaw=0, roll=0):
    """Roll about z, then yaw about y, then pitch about x, as one (axis, angle)."""
    def m(k, d):
        c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
        i, j = (k + 1) % 3, (k + 2) % 3
        o = [[float(a == b) for b in range(3)] for a in range(3)]
        o[i][i], o[i][j], o[j][i], o[j][j] = c, -s, s, c
        return o
    q = _mul(m(0, pitch), _mul(m(1, yaw), m(2, roll)))
    a = math.acos(max(-1, min(1, (q[0][0] + q[1][1] + q[2][2] - 1) / 2)))
    s = 2 * math.sin(a)
    if abs(s) < 1e-9:
        return None
    return ((q[2][1] - q[1][2]) / s, (q[0][2] - q[2][0]) / s, (q[1][0] - q[0][1]) / s), round(math.degrees(a), 5)


def flip(p):
    """The same drawing seen from the other side of the machine."""
    def fn(f):
        p(f)
        f.px = [row[::-1] for row in f.px]
    return Paint(fn)


def block(b, side, corner, size, pitch=0, yaw=0, roll=0, up=None, down=None, front=None, back=None, outer=None, inner=None, solid=False, hang=True, mirror=True):
    """A solid box on one side of the machine, drawn for the west (side -1) and
    mirrored for the east. `corner` is its outer front corner, top (`hang`) or
    bottom; `size` is inward, high, back. Angles are for the west side."""
    (x, y, z), (w, h, n) = corner, size
    e = side > 0
    X = 64 - x if e else x
    lo, hi = (X - w if e else X, y - h if hang else y, z), (X if e else X + w, y if hang else y + h, z + n)
    t = turn(pitch, -yaw if e else yaw, roll if e else -roll)
    fl = flip if e and mirror else (lambda p: p)
    f = {"up": up, "down": down, "north": front, "south": back, "east" if e else "west": outer, "west" if e else "east": inner}
    q = b.box(lo, hi, None, solid=solid, rot=(t[0], t[1], (X, y, z)) if t else None, **{d: fl(p) for d, p in f.items() if p})
    return q


def both(fn):
    for s in (-1, 1):
        fn(s, "west" if s < 0 else "east")


# ---- running gear -----------------------------------------------------------------------
def wheel(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            q = math.hypot(x + .5 - c, y + .5 - c)
            f.set(x, y, None if q > c + .1 else T("steel", 1) if q > c - 1.4 else T("char", -1) if q > c - 2.6 else T("steel", .3) if q < 2 else T("char", .5))


def axle(m, name, z):
    a = m.part(name, anim=anim("spin", (32, AX, z), (1, 0, 0), "travel", scale=-360))
    for x, d in ((RAIL[0], "west"), (RAIL[1], "east")):
        a.box((x, AX - R, z - R), (x + 3, AX + R, z + R), None, solid=False, **{d: Paint(wheel)}).facet = "lrtb"
    a.box((20, AX - 2, z - 2), (44, AX + 2, z + 2), fill("steel", -1.4), only=("down", "north", "south"))
    for x, d in ((RAIL[0], "west"), (RAIL[1], "east")):          # the tyre's tread, so that a wheel has thickness end on
        a.box((x, AX - R + 2, z - R), (x + 3, AX + R - 2, z + R), fill("steel", -.8), only=("north", "south"), solid=False)


def coupler(b, z, d):
    """A knuckle coupler reaching half way to the next vehicle."""
    a, c = sorted((z, z + d * 10))
    b.box((29, 21, a), (35, 27, c), fill("iron", .2))
    a, c = sorted((z + d * 8, z + d * 16))
    b.box((27, 19, a), (37, 29, c), fill("iron", .5), up=fill("iron", .8))


# ---- the engine ------------------------------------------------------------------------
PITCH, YAW, ROLL = 7.7, 4.2, 8                                   # the wedge: falls, closes in, leans in
NOSE = (9, 86, 18)                                               # its outer front top corner


def loco():
    m = Model("locomotive", (2, 6), "none", res=32, contact=0, overhang=True, pose={"work": .3})
    b = m.part("body")
    for i, z in enumerate((25, 44, 63, 137, 156, 175)):
        axle(m, "axle%d" % i, z)
    both(lambda s, d: engine_half(b, s, d))
    # underframe
    b.box((6, 24, 4), (58, 30, 198), k_())
    b.box((10, 13, 78), (54, 24, 122), k_(.3))
    # windscreens
    b.box((12, 49, 34), (52, 71, 48), None, north=r_(-.4) + win(3, 4, 15, 16) + win(-3, 4, 15, 16), side=k_(-1), rot=("x", -17, (12, 49, 34)), solid=False)
    # muzzle deck
    b.box((8, 44, 6), (56, 51, 40), r_(), only=("up",))
    # the mane and its lamp housing
    b.box((26, 62, 14), (38, 87, 199), None, up=k_(-.4), side=k_(-.4), north=k_(0) + light(3, 5, 6, 4, "sodium", 1), rot=("x", PITCH, (32, 86, 14)), solid=False)
    # tail
    b.box((9, 30, 180), (55, 53, 197), r_(), only=("south",))
    b.box((14, 50, 60), (50, 60, 196), k_(-.4))
    coupler(b, -2, -1), coupler(b, 194, 1)
    return m


def win(x, y, w, h):
    def fn(f):
        X = x if x >= 0 else f.w + x - w
        f.rect(X - 1, y - 1, w + 2, h + 2, T("rubber", 0))
        for j in range(h):
            for i in range(w):
                q = (i + j) % 22
                f.set(X + i, y + j, ("glass", 1 + (j > h * .55) + (2 if 4 <= q < 8 or q == 10 else 0)))
    return Paint(fn)


def engine_half(b, s, d):
    block(b, s, (3, SILL, 9), (12, 24, 189), roll=LEAN, hang=False, up=r_(.3), outer=r_(), front=r_(), back=r_())                   # hull side
    block(b, s, (8, 52, 80), (8, 10, 116), roll=SHOULDER, hang=False, up=k_(), outer=k_(-.6), back=k_(-.6))                          # dark band
    x, y, z = NOSE
    block(b, s, NOSE, (24, 21, 46), PITCH, YAW, ROLL, up=r_(.2), outer=r_(), front=r_(), down=k_(-1), solid=True)                    # brow
    block(b, s, NOSE, (24, 40, 178), PITCH, YAW, ROLL, up=r_(.2), outer=r_(), back=r_()).lo                                         # placeholder, cut below
    q = b.boxes[-1]
    lo, hi = list(q.lo), list(q.hi)
    lo[2] += 46
    q.lo = tuple(lo)
    q.solid = True
    q.paint["north"] = (r_(-.3) if s < 0 else flip(r_(-.3)))
    g = block(b, s, NOSE, (24, 38, 46), PITCH, YAW, ROLL, outer=fill("glass", -1))                                                  # side glass
    lo, hi = list(g.lo), list(g.hi)
    lo[2] += 16
    if s < 0:
        lo[0] += 3
    else:
        hi[0] -= 3
    g.lo, g.hi = tuple(lo), tuple(hi)
    block(b, s, (4, SILL, 6), (30, 22, 14), pitch=8, yaw=14, hang=False, front=r_(), outer=r_(), up=r_())                            # muzzle
    block(b, s, (5, 28, 7), (30, 16, 6), pitch=-10, yaw=14, front=k_(.2), outer=k_(.2), up=k_(.4))                                   # plough
    for z in (44, 156):
        X = (8, 13) if s < 0 else (51, 56)
        b.box((X[0], 16, z - 28), (X[1], 25, z + 28), k_(.3))


# ---- the wagon -------------------------------------------------------------------------
def wagon():
    m = Model("cargo-wagon", (2, 5), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    for i, z in enumerate((18, 40, 120, 142)):
        axle(m, "axle%d" % i, z)
    b.box((6, 24, -4), (58, 32, 164), k_(), up=fill("rust", -.8))
    both(lambda s, d: wagon_half(b, s, d))
    b.box((8, 30, -4), (56, 53, 0), r_(), south=fill("rust", -.5)), b.box((8, 30, 160), (56, 53, 164), r_(), north=fill("rust", -.5))
    b.box((11, 53, -3), (53, 60, -1), k_()), b.box((11, 53, 161), (53, 60, 163), k_())
    coupler(b, 0, -1), coupler(b, 160, 1)
    return m


def wagon_half(b, s, d):
    block(b, s, (3, SILL, -5), (3, 24, 170), roll=LEAN, hang=False, up=r_(.3), outer=r_(), inner=fill("rust", -.5), front=r_(), back=r_())
    block(b, s, (7, 51, -4), (2, 11, 168), roll=SHOULDER, hang=False, up=k_(.6), outer=k_(-.2), inner=fill("rust", -.5), front=k_(), back=k_())
    for z in range(-5, 165, 21):
        block(b, s, (1, SILL, z), (3, 23, 4), roll=LEAN, hang=False, up=r_(.4), outer=r_(.2), front=r_(), back=r_())
    for z in (29, 131):
        X = (8, 13) if s < 0 else (51, 56)
        b.box((X[0], 16, z - 20), (X[1], 25, z + 20), k_(.3))


def models():
    return [track(), loco(), wagon()]

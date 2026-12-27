"""Shovel nose: a low express-freight diesel whose bonnet, windscreen and roof edge are
one flat slope from the coupler to a cab set well back, and the riveted gondola it hauls.
The bare-steel fluted flank runs on into the wagon's sill. Rail red over black skirts.
The locomotive faces north."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint

painters.PAINT.add("railred")                                     # it chips and weathers like the other paints

from painters import (T, add, bolts, box, chequer, door, fan, fill, h01, hazard, hseam, ladder, light, louvre, pocket, recess, ribs, run, shade, slots,  # noqa: E402
                      smudge, text, vseam)
from shapes import hcyl, lamp, lug, round_cap, sheet               # noqa: E402

RAIL, TOP = (18, 43), 11                                         # Field Plant's track: west edge of each rail head, its height
RED = lambda d=.1: fill("railred", d)                            # noqa: E731


# ---- plates between any points -----------------------------------------------------
def _sub(a, b):
    return [p - q for p, q in zip(a, b)]


def _dot(a, b):
    return sum(p * q for p, q in zip(a, b))


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _unit(a):
    s = math.sqrt(_dot(a, a))
    return [k / s for k in a]


def poly(b, pts, paint, over=.55, edge=0, lift=0., clean=True):
    """A flat convex plate through `pts`, painted by place: paint(x, y, z) -> texel.
    `edge` names the side (by its first corner) the texels are squared to, so that
    outline is a straight line and not a saw; `over` is how far texels may pass the
    sides (one number, or one a side); `lift` stands the plate proud."""
    mid = [sum(p[k] for p in pts) / len(pts) for k in range(3)]
    n = _unit(_cross(_sub(pts[1], pts[0]), _sub(pts[2], pts[0])))
    if _dot(n, _sub(mid, (32, 45, max(62, mid[2])))) < 0:
        n = [-k for k in n]
    p, r = pts[edge], pts[(edge + 1) % len(pts)]
    u = _unit(_cross(n, _sub(r, p)))
    if _dot(u, _sub(mid, p)) > 0:
        u = [-k for k in u]
    t = _cross(u, n)
    q = [(_dot(t, p), _dot(u, p)) for p in pts]
    A, C1 = min(p[0] for p in q), max(p[1] for p in q)
    w, h = math.ceil(max(p[0] for p in q) - A - .02), math.ceil(C1 - min(p[1] for p in q) - .02)
    m = (sum(p[0] for p in q) / len(q), sum(p[1] for p in q) / len(q))
    ov = over if isinstance(over, (list, tuple)) else [over] * len(pts)
    edges = []
    for (x0, y0), (x1, y1), o in zip(q, q[1:] + q[:1], ov):
        ex, ey = y1 - y0, x0 - x1
        l = math.hypot(ex, ey)
        s = 1 if (m[0] - x0) * ex + (m[1] - y0) * ey > 0 else -1
        edges.append((x0, y0, s * ex / l, s * ey / l, o))
    d = _dot(n, mid) + lift

    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                a, c = A + i + .5, C1 - j - .5
                if all((a - x) * ex + (c - y) * ey >= -o for x, y, ex, ey, o in edges):
                    v = paint(*(t[k] * a + u[k] * c + n[k] * d for k in range(3)))
                    if v:
                        f.set(i, j, v)
    C = [t[k] * (A + w / 2) + u[k] * (C1 - h / 2) + n[k] * (d - .5) for k in range(3)]
    x = sheet(b, C, tuple(t), tuple(u), w, h, Paint(fn))
    x.clean = clean
    return x

def flip(p):
    """The same drawing seen from the other side of the train."""
    def fn(f):
        p(f)
        f.px = [row[::-1] for row in f.px]
    return Paint(fn)


# ---- running gear ------------------------------------------------------------------
def disc(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x + .5 - c, y + .5 - c
            r, a = math.hypot(dx, dy), (math.atan2(dy, dx) / math.tau * 6) % 1
            f.set(x, y, T("steel", 1.2) if r > c - 1.6 else T("char", -1.2) if r > c - 2.8 else T("char", -1.6) if r > 3.4 and .3 < a < .7 else T("iron", .7) if r > 2 else T("steel", .8))


def wheelset(m, name, z, r):
    y = TOP + r
    a = m.part(name, anim=anim("spin", (32, y, z), (1, 0, 0), "travel", scale=-360))
    h = math.ceil(r * math.tan(math.pi / 8))
    tyre = fill("steel", .3) + shade(0, 0, 1, 99, -.9)
    for x in RAIL:
        for t in (0, 45):
            rot = ("x", t, (x, y, z)) if t else None
            a.box((x, y - r, z - h), (x + 3, y + r, z + h), tyre, only=("up", "down"), solid=False, rot=rot).facet = "lrtb"
            a.box((x, y - h, z - r), (x + 3, y + h, z + r), tyre, only=("north", "south"), solid=False, rot=rot).facet = "lrtb"
        p = round_cap(Paint(disc), r + .5, 8)
        a.box((x, y - r, z - r), (x + 3, y + r, z + r), None, east=p, west=p, solid=False).facet = "lrtb"
    a.box((21, y - 2, z - 2), (43, y + 2, z + 2), fill("steel", -1.4), only=("north", "south"))


def bogie(m, b, z, name, axles, r):
    """A fabricated frame outside the wheels, an oiled box on every axle, coil springs between."""
    y, L = TOP + r, axles[-1] + r + 2
    for k, q in enumerate(axles):
        wheelset(m, "%s%d" % (name, k), z + q, r)
    for x0, x1, d in ((10, 15, "west"), (49, 54, "east")):
        side = fill("char", .5) + hseam(1) + bolts(y=4, pitch=6)
        b.box((x0, y, z - L), (x1, y + 7, z + L), fill("char", 0), **{d: side})
        for q in axles:
            b.box((x0 - 1, y - 5, z + q - 4), (x1 + 1, y + 4, z + q + 4), fill("iron", .5), only=("east", "west", "north", "south", "down"),
                  **{d: fill("iron", .9) + box(2, 3, 4, 4, "steel", .7) + smudge(4, 8, 4, 3, -1.4, "oil")})
        for q0, q1 in zip(axles, axles[1:]):
            q = z + (q0 + q1) // 2
            b.box((x0 - 1, y - 4, q - 3), (x1 + 1, y + 3, q + 3), fill("steel", -.9) + slots((.9, -1.5)), only=(d, "north", "south"))
    b.box((15, y - 1, z - 4), (49, y + 7, z + 4), fill("char", -.8), only=("north", "south", "down"))


def coupler(b, z, s, reach=15, k=5):
    """Draught gear, a cast knuckle that meets the next vehicle's half way, an air hose."""
    a, c = sorted((z, z + s * (reach - 4)))
    b.box((29, 20, a), (35, 26, c), fill("iron", .2), only=("up", "down", "east", "west"))
    a, c = sorted((z + s * (reach - 5), z + s * reach))
    b.box((32 - k, 23 - k, a), (32 + k, 23 + k, c), fill("iron", .7) + bolts(y=2, pitch=6), up=fill("iron", 1))
    a, c = sorted((z, z + s * 5))
    b.box((42, 16, a), (44, 26, c), fill("rubber", 1.2), only=("east", "west", "north", "south", "up"))


# ---- the livery --------------------------------------------------------------------
BAND = (26, 38)                                                  # the bare-steel flank, heights above the ground; the wagon keeps it


def flute(y, z=0):
    """Fluted stainless: a rolled ridge every three pixels, a black joint above and below."""
    k = int(y - BAND[0])
    if k <= 0 or k >= 11:
        return T("char", -.8)
    return T("stainless", (-1.9, -.9, .1)[k % 3] - (1 if int(z) in (100, 142) else 0))


def band(top):
    """The same on an upright side whose upper edge is at height `top`."""
    return Paint(lambda f: [f.set(i, top - y - 1, flute(y + .5)) for y in range(*BAND) for i in range(f.w)] and None)

def glazing(x, y, w, h):
    def fn(f):
        f.rect(x - 1, y - 1, w + 2, h + 2, T("rubber", 0))
        for j in range(h):
            for i in range(w):
                q = (i + j) % 20
                f.set(x + i, y + j, ("glass", 1 + (j < h * .4) + (2 if 4 <= q < 8 or q == 10 else 0)))
    return Paint(fn)


def shutters(x, y, n, w, h):
    """One row of intake shutters: steel slats over the dark, in one bolted frame."""
    def fn(f):
        for j in range(-2, h + 2):
            for i in range(n * (w + 2) + 2):
                c = i % (w + 2)
                if j < 0 or j >= h or c < 2:
                    f.set(x + i, y + j, T("char", (1.2 if j == -2 else .3) - (j in (-1, h + 1))))
                else:
                    f.set(x + i, y + j, (T("steel", .3), T("steel", -1.6), T("ink", 0))[j % 3])
    return Paint(fn)


# ---- the locomotive ----------------------------------------------------------------
REAR, WALL, ROOF = 189, 58, 68                                   # the tail; the top of the upright side; the roof
HALF, FLAT = 26, 15                                              # half the width at the side, and of the flat roof
S, K = .5, .12                                                   # the slope: rise for each pixel back, fall for each pixel out
TIP, LIP = 13, 4                                                 # half width of the blunt tip, and where it stands


def slope(a, z):
    """The one plane, each side of the crease, that is bonnet, windscreen and brow."""
    return 34 + S * (z - 2) - K * a


def back(a, y):
    return 2 + (y - 34 + K * a) / S


Z = back(HALF, WALL)                                             # where the nose has opened to full width


def plan(z):
    """Half width of the nose where it stands."""
    return TIP + (HALF - TIP) * (z - LIP) / (Z - LIP)


def loco():
    m = Model("locomotive", (2, 6), "none", res=32, contact=0, pose={"work": .3}, overhang=True)
    b = m.part("body")
    for z, name in ((45, "axle_a"), (152, "axle_b")):
        for k, q in enumerate((-20, 0, 20)):
            wheelset(m, name + str(k), z + q, 9)
        b.box((22, 15, z - 31), (42, 27, z + 31), fill("ink", 0), only=("east", "west", "north", "south", "down"))
    # ---- the upright side: shutters, bare steel and skirt on one plate
    z0 = int(Z)

    def skirt(f):
        for j in range(WALL - BAND[0], f.h):
            y = WALL - j - .5
            for i in range(f.w):
                z = z0 + i + .5
                e = min(abs(z - 152), abs(z - 45)) - 34          # outside an arch over the wheels when above 0
                foot = 18 if e < -5 else 12 if e >= 0 else 12 - e
                if z > 170:                                  # the arch runs out to the headstock
                    foot = 18 if z < REAR - 5 else 14
                f.set(i, j, None if y < foot else T("char", .9 if y < foot + 1 else .2 - 1.6 * (int(z) in (84, 113, 131))))
    s = RED() + Paint(skirt) + band(WALL) + shade(0, WALL - BAND[1] - 1, 999, 1, .7)
    s += Paint(lambda f: [add(f, x - z0, j, -1.7) for x in (100, 142) for j in range(WALL - BAND[1])] and None)
    s += shutters(103 - z0, 5, 4, 18, 9) + door(87 - z0, 1, 11, 30) + glazing(90 - z0, 5, 5, 8)

    def quarter(f):
        """The driver's side light, its leading edge raked with the nose."""
        for y in range(43, 56):
            for z in range(61, 86):
                lead = z - (61 + (y - 43) * .62)
                if lead < 0:
                    continue
                i, j = z - z0, WALL - y - 1
                if lead < 1.3 or z >= 84 or y in (43, 55):
                    f.set(i, j, T("char", .9 if y == 55 else 0))
                elif z in (73, 74):
                    f.set(i, j, T("char", .5))
                else:
                    q = (z - y) % 19
                    f.set(i, j, ("glass", 1 + (y > 50) + (2 if q < 4 or q == 6 else 0)))
    s += Paint(quarter)
    for y in (24, 18):                                           # footholes under the cab door
        s += box(89 - z0, WALL - y, 8, 3, "ink") + box(89 - z0, WALL - y + 3, 8, 1, "steel", .4)
    w = s + text("DIESEL", 104 - z0, WALL - 25) + text("88T", 64 - z0, WALL - 24)
    e = flip(s) + text("DIESEL", REAR - 128, WALL - 25) + text("88T", REAR - 78, WALL - 24)
    b.box((32 - HALF, 12, z0), (32 + HALF, WALL, REAR), None, east=e, west=w, solid=False).facet = "lrt"
    for lo, hi in (((8, 27, 58), (56, 56, REAR - 2)), ((17, 56, 74), (47, 67, REAR - 2)), ((17, 27, 30), (47, 44, 58)), ((21, 26, 8), (43, 33, 30))):
        b.box(lo, hi, None)                                      # the solid inside, for the light

    # ---- the slope and what hangs from it
    def bonnet(x, y, z):
        a = abs(x - 32)
        e = (plan(z) - a) if z < Z else 9                        # in from the plate's outer edge
        if e < 1 + 1.4 * h01(int(z / 2), 3, 9) - .9 * (z > 24):  # stones have had the paint off the leading edges
            return T("steel", -.2)
        if 2 < e < 3.1 and int(z) % 4 == 0 or abs(z - 30 - a * .24) < .6 and int(a) % 4 == 1:
            return T("railred", 1.5)
        return T("railred", .15 - (1.4 if abs(z - 27.5 - a * .24) < .5 else 0))

    def crease(x, y, z):
        return T("stainless", .9 if abs(x - 32) < 1 else -.6)

    def screen(x, y, z):
        """Half the windscreen: a flat pane sunk in a bolted armour frame."""
        a = abs(x - 32)
        i, o = a - 1, 21.5 - (z - 50) * (.27 if z > 50 else -.25) - a
        lo, hi = z - (46.4 + a * .24), 67.2 + a * .24 - z
        k = min(i, o, lo, hi)
        if k < 0:
            return None
        if k < 2.3:
            return T("steel", .9) if min(lo, hi) < 2.3 and int(a) % 4 == 2 and .8 < min(lo, hi) < 1.8 else T("char", 1 if lo < 1 else .4)
        if min(o, hi) < 3.4:
            return T("ink", 0)
        q = int(a + z * .8) % 15
        return ("glass", 1 + (z < 56) + (2 if q < 4 or q == 6 else 0))

    def flank(x, y, z):
        if y < min(38, slope(plan(z), z) - 2.6):
            return flute(y, z)
        if 2 < slope(plan(z), z) - y < 3.2 and int(z) % 4 == 0:
            return T("railred", 1.4)
        return T("railred", -1.4 if abs(z - 27) < .6 else 0)

    def lower(x, y, z):
        return None if y > slope(abs(x - 32), z) - 2.2 else flute(y, z)

    def apron(x, y, z):
        foot = 18 if z > 17 else 13 + max(0, z - 12)
        return None if y < foot else T("char", .9 if y < foot + 1 else .2)

    def mask(x, y, z):
        """The blunt tip: two slit lamps in a steel mask."""
        a = abs(x - 32)
        if 5 < a < 11 and 29 < y < 32:
            return ("sodium", 1 if 6 < a < 10 and 30 < y < 31 else 0, 1)
        return T("char", -1) if 4 < a < 12.2 and 28 < y < 33 else flute(y)

    def blade(x, y, z):
        return T("steel", .6) if y < 15 else T("char", .8 if y > 25 else .1 - (int(abs(x - 32)) == 7))

    def shoulder(x, y, z):
        return T("railred", .3 - (1.5 if int(z) in (100, 142) else 0))
    f0, f1 = slope(0, 1), slope(TIP, LIP)
    for sg in (-1, 1):
        P = lambda a, y, z: (32 + sg * a, y, z)                  # noqa: E731
        poly(b, [P(TIP, f1, LIP), P(HALF, WALL, Z), P(FLAT, ROOF, back(FLAT, ROOF)), P(0, ROOF, back(0, ROOF)), P(0, f0, 1)], bonnet, over=(.5, .6, .3, .6, .3), clean=False)
        poly(b, [P(1, slope(1, 45), 45), P(1, slope(1, 69), 69), P(23, slope(23, 74), 74), P(23, slope(23, 45), 45)], screen, lift=.6)
        poly(b, [P(TIP, f1, LIP), P(HALF, WALL, Z), P(HALF, 26, Z), P(TIP, 26, LIP)], flank, over=(.5, 1, -.6, .2), clean=False)
        poly(b, [P(0, f0, 1), P(0, slope(0, 47), 47), P(2, slope(2, 47), 47), P(2, slope(2, 1.5), 1.5)], crease, lift=.4)
        poly(b, [P(TIP, 38, LIP), P(HALF, 38, Z), P(HALF, 26, Z), P(TIP, 26, LIP)], lower, lift=.3)
        poly(b, [P(TIP, 26, LIP), P(HALF, 26, Z), P(HALF, 13, Z), P(plan(1), 13, 1)], apron)
        poly(b, [P(0, f0, 1), P(TIP, f1, LIP), P(TIP, 26, LIP), P(0, 26, 1)], mask)
        poly(b, [P(0, 26, 1), P(TIP, 26, LIP), P(plan(1), 13, 1), P(0, 13, -2)], blade)
        poly(b, [P(HALF, WALL, Z), P(HALF, WALL, REAR), P(FLAT, ROOF, REAR), P(FLAT, ROOF, back(FLAT, ROOF))], shoulder, clean=False)

    def roofcut(f):
        for j in range(f.h):
            for i in range(f.w):
                if 69 + j + .5 < back(abs(i + .5 - FLAT), ROOF) - .2:
                    f.set(i, j, None)
    roof = RED(.3) + box(5, 12, 20, 200, "char", .5) + chequer(7, 14, 16, 200) + hseam(31, 73) + smudge(15, 28, 10, 18, -1.8) + Paint(roofcut)
    b.box((32 - FLAT, ROOF - 1, 69), (32 + FLAT, ROOF, REAR), None, up=roof, solid=False).facet = "t"

    # ---- the tail: a gangway door in its rubber, tail lamps
    def gable(f):
        for j in range(f.h):
            for i in range(f.w):
                a, y = abs(i + .5 - HALF), ROOF - j - .5
                if y > WALL and a > HALF - (y - WALL) * (HALF - FLAT) / (ROOF - WALL) + .5:
                    f.set(i, j, None)
    end = RED() + band(ROOF) + bolts(y=13, pitch=6) + box(17, 4, 18, 38, "rubber", .6) + door(20, 7, 12, 34) + glazing(23, 11, 6, 8) \
        + light(5, 19, 5, 3, "red", 0) + light(-6, 19, 5, 3, "red", 0) + Paint(gable)
    b.box((32 - HALF, 26, REAR - 1), (32 + HALF, ROOF, REAR), None, south=end, solid=False)
    b.box((6, 14, REAR - 5), (58, 26, REAR), fill("char", .3), south=fill("char", .3) + hazard(0, 2, 12, 8, 4) + hazard(-1, 2, 12, 8, 4), only=("south", "north", "down"))
    coupler(b, REAR, 1, 18), coupler(b, 4, -1, 11, 3)
    # ---- the roof: twin exhaust in a low fairing, one radiator hatch, horns, eyes
    b.box((25, ROOF, 82), (39, ROOF + 4, 98), fill("char", .8), up=fill("rust", -.6) + box(2, 2, 10, 5, "oil", -1) + box(2, 9, 10, 5, "oil", -1))
    top = fill("char", .8) + bolts(x=1, pitch=6) + bolts(x=-2, pitch=6)
    for k in range(3):
        top += Paint(lambda f, k=k: [f.set(i, j, T("ink", 0)) for i in range(f.w) for j in range(f.h) if math.hypot(i + .5 - 12, j + .5 - 13 - 25 * k) < 10.5] and None)
    b.box((20, ROOF, 106), (44, ROOF + 2, 183), fill("char", .3), up=top)
    for k in range(3):
        z = 119 + 25 * k
        f = m.part("fan%d" % k, anim=anim("spin", (32, 0, z), (0, 1, 0), "work", scale=400))
        f.box((22, ROOF + 2, z - 10), (42, ROOF + 3, z + 10), None, up=fan("steel", -.7, 7), solid=False)
    for x in (28, 34):
        b.box((x, ROOF, 75), (x + 2, ROOF + 2, 81), fill("steel", .2))
    for z in (102, 185):
        for x in (18, 44):
            lug(b, x, ROOF - 1, z, "z", s=4)
    for x, d in ((5, "west"), (58, "east")):                     # grab rails: how the driver gets up
        for z in (85, 99):
            b.box((x, 30, z), (x + 1, 55, z + 1), fill("steel", .8), only=(d, "north", "south"), solid=False)
    return m


# ---- the wagon ---------------------------------------------------------------------
def wagon():
    m = Model("cargo-wagon", (2, 5), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    bogie(m, b, 31, "axle_a", (-14, 14), 8), bogie(m, b, 129, "axle_b", (-14, 14), 8)
    b.box((24, 20, 5), (40, 26, 155), fill("char", 0), only=("east", "west", "down"))

    # a fish-belly girder between the bogies carries the weight
    def belly(f):
        for i in range(f.w):
            d = min(12, 4 + min(i, f.w - 1 - i))
            for j in range(d):
                f.set(i, j, T("char", .9 if j == d - 1 else .3))
        bolts(y=2, pitch=6)(f)
    B = Paint(belly)
    for x0, x1, d in ((9, 11, "west"), (53, 55, "east")):
        b.box((x0, 14, 52), (x1, 26, 108), None, solid=False, **{"east": B, "west": B, d: B + text("60T", 22, 5)})
    for z, s, d in ((0, -1, "north"), (155, 1, "south")):
        b.box((7, 15, z), (57, 26, z + 5), fill("char", .1), **{d: fill("char", .3) + hazard(1, 1, 12, 8, 4) + hazard(-2, 1, 12, 8, 4)})
        coupler(b, z if s < 0 else z + 5, s)
    sill = band(38) + pocket(56, 94, y=4, w=10, h=4)
    b.box((6, 26, 0), (58, 38, 160), band(38), up=fill("rust", -.8) + hseam(40, 80, 120) + smudge(26, 80, 40, 90, -.8), down=fill("char", -.8), east=sill, west=sill)
    # tub: heavy riveted plate between pressed posts
    sd = RED() + bolts(y=2, pitch=4) + bolts(y=-3, pitch=4) + run(30, 3, 14) + run(77, 3, 18) + run(119, 3, 12) + smudge(80, 23, 60, 6, -.8)
    ins = fill("rust", -.5) + shade(0, 13, 200, 20, -.7) + vseam(26, 52, 78, 104, 130)
    tw, te = text("W40", 85, 9), text("W40", 59, 9)
    b.box((8, 38, 2), (11, 62, 158), None, west=sd + tw, east=ins), b.box((53, 38, 2), (56, 62, 158), None, east=sd + te, west=ins)
    en = RED() + bolts(y=2, pitch=4) + ribs(14, 3, .8, start=9)
    b.box((11, 38, 2), (53, 62, 5), None, north=en, south=ins), b.box((11, 38, 155), (53, 62, 158), None, south=en, north=ins)
    for x in (8, 53):
        b.box((x, 38, 2), (x + 3, 62, 5), None, north=RED()), b.box((x, 38, 155), (x + 3, 62, 158), None, south=RED())
    for z in (2, 27, 53, 78, 103, 129, 154):
        for x0, x1, d in ((5, 8, "west"), (56, 59, "east")):
            b.box((x0, 37, z), (x1, 62, z + 4), RED(), only=(d, "north", "south", "down"), **{d: RED(.3) + bolts(x=1, pitch=5)})
    rim = RED(.35)
    b.box((4, 62, 0), (12, 65, 160), rim, up=rim + bolts(x=3, pitch=8)), b.box((52, 62, 0), (60, 65, 160), rim, up=rim + bolts(x=3, pitch=8))
    b.box((12, 62, 0), (52, 65, 6), rim), b.box((12, 62, 154), (52, 65, 160), rim)
    for z in (52, 104):
        b.box((11, 55, z), (53, 59, z + 4), fill("char", .3), up=fill("char", .6))
    for z in (28, 128):
        for x in (7, 55):
            lug(b, x, 65, z + 2, "z")
    for x0, z in ((4, 145), (59, 7)):
        b.box((x0, 16, z), (x0 + 1, 62, z + 8), ladder("steel", .3), only=("east", "west"), solid=False)
    return m


def models():
    return [loco(), wagon()]

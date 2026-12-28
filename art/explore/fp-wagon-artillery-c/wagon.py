"""The artillery wagon as a heavy railway gun mount: no hull, no panels, one bare girder
carriage. Two deep riveted beams run the whole length and dip between the bogies; across
the dip lies the ring the approved turret's gun turns on.

At each corner an outrigger lies folded along its beam with a screw jack at its tip.
`progress` does everything that has to be done before firing, together: the outriggers
swing out, the jacks run down to the ground, the barrel's rest folds on to the deck and
the cradle lifts. 0 is travelling, 1 is planted and raised."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import T, _G, add, bolts, box, chequer, fill, frame, h01, hazard, hseam, light, ribs, shade, slots, text
from shapes import FACES, round_cap, sheet, strut, vcyl
from gun import D, FLAT, RING, carriage, gun, shoulder

NAME = "artillery-wagon"
painters.ERA[NAME] = painters.NEW             # army plant that works in dirt: kept painted, few chips, as the turret

ZA, ZB = -5, 187                              # the beams' ends
TOP = ((ZA, 46), (39, 46), (51, 34), (137, 34), (149, 46), (ZB, 46))                # (z, y): the beam's outline, above
BOT = ((ZA, 25), (41, 25), (53, 13), (135, 13), (147, 25), (ZB, 25))                # and below
BEAM = {"west": (8, 16, 10), "east": (48, 56, 53)}                                  # flange from, to; the web's place
AXLES = (8, 32), (155, 179)
RAIL, HEAD, R = (18, 43), 11, 8                                                     # as Field Plant's track
OTHER = {"west": "east", "east": "west"}


def along(pts, z):
    """The outline's height at z."""
    for (a, p), (b, q) in zip(pts, pts[1:]):
        if a <= z <= b:
            return p + (q - p) * (z - a) / (b - a)
    return pts[0][1] if z < pts[0][0] else pts[-1][1]


# ---- the two beams -------------------------------------------------------------------
STIFF = (6, 22, 36, 57, 92, 107, 122, 134, 152, 168, 182)                           # upright stiffeners, z


def big(s, x, y, d=0):
    """Army number: stencil letters at twice the size, as the train's road numbers."""
    def fn(f):
        X = x
        for c in s:
            for j, r in enumerate(_G[c]):
                for i, q in enumerate(r):
                    if q == "#":
                        for k in range(4):
                            a, b = X + 2 * i + k % 2, y + 2 * j + k // 2
                            f.set(a, b, T("stencil", d - .1 - .9 * h01(a, b, 5)))
            X += 8
    return Paint(fn)


def web(d, marks=None):
    """A beam's plate: flange angles with their rivets, stiffeners, stencils, cut to the outline."""
    def fn(f):
        at = lambda i: ZA + i + .5 if d == "west" else ZB - i - .5                  # noqa: E731
        fill("drab", -.1)(f)
        for i in range(f.w):
            z = at(i)
            hi, lo = along(TOP, z), along(BOT, z)
            for j in range(f.h):
                y = 46 - j - .5
                u, v = hi - y, y - lo
                if u < 1 or v < 1:
                    f.set(i, j, None)
                    continue
                if u < 6 or v < 6:                                                  # the angles that hold the flanges
                    add(f, i, j, .35)
                    if 4 <= u < 5 or 4 <= v < 5:
                        add(f, i, j, 1.1 if int(z) % 4 == 1 else -.9 if int(z) % 4 == (2 if d == "west" else 0) and v < 5 else 0)
                elif u < 7:
                    add(f, i, j, -1.0)
                for s in STIFF:
                    k = z - s if d == "west" else s - z
                    if 5 <= u and 5 <= v or u >= 3 and v >= 3 and abs(k) < 2:
                        if -2 < k < 0:
                            add(f, i, j, .9)
                        elif 0 < k < 1:
                            add(f, i, j, .2)
                        elif 1 < k < 2:
                            add(f, i, j, -1.5)
        if marks:
            marks(lambda z, w=0: round(z - ZA) if d == "west" else round(ZB - z - w))(f)
    return Paint(fn)


def slab(b, xs, p, q, t, over, **kw):
    """A plate t thick from outline point p to q (z, y), lying under the line or, `over`, on it."""
    (z0, y0), (z1, y1) = p, q
    lo, hi = (y0, y0 + t) if over else (y0 - t, y0)
    L, a = round(math.hypot(z1 - z0, y1 - y0)), -math.degrees(math.atan2(y1 - y0, z1 - z0))
    return b.box((xs[0], lo, z0), (xs[1], hi, z0 + L), None, rot=("x", a, (xs[0], y0, z0)) if y0 != y1 else None, **kw)


def beams(b):
    fl = fill("drab", .4) + bolts(x=1, pitch=4) + bolts(x=-2, pitch=4)
    edge = fill("drab", .6)
    for d, (x0, x1, xw) in BEAM.items():
        inn = OTHER[d]
        mk = lambda S: big("R-12", S(59, 31), 18) + text("98T", S(110, 11), 21)       # noqa: E731
        w = b.box((xw, 13, ZA), (xw + 1, 46, ZB), None, solid=False, **{d: web(d, mk), inn: web(inn)})
        w.facet, w.clean = "lrtb", True
        for pts, over in ((TOP, False), (BOT, True)):
            for k, (p, q) in enumerate(zip(pts, pts[1:])):
                lv = p[1] == q[1]
                slab(b, (x0, x1), p, q, 3, over, up=fl)
                if lv and (k == 2) != over:                                         # run on under the slope, to close the corner
                    p, q = (p[0] - 2 * (k > 0), p[1]), (q[0] + 2 * (k < 4), q[1])
                slab(b, (x0, x1), p, q, 3, over, **({d: edge} if over else {d: edge, inn: edge})).raw = True
    # Between them: a deck two pixels down at each end, and over the dip nothing but bracing, with the track below.
    g = fill("char", -.2) + chequer()
    b.box((16, 43, ZA), (48, 44, 39), None, up=g), b.box((16, 43, 149), (48, 44, ZB), None, up=g)
    b.box((16, 31, 137), (48, 32, 154), None, up=g, rot=("x", -45, (16, 34, 137)))
    cross = fill("char", .3) + bolts(y=1, pitch=5)
    b.box((16, 26, 38), (48, 44, 39), None, south=fill("char", -.6) + ribs(8, 1, .6))
    for z in (52, 84):
        b.box((16, 24, z), (48, 33, z + 4), cross, up=fill("char", .8) + bolts(y=1, pitch=5), only=("up", "north", "south"))
    for s, y in (1, 30), (-1, 29):                                                  # flat bars, corner to corner
        L = math.hypot(32, 28)
        u = (32 * s / L, 0, 28 / L)
        sheet(b, (32, y, 70), (-u[2], 0, u[0]), u, 4, round(L), fill("char", .5) + shade(0, 0, 1, 60, .5))
    # headstocks
    for z0, z1, d, lamp in ((ZA - 3, ZA, "north", "sodium"), (ZB, ZB + 3, "south", "red")):
        h = D + frame("drab", .4, 1) + bolts(y=2, pitch=6) + bolts(y=-3, pitch=6) + text("R-12", 17, 6)
        for x in (5, -6):                                                           # hooded convoy lamps, a slit each
            h += box(x, 6, 6, 5, "char", .2) + box(x, 8, 6, 2, "ink") + light(x + (1 if x > 0 else -1), 9, 4, 1, lamp, 0)
        for x in (13, -14):                                                         # towing eyes
            h += box(x, -5, 4, 4, "char", .8) + box(x + (1 if x > 0 else -1), -4, 2, 2, "ink")
        b.box((8, 25, z0), (56, 46, z1), D, up=fill("drab", .5), only=("up", *FLAT), **{d: h})


# ---- running gear, as the approved train's --------------------------------------------
def disc(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            f.set(x, y, None if r > c + .1 else T("steel", .6) if r > c - 1.4 else T("char", -.8 if r > c - 3 else .3 if r > 2.5 else 1.2))


def bogie(m, b, zs, name):
    for i, q in enumerate(zs):
        a = m.part("%s%d" % (name, i), anim=anim("spin", (32, HEAD + R, q), (1, 0, 0), "travel", scale=-360))
        for x in RAIL:
            a.box((x, HEAD, q - R), (x + 3, HEAD + 2 * R, q + R), None, east=Paint(disc), west=Paint(disc), solid=False).facet = "lrtb"
        a.box((21, HEAD + R - 2, q - 2), (43, HEAD + R + 2, q + 2), fill("steel", -1.6), only=("up", "down", "north", "south"))
    lo, hi = zs[0] - 8, zs[-1] + 8
    for x0, x1, o in ((11, 15, "west"), (49, 53, "east")):
        beam = fill("iron", .4) + shade(0, 0, 200, 1, .9) + shade(0, 5, 200, 1, -.9) + bolts(y=2, pitch=6, start=2)
        b.box((x0, 18, lo), (x1, 25, hi), fill("iron", -.4), only=(o, "north", "south"), **{o: beam})
        for q in zs:
            ab = fill("iron", .6) + frame("iron", .4, 1) + box(3, 3, 4, 4, "char", -.4) + box(4, 4, 2, 2, "steel", 0)
            b.box((x0 - 1, 13, q - 5), (x1 + 1, 22, q + 5), fill("iron", -.3), only=(o, "north", "south"), **{o: ab})
        c = sum(zs) // 2
        b.box((x0 + (o == "west"), 13, c - 4), (x1 - (o == "east"), 18, c + 4), None, only=(o,), **{o: fill("steel", -1) + slots((.9, -1.5))})


def coupler(b, z, d, reach):
    """The train's coupler on a drawbar as long as this wagon's square end needs."""
    k = lambda a, c: (min(z + d * a, z + d * c), max(z + d * a, z + d * c))                    # noqa: E731
    a, c = k(-9, reach - 6)
    b.box((29, 19, a), (35, 24, c), fill("char", .1), only=("up", "east", "west"))
    a, c = k(reach - 6, reach)
    e = "north" if d < 0 else "south"
    b.box((28, 17, a), (36, 25, c), fill("char", .6), only=("up", *FLAT), **{e: fill("char", .6) + frame("char", .9, 1) + box(2, 0, 4, 8, "ink", 0) + box(2, 2, 2, 4, "steel", .2)})


# ---- what plants it ------------------------------------------------------------------
REACH, OUT, DROP = 27, 60, 18                 # hinge to jack; degrees out; the jack's run


def outrigger(m, s, z, d):
    """One leg: a box arm hinged on the beam, a screw jack in a sleeve at its tip. s: -1 west,
    1 east; d: -1 folds forward, 1 back."""
    side = "west" if s < 0 else "east"
    n = "outrigger_" + ("front" if d < 0 else "rear") + ("_l" if s < 0 else "_r")
    X = lambda a, c: (32 + a, 32 + c) if s > 0 else (32 - c, 32 - a)                 # noqa: E731
    Z = lambda a, c: (z + a, z + c) if d > 0 else (z - c, z - a)                     # noqa: E731
    p = m.part(n, anim=anim("swing", (32 + 27 * s, 0, z), (0, 1, 0), "progress", scale=OUT * s * d))
    (x0, x1), (z0, z1) = X(24, 30), Z(-3, REACH - 4)
    arm = fill("drab", .2) + shade(0, 0, 60, 1, .8) + shade(0, 1, 60, 1, -.9) + shade(0, -2, 60, 1, .5) + shade(0, -1, 60, 1, -.7)
    p.box((x0, 31, z0), (x1, 39, z1), arm, up=fill("drab", .6) + bolts(x=2, pitch=6), down=fill("drab", -.8), only=("up", "down", "east", "west"))
    (x0, x1), (z0, z1) = X(24, 32), Z(REACH - 4, REACH + 4)
    sl = D + hseam(3) + bolts(y=1, pitch=5) + hazard(0, -1, 8, 5, 3)
    p.box((x0, 22, z0), (x1, 43, z1), sl, up=fill("drab", .7) + box(None, None, 4, 4, "ink"), only=FACES)
    j = m.part(n + "_jack", parent=n, anim=anim("slide", (0, 0, 0), (0, -1, 0), "progress", scale=DROP))
    (x0, x1), (z0, z1) = X(26, 30), Z(REACH - 2, REACH + 2)
    j.box((x0, 21, z0), (x1, 41, z1), fill("steel", .2) + slots((.7, -1.2)), only=FLAT)
    (x0, x1), (z0, z1) = X(23, 33), Z(REACH - 5, REACH + 5)
    j.box((x0, 18, z0), (x1, 21, z1), fill("char", .3), up=fill("char", .7) + bolts(y=1, pitch=7), only=FACES)


def rest(m):
    """The barrel's travelling rest: a frame hinged on the front deck, a padded saddle a pixel under the barrel."""
    p = m.part("rest", anim=anim("swing", (32, 46, 23), (1, 0, 0), "progress", scale=-86))
    e = D + frame("drab", .5, 1)
    for x0, x1 in ((19, 28), (45, 36)):
        strut(p, "z", (21, 25), (45, x0), (71, x1), e, 4).paint.update(up=None, down=None)
    p.box((23, 70, 20), (41, 76, 26), D + bolts(y=1, pitch=4), up=fill("rubber", .4) + frame("drab", .5, 1), down=fill("drab", -.8))


# ---- the loading platform --------------------------------------------------------------
LOWER = ((0, "down"), (45, "down"), (45, "west"))                                   # what a shell lying in the cradle hides


def shell(b, c, z0, skip):
    """The turret's shell in fewer faces: base and band south, fuze north."""
    y, x = c
    tone = lambda k: ("safety", .2) if k in (2, 3) else ("steel", -.6) if k == 17 else ("copper", 1.2 if k == 14 else .3) if 13 <= k <= 15 else ("graphite", 2)      # noqa: E731
    lay = Paint(lambda f: [f.set(i, j, T(*tone(j if f.h == 18 else 17 - i))) for j in range(f.h) for i in range(f.w)] and None)
    west = Paint(lambda f: [f.set(i, j, T(*tone(i))) for j in range(f.h) for i in range(f.w)] and None)
    under = Paint(lambda f: [f.set(i, j, T(*tone(17 - j))) for j in range(f.h) for i in range(f.w)] and None)
    for a in (0, 45):
        for dy, dx, fs in ((4, 2, ("up", "down")), (2, 4, ("east", "west"))):
            q = b.box((x - dx, y - dy, z0 + 8), (x + dx, y + dy, z0 + 26), lay, only=[f for f in fs if (a, f) not in skip], solid=False, rot=("z", a, (x, y, z0)),
                      down=under if "down" in fs else None, west=west if "west" in fs else None)
            q.facet = "lr" if dy == 4 else "tb"
    shoulder(b, "z", c, z0 + 4, z0 + 8, skip)
    b.box((x - 2, y - 2, z0), (x + 2, y + 2, z0 + 4), fill("steel", .7), north=fill("steel", .4), only=("up", "north", "east", "west"), solid=False)
    for z, r, d, p in ((z0 + 25, 4, "south", fill("steel", -.4) + box(None, None, 2, 2, "char", 0)), (z0 + 8, 4, "north", fill("graphite", 1)), (z0 + 4, 3, "north", fill("graphite", 1))):
        b.box((x - r, y - r, z), (x + r, y + r, z + 1), None, solid=False, **{d: round_cap(p, r + .2, 8)}).facet = "lrtb"


def platform(b):
    """Behind the gun: the ready shells in their cradle, noses to the breech."""
    rail = D + bolts(y=1, pitch=5) + shade(0, -1, 60, 1, -.8)
    b.box((21, 44, 168), (43, 52, 186), rail, up=fill("drab", .4) + frame("drab", .7, 1), only=FACES).clean = True
    for c, z, skip in ((53, 28), 161, LOWER), ((53, 36), 161, LOWER), ((60, 32), 162, LOWER[:1]):
        shell(b, c, z, skip)


def bed(f):
    """Round the turntable: the rail its rollers run on."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            a, e = x + .5 - c, y + .5 - c
            r = max(a * math.sin(math.tau * k / 16) + e * math.cos(math.tau * k / 16) for k in range(16))
            f.set(x, y, T("char", .9) if r > c - 1.3 else T("char", -.6) if r > c - 2.3 else T("steel", 1) if r > c - 4 else T("ink", 0))


def girdle(f):
    """The ring girder unrolled, bolted up from eight sections."""
    fill("char", .1)(f)
    for x in range(f.w):
        for y, k in ((0, 1.1), (1, .3), (f.h - 1, -.6)):
            add(f, x, y, k)
        if x % 20 in (9, 10):
            for y in range(1, f.h):
                f.set(x, y, T("char", 1.1 if x % 20 == 9 else -1.4))


def wagon():
    m = Model(NAME, (2, 6), "none", res=32, contact=0, overhang=True, pose={"aim": 0, "progress": 0, "work": 0})
    b = m.part("body")
    bogie(m, b, AXLES[0], "axle_a"), bogie(m, b, AXLES[1], "axle_b")
    beams(b)
    vcyl(b, (32, RING), 25, 33, 39, Paint(girdle), Paint(bed), rim=False)
    platform(b)
    coupler(b, ZA - 3, -1, 25), coupler(b, ZB + 3, 1, 9)
    for s in (-1, 1):
        outrigger(m, s, 37, -1), outrigger(m, s, 151, 1)
    rest(m)
    carriage(m)
    gun(m)
    for p in m.parts:
        if p.name in ("carriage", "cradle", "barrel"):
            for q in p.boxes:
                q.clean = True
    return m


def models():
    return [wagon()]

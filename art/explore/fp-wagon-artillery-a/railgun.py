"""The artillery wagon as an army vehicle: the approved turret's gun on an armoured flat car.

A tank's way of building, stretched to six tiles: skirts over the wheels, a sloped
shoulder above them, a low non-slip deck, an armoured crew compartment behind one
long front plate, and an ammunition box under the breech. A screw jack stands at each
corner; the sloping plates die into the jacks, so no armour edge is a cut-out stair.
From the train it keeps only the length, the coupler, the wheels and the slant of its
front plate, which lies parallel to the tail of whatever is ahead.

The gun is written in the turret's own coordinates and moved into place by `Moved`:
(16, 14, -64) back from the wagon's. Parts, parents and drivers are the turret's;
`progress` lifts the cradle, 0 level for travelling, 1 the turret's own 32 degrees."""
import math
from contextlib import contextmanager
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import (_G, NOTHING, T, add, bolts, box, canvas, chequer, door as leaf, fill, frame, h01, hazard, hseam, light, louvre, recess, ribs, shade, slots, text, vseam)
from shapes import FACES, bar, hcyl, lamp, lug, round_cap, strut, vcyl
from bar import HEAD, R, RAIL, coupler, cut, dark, disc, face, obox, plate as tack, unit

NAME = "artillery-wagon"
painters.PAINT.add("drab")
painters.ERA[NAME] = painters.NEW             # as the turret and the tank: works in dirt, kept painted
RING = 112                                    # the gun turns here, 16 behind the wagon's middle
BY = (-16, 14, RING - 48)                     # from the turret's coordinates to the wagon's

C = (48, 48)
AX, TZ, ELEV = 66, 44, 32                     # the turret's trunnion and elevation
FL = 30                                       # the carriage floor; the turret's is 27
D = fill("drab")
DK = fill("char", .2)
FLAT = ("north", "south", "east", "west")


class Moved:
    """A part that takes the turret's coordinates."""

    def __init__(self, part, by=BY):
        self.p, self.by = part, by

    def to(self, q):
        return tuple(a + b for a, b in zip(q, self.by))

    @property
    def boxes(self):
        return self.p.boxes

    def box(self, lo, hi, paint, rot=None, **kw):
        if rot:
            rot = (rot[0], rot[1], self.to(rot[2]) if len(rot) > 2 and rot[2] else None)
        return self.p.box(self.to(lo), self.to(hi), paint, rot=rot, **kw)

    @contextmanager
    def rotated(self, axis, angle, pivot):
        with self.p.rotated(axis, angle, self.to(pivot)):
            yield self


# ---- the turret's gun ----------------------------------------------------------------
def shell(b, axis, c, a0, nose=1, under=False):
    """The turret's shell: base, copper driving band, painted body, bare fuze. 26 long, 8 across."""
    def lay(z0, z1, r, tone):
        lo, hi = (a0 + z0, a0 + z1) if nose > 0 else (a0 + 26 - z1, a0 + 26 - z0)
        hcyl(b, axis, c, r, lo, hi, lambda a: tone(z0 + a if nose > 0 else z1 - 1 - a), n=8, under=under)
        if r <= 4:
            b.boxes.pop()
    lay(0, 17, 4, lambda a: ("copper", 1.2 if a == 4 else .3) if 3 <= a < 6 else ("steel", -.6) if a < 1 else ("safety", .2) if 14 <= a < 16 else ("graphite", 2))
    lay(17, 22, 3, lambda a: ("graphite", 2.1))
    lay(22, 26, 2, lambda a: ("steel", .8 if a < 25 else 0))
    back, front = {"x": ("west", "east"), "z": ("north", "south")}[axis][::nose]
    y, q = c
    for z, r, d, p in ((0, 4, back, fill("steel", -.4) + box(None, None, 2, 2, "char", 0)), (16, 4, front, fill("graphite", 1)), (21, 3, front, fill("graphite", 1)), (25, 2, front, fill("steel", .4))):
        k = a0 + z if nose > 0 else a0 + 25 - z
        lo, hi = ((k, y - r, q - r), (k + 1, y + r, q + r)) if axis == "x" else ((q - r, y - r, k), (q + r, y + r, k + 1))
        b.box(lo, hi, None, solid=False, **{d: round_cap(p, r + .2, 8)}).facet = "lrtb"


def inside(z, y):
    lim = 41 + (z - 13) * 34 / 21 if z < 34 else 75 if z < 54 else 75 - (z - 54) * 34 / 35
    return y < lim


def web(east, d=0, mark=None):
    """One girder's plate, cut to its outline; stiffeners, rivets, stencils."""
    def fn(f):
        (fill("drab", d) + (mark or NOTHING))(f)
        for i in range(f.w):
            z = 13 + (f.w - 1 - i if east else i) + .5
            for j in range(f.h):
                y = 75 - j - .5
                if not inside(z, y):
                    f.set(i, j, None)
                    continue
                k = int(z) % 15
                if k == 9:
                    add(f, i, j, .9)
                elif k == 10:
                    add(f, i, j, .3)
                elif k == (11 if not east else 8):
                    add(f, i, j, -1.3)
                elif k in (7, 12) and j % 4 == 1:
                    add(f, i, j, .9)
    return Paint(fn)


def girder(t, x, out):
    """A fish-bellied plate girder, 7 across the flanges."""
    e = out == "east"
    marks = NOTHING if e else text("64T", 57, 35)
    sides = {out: web(e, 0, marks), "west" if e else "east": web(not e, -1)}
    t.box((x + 2, FL, 13), (x + 5, 75, 89), None, solid=False, **sides).facet = "lrtb"
    fl = fill("drab", .4) + bolts(x=1, pitch=4) + bolts(x=-2, pitch=4)
    ed = fill("drab", .5)
    t.box((x, FL, 13), (x + 7, FL + 4, 89), ed, up=fl, down=fill("drab", -.6), only=("up", "down", "east", "west"))
    for a, b in (((41, 14), (75, 35)), ((41, 88), (75, 53))):
        strut(t, "x", (x, x + 7), a, b, ed, 3).paint.update(north=fl, south=fl, down=None, up=None)
    t.box((x - 1, 74, 33), (x + 8, 77, 55), ed, up=fl, only=FACES)
    t.box((x - 1, FL, 11), (x + 8, 42, 14), ed, north=fl, down=fill("drab", -.6)), t.box((x - 1, FL, 87), (x + 8, 42, 90), ed, south=fl + hazard(0, -1, 9, 6), down=fill("drab", -.6))
    lug(t, x + 2, 77, 44, "z", "char", 1)
    b0, b1 = (x + 4, x + 11) if e else (x - 4, x + 3)
    cap = fill("char", .6) + box(None, None, 6, 6, "steel", .4) + box(None, None, 2, 2, "ink")
    hcyl(t, "x", (AX, TZ), 7, b0, b1, lambda k: ("char", .7), (None, cap) if e else (cap, None), n=8)


def slit(x, y, w):
    """Vision blocks behind an armoured visor: a hood, a dark slot, dim lit glass."""
    def fn(f):
        X = x
        for i in range(X - 1, X + w + 1):
            f.set(i, y - 2, T("drab", 1.2)), f.set(i, y - 1, T("drab", .5)), f.set(i, y + 4, T("drab", .9))
            for j in range(4):
                f.set(i, y + j, T("ink", 0))
        for i in range(X, X + w):
            if (i - X) % 6 != 5:
                f.set(i, y + 1, ("cold", 2, 1)), f.set(i, y + 2, ("cold", 4 if (i - X) % 6 == 1 else 3, 1))
    return Paint(fn)


def race(f):
    """The turntable's edge: rollers in a dark race under a drab rim."""
    for x in range(f.w):
        for y in range(f.h):
            f.set(x, y, T("drab", .3 + (.6 if y == 0 else -1.2 if y == 2 else 0)) if y < 3
                  else T("steel", (.2, 1, .2, -.8)[x % 7]) if x % 7 < 4 else T("ink", 0))


def carriage(m):
    t = Moved(m.part("carriage", anim=anim("swing", (32, 0, RING), (0, -1, 0), "aim", scale=360)))
    vcyl(t, C, 25, 22, FL, Paint(race), fill("char", .5) + chequer(), rim=False)
    under = fill("char", -.8)
    t.box((34, FL - 1, 14), (62, FL + 1, 89), None, up=fill("char", .5) + chequer(), down=under)
    girder(t, 27, "west"), girder(t, 62, "east")
    t.box((34, FL, 14), (62, 39, 19), D + frame("drab", .3, 1) + bolts(y=2, pitch=5), only=("north", "south", "up"))
    t.box((34, FL, 83), (62, 39, 89), D, up=fill("drab", .5) + bolts(y=1, pitch=6), only=("north", "south", "up"), south=D + bolts(y=1, pitch=5) + hazard(0, -1, 28, 6))
    vcyl(t, (48, 24), 5, FL, 50, D + hseam(3, 18) + bolts(y=1, pitch=3), fill("char", .6), n=8, rim=False)      # the elevating ram
    vcyl(t, (48, 24), 2, 50, 66, fill("stainless", .8), None, n=8)
    # the layer's cab, two thirds the turret's width: the train's loading gauge
    k = D + bolts(y=1, pitch=5) + shade(0, 4, 40, 1, -.8)
    t.box((69, FL, 32), (78, 58, 58), k, down=under, only=("up", "down", *FLAT[:3]), up=fill("drab", .5) + frame("drab", .9, 1),
          east=k + slit(4, 8, 17) + text("F2", 4, 19) + leaf(-13, 5, 11, 22) + slit(16, 8, 5), north=k + slit(2, 8, 5), south=k + louvre(2, 14, 5, 9))
    t.box((71, 58, 36), (76, 65, 44), DK, up=fill("char", .8), north=fill("ink", 0) + frame("char", .8, 1) + light(2, 2, 1, 2, "cold", 4), only=FACES)
    lamp(t, (73, 58, 53), (75, 61, 55), "amber", 0)
    # power pack the other side
    q = D + frame("drab", .3, 1)
    t.box((18, FL, 34), (27, 47, 62), q, west=q + louvre(3, 4, 12, 9) + recess(17, 4, 8, 9, None, -.3), up=fill("char", 0) + frame("drab", .6, 1), down=under, only=("up", "down", "north", "south", "west"))
    # the davit on the tail
    t.box((62, FL + 4, 74), (75, 35, 82), DK + bolts(y=1, pitch=5), up=fill("char", .6), down=under, only=("up", "down", "north", "south", "east"))
    t.box((69, 34, 75), (74, 88, 80), D + hseam(20, 40) + frame("drab", .3, 1), up=fill("drab", .8), only=FACES)
    with t.rotated("y", 30, (71.5, 82, 77.5)):
        t.box((40, 81, 75), (69, 86, 80), D + bolts(y=1, pitch=5) + hazard(0, 0, 4, 5, 2), up=fill("drab", .7), only=("up", "down", "north", "south", "west"))
        t.box((44, 77, 74), (51, 83, 81), fill("char", .6), only=("down", *FLAT))
    bar(t, (71, 60, 77), (57, 81, 85), fill("steel", 0), 2)
    t.box((50, 70, 89), (51, 78, 90), None, only=FLAT, side=Paint(lambda f: [f.set(0, y, T("steel", .8 if y % 2 else -1)) for y in range(f.h)] and None))
    shell(t, "x", (66, 89), 38, under=True)
    return t


def gun(m):
    g = Moved(m.part("cradle", parent="carriage", anim=anim("swing", (32, AX + BY[1], TZ + BY[2]), (1, 0, 0), "progress", scale=ELEV)))
    side = D + hseam(3) + bolts(y=1, pitch=5) + bolts(y=-3, pitch=5) + shade(0, -2, 60, 2, -.9)
    g.box((36, 53, 12), (60, 66, 60), side, up=fill("ink", 1) + frame("drab", .7, 2), east=side + text("380", -16, 5), west=side + text("380", 6, 5), down=fill("drab", -1), north=D + frame("drab", .4, 1), south=D + frame("drab", .3, 1))
    for x in (42, 54):                                        # recuperators over the gun
        hcyl(g, "z", (81, x), 4, 8, 58, lambda k: ("char", .9) if k in (2, 3, 46, 47) else ("drab", .3), (fill("char", .5) + box(None, None, 2, 2, "steel", 1), fill("char", .3) + box(None, None, 2, 2, "steel", 1)), n=8)
    for z in (13, 50):
        g.box((36, 66, z), (60, 79, z + 5), D + bolts(y=1, pitch=4), only=FACES)
    r = Moved(m.part("barrel", parent="cradle", anim=anim("slide", (0, 0, 0), (0, 0, 1), "work", scale=9, rate=4, wave="tri")))
    c = (AX, 48)
    hcyl(r, "z", c, 10, -2, 62, lambda k: ("char", 1 if k < 2 else -1 if k == 2 else .5) if k < 5 else ("steel", 1.1 if k < 14 else -.4), (fill("char", .4), None), n=16)
    r.boxes.pop()
    hcyl(r, "z", c, 7, -74, -2, lambda k: ("char", 1.5 if k in (22, 23, 46, 47, 68, 69) else -.9 if k in (24, 48, 70) else .6) if k > 16 else ("steel", -1.4), n=8)

    def port(f):
        (fill("char", .7) + shade(0, 0, 30, 1, .8) + shade(0, -1, 30, 1, -.8))(f)
        for x in (3, 11):
            f.rect(x, 3, 5, f.h - 6, None)
            for j in range(3, f.h - 3):
                add(f, x - 1, j, .7), add(f, x + 5, j, -.7)
    def muzzle(f):
        """The brake's front: the tube's end drawn on it, flush, with the bore in the middle."""
        (fill("char", 1.1) + frame("char", 1.5, 1))(f)
        for y in range(f.h):
            for x in range(f.w):
                r = max(abs(a * math.cos(t) + c * math.sin(t)) for a, c in ((x + .5 - f.w / 2, y + .5 - f.h / 2),) for t in (0, math.pi / 4, math.pi / 2, 3 * math.pi / 4))
                if r < 6.7:
                    f.set(x, y, T("ink", 0) if math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) < 4.4 else T("steel", .4))
    vents = fill("char", 1) + shade(3, 0, 16, 40, -.4) + box(5, 3, 12, 2, "ink") + box(5, 11, 12, 2, "ink")
    r.box((37, 58, -75), (59, 74, -57), Paint(port), up=vents, down=fill("char", -.4), north=Paint(muzzle), south=fill("char", .2), only=("up", "down", *FLAT), solid=False)
    for lo, hi, d in (((37, 59, -74), (59, 60, -58), "up"), ((37, 72, -74), (59, 73, -58), "down"), ((37, 58, -74), (59, 74, -73), "south"), ((37, 58, -59), (59, 74, -58), "north")):
        r.box(lo, hi, fill("ink", 0) if d in ("up", "down") else fill("char", -1.6), only=(d,), solid=False).raw = True
    e = fill("char", .3) + frame("char", .8, 1)
    r.box((36, 54, 62), (60, 78, 80), e + bolts(y=2, pitch=5) + vseam(6), up=fill("char", .7) + hseam(5) + bolts(y=2, pitch=5),
          south=e + box(None, None, 14, 14, "steel", -.2) + frame("char", .8, 1) + box(None, None, 8, 8, "steel", .8) + box(None, None, 3, 3, "ink") + box(3, 3, 2, 18, "steel", .5))
    r.box((60, 62, 66), (66, 70, 76), fill("steel", 0) + hseam(3), only=FACES)


# ---- the hull ------------------------------------------------------------------------
DECK, ROOF = 36, 58                           # the low deck; the crew compartment's roof
SK, SH = (31, 26), (25, DECK)                 # the shoulder: from the skirt's top edge in to the deck (half width, height)
Z0, Z1 = -1, 175                              # the sides run between the corner jacks
F0 = -16                                      # the front plate, where the train's cuts start
AXLES = (16, 42, 144, 170)


def undercarriage(m, b):
    """The train's wheels in two plain frames; the skirts hide the rest."""
    for i, q in enumerate(AXLES):
        a = m.part("axle_%s%d" % ("ab"[i // 2], i % 2), anim=anim("spin", (32, HEAD + R, q), (1, 0, 0), "travel", scale=-360))
        for x in RAIL:
            a.box((x, HEAD, q - R), (x + 3, HEAD + 2 * R, q + R), None, east=Paint(disc), west=Paint(disc), solid=False).facet = "lrtb"
        a.box((21, HEAD + R - 2, q - 2), (43, HEAD + R + 2, q + 2), fill("steel", -1.6), only=("north", "south"))
    for q in (16, 144):
        def side(f):
            """A deep beam, two axle boxes and a pair of coils; clear between them."""
            f.rect(0, 0, f.w, 6, T("char", .3)), f.rect(0, 0, f.w, 1, T("char", 1)), f.rect(0, 5, f.w, 1, T("char", -.7))
            for c in (8, 34):
                f.rect(c - 5, 2, 10, 9, T("char", .9)), f.rect(c - 4, 3, 8, 7, T("char", 0)), f.rect(c - 2, 5, 4, 4, T("steel", -.2)), f.rect(c - 1, 6, 2, 2, T("ink", 0))
            for y in range(6, 11):
                f.rect(17, y, 3, 1, T("steel", (.5, -1.4)[y % 2])), f.rect(22, y, 3, 1, T("steel", (.5, -1.4)[y % 2]))
        b.box((11, 13, q - 8), (53, 24, q + 34), dark(-.8), only=FLAT, east=Paint(side), west=Paint(side), solid=False)
    b.box((13, 20, -10), (51, 30, 184), None, only=("east", "west"), side=dark(-1.4))
    b.box((13, 14, -10), (51, 30, 184), None, only=("north", "south"), side=dark(-1.4))       # nothing shows through from the ends


def skirt(right):
    """Bolt-on plates hung from the shoulder, one joint every 22; the tank's stencils and slots."""
    q = D + bolts(y=1, pitch=6, start=3) + shade(0, -1, 200, 1, -.9)
    for k in range(1, 8):
        q += vseam(22 * k)
    for k in range(8):
        q += box(3 + 22 * k, -3, 4, 1, "ink") + box(15 + 22 * k, -3, 4, 1, "ink")
    return q + (text("RG-31", 135, 3) + text("98T", 26, 3) if right else text("RG-31", 24, 3) + text("98T", 137, 3))


def jack(b, x, z):
    """A screw jack at a corner, wound up for the road: foot, post, bright thread."""
    b.box((x - 7, 11, z - 7), (x + 7, 14, z + 7), dark(.3), up=dark(.7) + bolts(y=0, pitch=4), only=FACES)
    p = D + frame("drab", .5, 1) + hseam(6) + bolts(y=8, pitch=4) + box(None, -6, 4, 4, "ink")
    b.box((x - 6, 14, z - 6), (x + 6, DECK, z + 6), p, up=fill("drab", .6) + box(None, None, 8, 8, "ink"), only=FACES)
    b.box((x - 2, DECK, z - 2), (x + 2, DECK + 5, z + 2), fill("steel", 0) + slots((.6, -1.2)), up=fill("steel", .8), only=FACES)


def cheek(right):
    """The crew compartment's side: cut to the slope of its front and rear plates."""
    def fn(f):
        (D + bolts(y=1, pitch=6) + shade(0, 20, 80, 2, -.8))(f)
        X = (lambda z, w=0: f.w - (z + 14) - w) if right else (lambda z, w=0: z + 14)      # noqa: E731
        slit(X(8, 11), 6, 11)(f)
        leaf(X(41, 12), 3, 12, 17)(f)
        big("31", X(23, 14), 5)(f)
        for j in range(f.h):
            y = ROOF - j - .5
            for i in range(f.w):
                z = (f.w - 1 - i if right else i) - 14 + .5
                if z < cut(F0, y) + 1 or z > 62 - 6 * max(0, y - DECK) / 22 - 1:
                    f.set(i, j, None)
    return Paint(fn)


def big(s, x, y):
    """The wagon's number, stencilled at twice the size."""
    def fn(f):
        for n, c in enumerate(s):
            for j, row in enumerate(_G[c]):
                for i, q in enumerate(row):
                    if q == "#":
                        for a in range(4):
                            X, Y = x + 8 * n + 2 * i + a % 2, y + 2 * j + a // 2
                            f.set(X, Y, T("stencil", -.2 - 1.0 * h01(X, Y, 5)))
    return Paint(fn)


def rope(d=0):
    return Paint(lambda f: [f.set(x, y, T("steel", d - 1 + (.9 if (x + y) % 3 == 0 else -.7 if (x + y) % 3 == 1 else 0))) for y in range(f.h) for x in range(f.w)] and None)


def net(d=0):
    """A camouflage net, rolled: big soft blotches, a knotted mesh, two dark straps."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = h01((x + 2 * (y // 4)) // 5, y // 4, 11)
                t = "canvas" if k < .4 else "drab" if k < .7 else "char"
                f.set(x, y, T(t, d + (.2 if t != "char" else 1.1) + (.5 if (x + y) % 3 == 0 else -.4) + (.5 if y == 0 else -.8 if y == f.h - 1 else 0)))
                if f.w > 20 and min(abs(x - 9), abs(x - f.w + 10)) < 2:
                    f.set(x, y, T("char", .2 + (.8 if y == 0 else 0)))
    return Paint(fn)


def timber(end=False):
    """Packing for the jacks' feet: a squared baulk, two straps."""
    def fn(f):
        n, w = max(f.w, f.h), min(f.w, f.h)
        for y in range(f.h):
            for x in range(f.w):
                k, a = (x, y) if f.w >= f.h else (y, x)
                f.set(x, y, T("char", .5) if n > 9 and k % 34 in (9, 10, 11) else T("crate", (.5 if a == 0 else -.2 if a < w - 1 else -.9) + 1.3 * (h01(a, k // 11, 4) - .5)))
    return Paint(fn)


def hull(m):
    b = m.part("body")
    undercarriage(m, b)
    coupler(b, F0 - 1, -1), coupler(b, 183, 1)
    for x in (6, 58):
        for z in (-7, 181):
            jack(b, x, z)
    tread = fill("drab", -.9) + chequer()
    for s in (-1, 1):
        r = s > 0
        x0, x1, o = (61, 63, "east") if r else (1, 3, "west")
        b.box((x0, 18, Z0), (x1, 27, Z1), None, only=(o, "down"), down=fill("drab", -1), **{o: skirt(r)})
        tack(b, s, SK, SH, Z0, Z1, 0, 12, 0, fill("drab", .1) + bolts(y=2, pitch=6) + bolts(y=-3, pitch=6) + vseam(44, 88, 132))
        # tool lockers low between the bogies
        x0, x1 = (56, 64) if r else (0, 8)
        lk = D + frame("drab", .5, 1) + vseam(30) + hseam(3)
        for k in (5, 21, 35, 51):
            lk += box(k, 2, 3, 3, "steel", -.1)
        b.box((x0, 12, 63), (x1, 24, 123), lk, up=fill("drab", .4), only=("up", "north", "south", o))
    b.box((7, DECK - 1, Z0), (57, DECK, 187), None, up=tread + frame("drab", .2, 1))
    # the crew compartment: one long front plate, cheeks, a roof, a rear plate
    front = D + bolts(x=1, pitch=6) + bolts(x=-2, pitch=6) + hseam(24) + slit(5, 6, 11) + slit(26, 6, 11) + big("31", 14, 26) + shade(0, -4, 60, 4, -.6)
    for x in (4, 31):
        front += box(x, 30, 7, 6, "drab", .7) + box(x + 1, 31, 5, 4, "ink", 0) + light(x + 2, 32, 3, 2, "sodium", 1)
    face(b, F0, 22, ROOF, 11, 53, 0, front, d=3, only=("south", "east", "west", "up"), east=fill("drab", .4), west=fill("drab", .4), up=fill("drab", .7))
    b.box((12, 24, -14), (13, ROOF, 62), None, west=cheek(False)), b.box((51, 24, -14), (52, ROOF, 62), None, east=cheek(True))
    b.box((12, ROOF - 1, 8), (52, ROOF, 57), None, up=tread + frame("drab", .3, 2) + leaf(-5, -4, 13, 11))
    u, n = unit((0, 22, -6)), unit((0, 6, 22))
    obox(b, [32, 47 - n[1] * 1.5, 59 - n[2] * 1.5], (1, 0, 0), u, 42, 23, 3, None, south=D + bolts(y=1, pitch=6) + louvre(12, 6, 18, 10), up=fill("drab", .6), east=fill("drab", .4), west=fill("drab", .4))
    # behind: a sloped plate between the jacks
    u, n = unit((0, 16, -5)), unit((0, 5, 16))
    obox(b, [32, 28 - n[1] * 1, 188 - n[2] * 1], (1, 0, 0), u, 42, 17, 2, None, south=D + bolts(y=1, pitch=6) + hseam(8) + box(4, 10, 4, 4, "ink") + box(-4, 10, 4, 4, "ink") + light(5, 11, 2, 2, "amber", 0) + light(-5, 11, 2, 2, "amber", 0), up=fill("drab", .6))
    # the ammunition box: a door on each side, the next shell on its lid under the davit
    am = D + frame("drab", .5, 1)
    dr = am + leaf(2, 2, 20, 13, handle=False) + text("380", 7, 7) + box(4, 2, 2, 4, "steel", .4) + box(18, 2, 2, 4, "steel", .4) + box(4, 13, 4, 2, "char", .6) + box(16, 13, 4, 2, "char", .6)
    b.box((10, DECK, 161), (54, DECK + 16, 185), am, up=fill("drab", .3) + frame("drab", .8, 2) + bolts(y=1, pitch=5), east=dr, west=dr, north=am + ribs(11, 2, .5), only=FACES)
    for z in (165, 178):
        b.box((25, DECK + 16, z), (39, DECK + 20, z + 3), D, up=fill("drab", .7), only=FACES)
    shell(b, "z", (DECK + 21, 32), 161, -1, under=True)
    b.box((11, 38, 185), (53, 48, 193), net(0), up=net(.5), down=net(-1.2), only=("up", "down", "south", "east", "west"))      # camouflage net, rolled
    # along the compartment: packing timber one side, a towing cable the other
    b.box((52, DECK, 0), (57, DECK + 5, 58), timber(), only=("up", "east", "north", "south"))
    b.box((7, DECK, 0), (12, DECK + 4, 58), rope(0), up=rope(.5), only=("up", "west", "north", "south"))
    # the barrel's rest: a trestle and a padded saddle, a pixel under the barrel
    for z0, z1 in ((16, 23), (36, 29)):
        strut(b, "x", (26, 38), (ROOF, z0), (70, z1), D + frame("drab", .5, 1), 3).paint.update(up=None, down=None)
    b.box((23, 69, 21), (41, 72, 31), D + bolts(y=1, pitch=4), up=fill("rubber", .4) + frame("drab", .5, 1))


def wagon():
    m = Model(NAME, (2, 6), "none", res=32, contact=0, overhang=True, pose={"aim": 0, "progress": 0, "work": 0})
    hull(m)
    carriage(m)
    gun(m)
    for p in m.parts:
        if p.name in ("carriage", "cradle", "barrel"):
            for q in p.boxes:
                q.clean = True
    return m


def models():
    return [wagon()]

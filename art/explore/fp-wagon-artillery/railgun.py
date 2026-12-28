"""The artillery wagon: a railway gun. The approved train's bar with a length of its
upper half cut away; in that well, on a race, turns the approved turret's gun.

What is left standing of the bar is a nose with the barrel rest on it and, under the
breech, the ammunition locker. All four cuts lie on the train's one slant.

The gun is written in the turret's own coordinates and moved into place by `Moved`:
(16, 14, -64) back from the wagon's. Parts, parents and drivers are the turret's;
`progress` lifts the cradle, 0 level for travelling, 1 the turret's own 32 degrees."""
import math
from contextlib import contextmanager
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import (NOTHING, T, add, bolts, box, chequer, door as leaf, fill, frame, hazard, hseam, light, louvre, noise, recess, ribs, shade, slots, text, vseam)
from shapes import FACES, bar, hcyl, lamp, lug, round_cap, strut, vcyl
from bar import (LOW, MIDL, RED, W0, WT, band, bogie, coat, coupler, cut, dark, edge, face, flank, flat, half, plate as tack, red, section)

NAME = "artillery-wagon"
painters.PAINT.add("drab")
W1 = 182                                      # the cargo wagon's cuts, 32 further apart: six tiles
ZN, ZL = 37, 148                              # where the well is cut out: the nose's tail, the locker's front (at the underside)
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
    vcyl(t, C, 20, 22, FL, Paint(race), n=8, rim=False)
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
TOPH, TOPY = round(WT[0]), round(WT[1])       # the bar's half width and height where the cargo wagon stops


def door(S):
    """The locker's door, in the gun's paint: one flap the whole width between the
    two cuts, hinged along the crease so that it drops to a table, dogged at the top."""
    def fn(f):
        n = f.h
        for j in range(n):
            for i in range(f.w):
                z, y = S.at(i, j)
                a = z - cut(ZL, y)
                if not (3 <= a < 32 and 1 <= j < n - 1):
                    continue
                k = 1 if j == 1 else 1.1 if j == 2 else -.9 if j == n - 5 else .2 + .25 * (noise(z, y, 9, 71) - .5)
                f.set(i, j, T("ink", 1) if j == n - 2 else T("drab", k))
        for z in (168, 177, 186):                                 # hinges on the crease
            f.rect(S(z, 5), n - 4, 5, 3, T("char", 1)), f.rect(S(z, 5), n - 2, 5, 1, T("char", -.6))
        for z in (180, 195):                                      # dogs along the top
            f.rect(S(z, 2), 2, 2, 5, T("steel", .9)), f.rect(S(z, 2), 6, 2, 1, T("steel", -1))
        text("380", S(177, 11), 9, d=.2)(f)
    return Paint(fn)


def well(f):
    """The well's floor: tread plate, and the ring rail the carriage rolls on."""
    (dark(-.3) + chequer())(f)
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - f.w / 2, y + .5 + 38 - RING)
            if r < 23.6:
                f.set(x, y, T("char", .8) if r > 22.6 else T("steel", .9) if r > 20.8 else T("ink", 0))


def hull(m):
    b = m.part("body")
    bogie(m, b, (16, 42), "axle_a"), bogie(m, b, (144, 170), "axle_b")

    def lower(S):
        return coat(S, -.5, 5, True) + shade(0, 0, 400, 1, .7) + text("98T", S(14, 11), 7)

    def nose(S):
        return coat(S, -.2, 5) + text("W31", S(24, 11), 8)

    def locker(S):
        return coat(S, -.2, 6) + door(S)
    inner = fill(RED, -1.6)
    for s in (-1, 1):
        flank(b, s, LOW, MIDL, W0, W1, lower, inner=inner).clean = True
        flank(b, s, MIDL, WT, W0, ZN, nose).clean = True
        flank(b, s, MIDL, WT, ZL, W1, locker).clean = True
        x = 32 + s * MIDL[0]                                     # the well's coaming, along the crease
        b.box((min(x + s, x - s * 4), 40, 47), (max(x + s, x - s * 4), 42, 161), red(0), up=flat(0, s) + bolts(x=2, pitch=9), only=("up", "east", "west")).clean = True
        for z, k in ((W0, 1), (W1, -1)):                         # bare sawn ends, as every vehicle has
            for p, q in ((LOW, MIDL), (MIDL, WT)):
                band(b, s, p, q, z, k, 4, 4, 1.0, edge()).clean = True
        for z, k in ((ZN, -1), (ZL, 1)):                         # the well's two cuts, and their joint down to the sill
            band(b, s, MIDL, WT, z, k, 4, 4, 1.0, edge(), only=("south", "up", "east", "west")).clean = True
            band(b, s, LOW, MIDL, z, k, 4, 2, .8, red(0), grow=0, only=("south", "east", "west")).clean = True
        for z in (70, 109):
            band(b, s, LOW, MIDL, z, 1, 4, 2, .8, red(0), grow=0, only=("south", "east", "west")).clean = True
    sill = dark(.1) + shade(0, 0, 200, 1, .9)
    b.box((12, 23, -15), (52, 26, 183), dark(-.8), east=sill, west=sill, only=("east", "west"))
    b.box((8, 34, 38), (56, 35, 162), None, up=Paint(well))
    for z, z1 in ((W0, ZN), (ZL, W1)):                           # roofs, each between two bare cuts
        a, c = round(cut(z, TOPY)), round(cut(z1, TOPY))
        b.box((32 - TOPH, TOPY - 1, a + 4), (32 + TOPH, TOPY, c - 4), None, up=flat(-.1, 3) + bolts(x=2, pitch=9) + bolts(x=-3, pitch=9)).clean = True
        for e, o in ((a, "north"), (c - 4, "south")):
            b.box((32 - TOPH, TOPY - 3, e), (32 + TOPH, TOPY, e + 4), edge(.3), only=("up", "down", o, "east", "west")).clean = True
    for z, ld, y0, y1 in ((W0, True, 25, 59), (ZN, False, 33, 57), (ZL, True, 35, 59), (W1, False, 24, 57)):      # set back in the cut, which lifts a trailing one
        en = section(flat(-.2, 7) + ribs(12, 2, .6, start=9), y0, y1)
        face(b, z, y0, y1, 4, 60, -2, None, lead=ld, south=en).clean = True
    coupler(b, W0 - 1, -1), coupler(b, W1 + 1, 1)
    # the barrel's rest on the nose: a trestle and a padded saddle, a pixel under the barrel
    for z0, z1 in ((16, 23), (36, 29)):
        strut(b, "x", (26, 38), (TOPY, z0), (70, z1), D + frame("drab", .5, 1), 3).paint.update(up=None, down=None)
    b.box((23, 69, 21), (41, 72, 31), D + bolts(y=1, pitch=4), up=fill("rubber", .4) + frame("drab", .5, 1))
    # the next shell, on the locker's roof under the davit, nose to the breech
    for z in (181, 194):
        b.box((25, TOPY, z), (39, TOPY + 4, z + 3), D, up=fill("drab", .7), only=FACES)
    shell(b, "z", (TOPY + 5, 32), 177, -1)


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

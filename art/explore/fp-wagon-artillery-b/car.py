"""The artillery wagon: the gun car of an armoured train. A low hull of sloped plate
with skirts over its wheels, and on it a gun house from which the approved turret's
gun grows. One paint from end to end, the army's.

The gun is written in the turret's own coordinates and moved into place by `Moved`:
(-16, 14, 64). Parts, parents and drivers are the turret's; `progress` lifts the
cradle, 0 level for travelling, 1 the turret's own 32 degrees."""
import math
from contextlib import contextmanager
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import NOTHING, T, _G, add, bolts, box, chequer, door as leaf, fill, frame, h01, hseam, light, louvre, shade, text, vseam
from shapes import FACES, hcyl, lug, round_cap, strut, vcyl
from gear import angle, bogie, coupler, obox, plate

NAME = "artillery-wagon"
painters.PAINT.add("drab")
painters.ERA[NAME] = painters.NEW                                # as the tank: works in dirt, kept painted
RING = 112                                                       # the gun turns here, 16 behind the wagon's middle
BY = (-16, 14, RING - 48)                                        # from the turret's coordinates to the wagon's
AX, TZ, ELEV = 66, 44, 32                                        # the turret's trunnion and elevation
TY, TW = AX + BY[1], TZ + BY[2]                                  # the same in the wagon: 80, 108
FLAT = ("north", "south", "east", "west")

# the hull: a box of skirts, and sloped plate over it
BX, DX, KNEE, DECK = 30, 22, 27, 42                              # half widths; heights
SILL, HEM = 13, 18                                               # foot of the belly armour, and of the skirts over the bogies
N0, N1, T1, T0 = -16, 4, 162, 182                                # nose at the knee and at the deck; tail the same
# the gun house: heights, half widths, and where its plates meet
LO, HI, HB, HT, SL = 45, 90, 29, 21, 14                          # SL: half the slot the gun stands in
F0, F1, C0, C1, R0, R1 = 72, 84, 88, 84 + 7 * 16 / 15, 152, 146  # front at the slot, cheek's end, rear; each low and high
DR = 30                                                          # the gun shield, a drum about the trunnions

D = lambda d=0: fill("drab", d)                                  # noqa: E731
IRON = fill("drab", .55) + bolts(x=1, pitch=6, start=3, d=1.1)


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
    def rotated(self, axis, angle_, pivot):
        with self.p.rotated(axis, angle_, self.to(pivot)):
            yield self


# ---- marks ---------------------------------------------------------------------------
def big(s, x, y, d=-.2):
    """The stencil letters at twice the size: a vehicle's number."""
    def fn(f):
        X = x
        for c in s:
            for j, r in enumerate(_G[c]):
                for i, q in enumerate(r):
                    if q == "#":
                        for a in range(4):
                            u, v = X + 2 * i + a % 2, y + 2 * j + a // 2
                            f.set(u, v, T("stencil", d + .4 - .7 * h01(u, v, 5)))
            X += 8
    return Paint(fn)


def slit(x, y, w, lit=True):
    """Vision blocks behind an armoured visor: a hood, a dark slot, dim glass."""
    def fn(f):
        for i in range(x - 1, x + w + 1):
            f.set(i, y - 2, T("drab", 1.2)), f.set(i, y - 1, T("drab", .5)), f.set(i, y + 4, T("drab", .9))
            for j in range(4):
                f.set(i, y + j, T("ink", 0))
        for i in range(x, x + w):
            if (i - x) % 6 != 5:
                if lit:
                    f.set(i, y + 1, ("cold", 2, 1)), f.set(i, y + 2, ("cold", 4 if (i - x) % 6 == 1 else 3, 1))
                else:
                    f.set(i, y + 1, ("glass", 2)), f.set(i, y + 2, ("glass", 3 if (i - x) % 6 == 1 else 1))
    return Paint(fn)


def rung(x, y, w=5):
    """A grab iron and its shadow."""
    return box(x, y, w, 1, "steel", .5) + box(x, y + 1, w, 1, "ink", 1)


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


# ---- the hull ------------------------------------------------------------------------
SEAMS = (24, 58, 94, 130)                                        # plate joints, the same for skirt and slope


def skirt(east):
    """The side skirt: bolt-on plates on hinges, short over the bogies and deep between."""
    def fn(f):
        D(-.15)(f)
        for i in range(f.w):
            z = T0 - i - 1 if east else N0 + i
            low = f.h if SEAMS[1] <= z < SEAMS[3] else KNEE - HEM
            add(f, i, 0, .9), add(f, i, 1, -1.3), add(f, i, low - 1, -.8)
            for s in SEAMS + (164,):
                if z == s:
                    for j in range(1, f.h):
                        f.set(i, j, T("ink", 0))
                elif abs(z - s) in (3, 4) and s in SEAMS:
                    for j in (3, 4):
                        f.set(i, j, T("steel", -.7 - (j == 4)))
            if (z + 1) % 6 == 0:
                add(f, i, low - 3, 1.1), add(f, i, low - 2, -.6)
            if abs(z + .5 - 153) < 3.6:
                f.set(i, 4, T("steel", .5)), f.set(i, 5, T("ink", 1))
            for j in range(low, f.h):
                f.set(i, j, None)
    return Paint(fn)


def strake(s):
    """The long sloped side: five plates, two vision slits forward, the numbers."""
    def paint(L):
        x = lambda z: L((32 + s * 26, 34, z))[0]                 # noqa: E731
        p = D(.1) + bolts(y=1, pitch=5) + bolts(y=-3, pitch=5) + vseam(*(x(z) for z in SEAMS)) + shade(0, -1, 300, 1, -.6)
        for z in (14, 45):
            p += slit(*L((32 + s * 26, 34, z), 11, 4), 11, lit=False)
        for y in (32, 38):                                       # steps up to the house
            p += rung(*L((32 + s * 26, y, 153), 7, 2), 7)
        a, b = L((32 + s * 26, 34, 141), 11, 5)
        return p + text("98T", a, b) + text("A-12", *L((32 + s * 26, 34, 77), 15, 5))
    return paint


def nose(z, mark):
    def paint(L):
        y = 34
        p = D(.1) + bolts(y=1, pitch=5) + bolts(y=-3, pitch=5) + shade(0, -1, 300, 1, -.6)
        return p + mark(L, lambda x, w, h: L((32 + x, y, z), w, h))
    return paint


def front(L, c):
    return leaf(*c(0, 18, 16), 18, 16) + slit(*c(0, 11, 9), 11, lit=False)


def back(L, c):
    x, y = c(-13, 14, 10)
    return big("12", x, y) + louvre(*c(12, 20, 12), 20, 12)


def deck(f):
    """Tread plate, bordered; the ring rail the house rolls on."""
    (fill("char", .2) + chequer() + frame("drab", .3, 2))(f)
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - f.w / 2, y + .5 + N1 - RING)
            if r < 21.6:
                f.set(x, y, T("char", .6) if r > 20 else T("ink", 0))


def octagon(p, face, c, r, a, m, d=0):
    """The flat end of an eight-sided vessel (the tank's): eight straight edges, not a stair."""
    h = {4: 2, 5: 2, 7: 3}[r]
    flat = Paint(lambda f: f.rect(0, 0, f.w, f.h, T(m, d)))
    k = {"up": 1, "east": 0, "west": 0, "north": 2, "south": 2}[face]
    lo_a, hi_a = (a - 1, a) if face in ("up", "east", "south") else (a, a + 1)
    u, v = [i for i in range(3) if i != k]
    for turn in (0, 45):
        for du, dv in ((h, r), (r, h)):
            lo, hi, o = [0] * 3, [0] * 3, [0] * 3
            lo[k], hi[k], o[k] = lo_a, hi_a, a
            lo[u], hi[u], o[u] = c[0] - du, c[0] + du, c[0]
            lo[v], hi[v], o[v] = c[1] - dv, c[1] + dv, c[1]
            p.box(lo, hi, None, **{face: flat}, solid=False, rot=("xyz"[k], turn, o)).raw = True


def hatch(p, x, y, z, w, d, hand="z"):
    """An armoured lid standing two pixels off its plate, with a handle."""
    p.box((x, y, z), (x + w, y + 2, z + d), D(.3), up=D(.5) + frame("drab", .8, 1) + box(None, 2 if hand == "z" else None, 6 if hand == "z" else 2, 2 if hand == "z" else 6, "char", -.6)
          + box(2, -2, 3, 1, "steel", -.4) + box(-3, -2, 3, 1, "steel", -.4), only=FACES)


def hull(m):
    b = m.part("body")
    bogie(m, b, (16, 42), "axle_a"), bogie(m, b, (144, 170), "axle_b")
    b.box((12, KNEE, -2), (52, DECK - 1, 168), None)             # solid inside, so what stands on it is shaded
    beam = D(-.15) + shade(0, 0, 80, 1, .9) + shade(0, 1, 80, 1, -1.3) + shade(0, -1, 80, 1, -.8) + bolts(y=-3, pitch=6, start=3) + box(None, 0, 14, 9, "char", .2) + box(None, 1, 10, 8, "ink", 0)
    for x in (8, -8):
        beam += box(x, 2, 5, 5, "char", .5) + box(x + (1 if x > 0 else -1), 3, 3, 3, "ink", 0)      # towing eyes
    b.box((32 - BX, SILL, N0), (32 + BX, KNEE, T0), None, east=skirt(True), west=skirt(False), solid=False)
    b.box((32 - BX, HEM, N0), (32 + BX, KNEE, T0), None, north=beam, south=beam, solid=False)
    b.box((32 - BX, SILL, SEAMS[1]), (32 + BX, KNEE, SEAMS[3]), None, north=fill("char", -.8), south=fill("char", -.8), down=fill("char", -1), solid=False)
    b.box((32 - BX + 1, KNEE - 2, N0 + 1), (32 + BX - 1, KNEE - 1, T0 - 1), None, down=fill("char", -1.4), solid=False)
    for s in (-1, 1):
        x0, x1 = 32 + s * BX, 32 + s * DX
        near, far = ((N0, N1), (T0, T1)) if s < 0 else ((T0, T1), (N0, N1))
        plate(b, [(x0, KNEE, near[0]), (x0, KNEE, far[0]), (x1, DECK, far[1]), (x1, DECK, near[1])], strake(s))
        for z0, z1, e in ((N0, N1, -1), (T0, T1, 1)):
            f = .06                                              # it stops short of the skirt's corner
            angle(b, (x0 + f * (x1 - x0), KNEE + f * (DECK - KNEE), z0 + f * (z1 - z0)), (x1, DECK, z1), (s * .8, 1.3, e * .75), IRON)
    plate(b, [(32 + BX, KNEE, N0), (32 - BX, KNEE, N0), (32 - DX, DECK, N1), (32 + DX, DECK, N1)], nose((N0 + N1) / 2, front))
    plate(b, [(32 - BX, KNEE, T0), (32 + BX, KNEE, T0), (32 + DX, DECK, T1), (32 - DX, DECK, T1)], nose((T0 + T1) / 2, back))
    b.box((32 - DX, DECK - 1, N1), (32 + DX, DECK, T1), None, up=Paint(deck))
    # the barrel's travelling crutch, a pixel under the barrel
    for z0, z1 in ((8, 15), (30, 22)):
        strut(b, "x", (25, 39), (DECK - 1, z0), (70, z1), D() + frame("drab", .5, 1), 3).paint.update(up=None, down=None)
    b.box((23, 69, 13), (41, 72, 24), D() + bolts(y=1, pitch=4), up=fill("rubber", .4) + frame("drab", .5, 1))
    # ready shells, one each side of it, nose forward
    for x in (12, 44):
        for z in (12, 27):
            b.box((x - 1, DECK, z), (x + 9, DECK + 5, z + 3), D(), up=D(.7), only=FACES)
        shell(b, "z", (DECK + 5, x + 4), 8, -1)
    # the commander's cupola, glass in every face, and the crew's hatch beside it
    c = (22, 48)
    glass = Paint(lambda f: [f.set(x, y, ("glass", 2 + (y == 1) + (x % 6 == 2)) if 1 <= x % 6 < 5 else T("drab", -.6)) for y in (1, 2) for x in range(f.w)] and None)
    vcyl(b, c, 7, DECK, DECK + 6, D() + glass, n=8)
    octagon(b, "up", c, 7, DECK + 6, "drab", .8)
    b.box((c[0] - 4, DECK + 6, c[1] - 4), (c[0] + 4, DECK + 7, c[1] + 4), D(.4), up=D(.9) + shade(0, 6, 8, 1, -1), only=FACES)
    hatch(b, 35, DECK, 41, 14, 14)
    for x in (11, 51):                                           # lifting eyes on both slopes
        for z in (-7, 173):
            lug(b, x, 32, z, "z", "char", 1)


# ---- the gun house -------------------------------------------------------------------
def race(f):
    for x in range(f.w):
        for y in range(f.h):
            f.set(x, y, T("steel", (.2, 1, .2, -.8)[x % 7]) if x % 7 < 4 else T("ink", 0))


def side(s):
    def paint(L):
        w = lambda z, y: (32 + s * (HB - (HB - HT) * (y - LO) / (HI - LO)), y, z)      # noqa: E731
        j = L(w(120, 60))[0]
        p = D(.05) + shade(0 if s > 0 else j, 0, j if s > 0 else 80, 60, -.2) + bolts(y=2, pitch=5) + bolts(y=-3, pitch=5) + vseam(j) + bolts(x=j - 2, pitch=5) + bolts(x=j + 3, pitch=5) + shade(0, -1, 80, 1, -.6)
        for y in (54, 62, 70, 78):                               # grab irons up to the roof
            p += rung(*L(w(144, y), 5, 2))
        p += leaf(*L(w(131, 60), 14, 24), 14, 24) + slit(*L(w(131, 80), 11, 4), 11)
        return p + big("12", *L(w(104, 59), 14, 10))
    return paint


def cheek(s):
    def paint(L):
        p = D(.1) + bolts(y=2, pitch=5) + bolts(y=-3, pitch=5) + shade(0, -1, 80, 1, -.6)
        return p + slit(*L((32 + s * 19, 72, 86), 11, 4), 11) + text("380", *L((32 + s * 21.5, 53, 82), 11, 5))
    return paint


def rear(L):
    p = D(.05) + bolts(y=2, pitch=5) + bolts(y=-3, pitch=5) + shade(0, -1, 80, 1, -.6)
    q = lambda x, y: (32 + x, y, 150)                            # noqa: E731
    return p + leaf(*L(q(-8, 64), 16, 30), 16, 30) + leaf(*L(q(8, 64), 16, 30), 16, 30)


def house(m):
    t = m.part("carriage", anim=anim("swing", (32, 0, RING), (0, -1, 0), "aim", scale=360))
    vcyl(t, (32, RING), 20, DECK - 1, LO, Paint(race), n=8, rim=False)
    dark = fill("char", -1)
    k = lambda y: (y - LO) / (HI - LO)                           # noqa: E731
    for s in (-1, 1):
        f0, f1 = (32 + s * SL, LO, F0), (32 + s * SL, HI, F1)
        c0, c1 = (32 + s * HB, LO, C0), (32 + s * HT, HI, C1)
        r0, r1 = (32 + s * HB, LO, R0), (32 + s * HT, HI, R1)
        plate(t, [c0, f0, f1, c1] if s > 0 else [f0, c0, c1, f1], cheek(s))
        plate(t, [r0, c0, c1, r1] if s > 0 else [c0, r0, r1, c1], side(s))
        n = (s * .7, .25, -.7)
        for a, b, e in ((f0, f1, (s * .3, .3, -1)), (c0, c1, (s * 1.2, .3, -.5)), (r0, r1, (s, .3, 1))):
            angle(t, a, tuple(p + (q - p) * .98 for p, q in zip(a, b)), e, IRON)
        angle(t, (f1[0], HI, F1), (c1[0], HI, C1), n, D(.7), w=2, only=("south", "west" if s > 0 else "east"))
        # the well the gun stands in
        def wall(f, east=s < 0):
            dark(f)
            for j in range(f.h):
                for i in range(f.w):
                    z = 130 - i - .5 if east else 74 + i + .5
                    if z < F0 + (F1 - F0) * (1 - (j + .5) / f.h) + 1:
                        f.set(i, j, None)
        x = 32 + s * 13
        t.box((x if s > 0 else x - 1, LO, 74), (x + 1 if s > 0 else x, HI, 130), None, solid=False, **{"west" if s > 0 else "east": Paint(wall)})
        # trunnion caps, as the turret's
        cap = fill("char", .6) + box(None, None, 6, 6, "steel", .4) + box(None, None, 2, 2, "ink")
        hcyl(t, "x", (TY, TW), 7, 32 + (18 if s > 0 else -26), 32 + (26 if s > 0 else -18), lambda i: ("char", .7), (None, cap) if s > 0 else (cap, None), n=8)
    plate(t, [(32 - HB, LO, R0), (32 + HB, LO, R0), (32 + HT, HI, R1), (32 - HT, HI, R1)], rear)
    y1 = 67
    plate(t, [(32 + SL, LO, F0), (32 - SL, LO, F0), (32 - SL, y1, F0 + 12 * k(y1)), (32 + SL, y1, F0 + 12 * k(y1))], D(-.1) + bolts(y=1, pitch=5) + bolts(y=-3, pitch=5))
    t.box((19, y1 - 1, 77), (45, y1, 83), None, up=D(-.6), solid=False)
    t.box((19, LO, 130), (45, HI, 131), None, north=dark, solid=False)
    t.box((19, LO + 1, 74), (45, LO + 2, 130), None, up=dark, solid=False)

    def roof(f):
        (D(.35) + bolts(x=1, pitch=5) + bolts(x=-2, pitch=5) + bolts(y=-3, pitch=5) + vseam(20, y0=47))(f)
        for y in range(f.h):
            for x in range(f.w):
                u, z = abs(x + .5 - HT), y + .5 + F1
                if u < 13 and z < 130 or u > SL and z < F1 + (u - SL) * 16 / 15:
                    f.set(x, y, None)
    t.box((32 - HT, HI - 1, F1), (32 + HT, HI, R1), None, up=Paint(roof))

    def under(f):
        fill("char", -.6)(f)
        for y in range(f.h):
            for x in range(f.w):
                u, z = abs(x + .5 - HB), R0 - y - .5
                if u > SL and z < F0 + (u - SL) * 16 / 15:
                    f.set(x, y, None)
    t.box((32 - HB, LO + 1, F0), (32 + HB, LO + 2, R0), None, down=Paint(under), solid=False)      # a pixel up, behind the plates' edges
    t.box((12, LO + 2, 92), (52, HI - 4, 148), None)             # solid inside, for shade only
    # on the roof: the layer's sight, a hatch, lifting eyes
    t.box((46, HI, 94), (52, HI + 8, 103), fill("char", .1), up=fill("char", .8), north=fill("ink", 0) + frame("char", .8, 1) + light(2, 2, 2, 3, "cold", 4), only=FACES)
    hatch(t, 25, HI, 131, 14, 13)
    for x, z in ((13, 100), (49, 120)):
        lug(t, x, HI, z, "z", "char", 1)
    t.box((13, HI, 139), (17, HI + 3, 143), fill("char", .3), only=FACES)      # the aerial
    t.box((15, HI + 3, 141), (16, HI + 30, 142), fill("char", -.4), only=FLAT, solid=False)


# ---- the turret's gun ----------------------------------------------------------------
def gun(m):
    part = m.part("cradle", parent="carriage", anim=anim("swing", (32, TY, TW), (1, 0, 0), "progress", scale=ELEV))
    g = Moved(part)
    # the shield: a drum about the trunnions, closing the slot at every elevation
    h = 12
    for i, a in enumerate((-56.25, -33.75, -11.25, 11.25)):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        C = (32, TY + (DR - 2.5) * s, TW - (DR - 2.5) * c)
        obox(part, C, (-1, 0, 0), (0, c, s), 26, h, 5, D(-.2), south=D(-.1) + bolts(x=1, pitch=5) + bolts(x=-2, pitch=5) + (shade(0, 0, 40, 1, .6) if i == 3 else NOTHING),
             only=("south", "east", "west") + (("up",) if i == 3 else ()))
    block = D(.15) + frame("drab", .5, 1) + bolts(y=2, pitch=6, start=3) + bolts(y=-4, pitch=6, start=3)
    g.box((36, 54, 9), (60, 77, 16), block, only=FACES + ("down",))
    g.box((36, 53, 16), (60, 66, 60), D(-.6), up=fill("ink", 1) + frame("drab", .4, 2), only=("up", "east", "west"))
    for x in (42, 54):                                           # recuperators over the gun
        hcyl(g, "z", (81, x), 4, 8, 58, lambda k: ("char", .9) if k in (2, 3, 46, 47) else ("drab", .3), (fill("char", .5) + box(None, None, 2, 2, "steel", 1), fill("char", .3) + box(None, None, 2, 2, "steel", 1)), n=8)
    for z in (18, 50):
        g.box((36, 66, z), (60, 79, z + 5), D() + bolts(y=1, pitch=4), only=FACES)
    g.box((36, 74, 57), (60, 77, 64), D(-.2), up=D(-.1) + frame("drab", .4, 1) + box(None, 3, 8, 1, "char", -1), only=("up", "south"))      # closes the slot behind them
    r = Moved(m.part("barrel", parent="cradle", anim=anim("slide", (0, 0, 0), (0, 0, 1), "work", scale=9, rate=4, wave="tri")))
    c = (AX, 48)
    hcyl(r, "z", c, 10, -2, 62, lambda k: ("char", 1 if k < 2 else -1 if k == 2 else .5) if k < 5 else ("steel", 1.1 if k < 18 else -.4), (fill("char", .4), None), n=16)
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
                q = max(abs(a * math.cos(t) + b * math.sin(t)) for a, b in ((x + .5 - f.w / 2, y + .5 - f.h / 2),) for t in (0, math.pi / 4, math.pi / 2, 3 * math.pi / 4))
                if q < 6.7:
                    f.set(x, y, T("ink", 0) if math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) < 4.4 else T("steel", .4))
    vents = fill("char", 1) + shade(3, 0, 16, 40, -.4) + box(5, 3, 12, 2, "ink") + box(5, 11, 12, 2, "ink")
    r.box((37, 58, -75), (59, 74, -57), Paint(port), up=vents, down=fill("char", -.4), north=Paint(muzzle), south=fill("char", .2), only=("up", "down", *FLAT), solid=False)
    for lo, hi, d in (((37, 59, -74), (59, 60, -58), "up"), ((37, 72, -74), (59, 73, -58), "down"), ((37, 58, -74), (59, 74, -73), "south"), ((37, 58, -59), (59, 74, -58), "north")):
        r.box(lo, hi, fill("ink", 0) if d in ("up", "down") else fill("char", -1.6), only=(d,), solid=False).raw = True


def wagon():
    m = Model(NAME, (2, 6), "none", res=32, contact=0, overhang=True, pose={"aim": 0, "progress": 0, "work": 0})
    hull(m)
    b = m.parts[0]
    assert b.name == "body"
    coupler(b, N0 - 1, -1), coupler(b, T0 + 1, 1)
    house(m)
    gun(m)
    for p in m.parts:
        if p.name in ("cradle", "barrel"):
            for q in p.boxes:
                q.clean = True
    return m


def models():
    return [wagon()]

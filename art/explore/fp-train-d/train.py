"""Low freight: a wedge-nosed diesel, flat plates and hard edges, and the riveted
gondola it hauls. The red is one blade down each side between a black sill and a
black roof; every raked edge carries a bead. The locomotive faces north."""
import math
import painters
import palette
from kit import Model, anim
from kit.paint import Paint

PAINTS = {"railred": "#792a23"}
painters.PALETTE = palette.make(PAINTS)                           # so that tones() knows the new paint
painters.PAINT.add("railred")                                     # and it chips and weathers like the others

from painters import (T, add, bolts, box, chequer, door, fan, fill, h01, hazard, hseam, ladder, light, louvre, pocket, recess, ribs, run, shade, slots,  # noqa: E402
                      smudge, text, vseam)
from shapes import boom, hcyl, lug, round_cap, sheet               # noqa: E402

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


def poly(b, pts, paint, over=.55, back=None):
    """A flat convex plate through `pts`, painted by place: paint(x, y, z) -> texel.
    `back` is a plain paint for the inside, where a player could look past an edge."""
    mid = [sum(p[k] for p in pts) / len(pts) for k in range(3)]
    n = _unit(_cross(_sub(pts[1], pts[0]), _sub(pts[2], pts[0])))
    if _dot(n, _sub(mid, (32, 40, max(62, mid[2])))) < 0:
        n = [-k for k in n]
    up = (0, 1, 0) if abs(n[1]) < .95 else (0, 0, -1)
    u = _unit([p - q * _dot(up, n) for p, q in zip(up, n)])
    t = _cross(u, n)
    q = [(_dot(t, p), _dot(u, p)) for p in pts]
    a0, a1 = math.floor(min(p[0] for p in q) + .01), math.ceil(max(p[0] for p in q) - .01)
    c0, c1 = math.floor(min(p[1] for p in q) + .01), math.ceil(max(p[1] for p in q) - .01)
    m = (sum(p[0] for p in q) / len(q), sum(p[1] for p in q) / len(q))
    edges = []
    for (x0, y0), (x1, y1) in zip(q, q[1:] + q[:1]):
        ex, ey = y1 - y0, x0 - x1
        l = math.hypot(ex, ey)
        s = 1 if (m[0] - x0) * ex + (m[1] - y0) * ey > 0 else -1
        edges.append((x0, y0, s * ex / l, s * ey / l))
    d = _dot(n, mid)

    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                a, c = a0 + i + .5, c1 - j - .5
                if all((a - x) * ex + (c - y) * ey >= -over for x, y, ex, ey in edges):
                    f.set(i, j, paint(*(t[k] * a + u[k] * c + n[k] * d for k in range(3))))
    C = [t[k] * (a0 + a1) / 2 + u[k] * (c0 + c1) / 2 + n[k] * (d - .5) for k in range(3)]
    return sheet(b, C, tuple(t), tuple(u), a1 - a0, c1 - c0, Paint(fn), back and flip(Paint(fn) + Paint(lambda f: [f.set(i, j, T(*back)) for j in range(f.h) for i in range(f.w) if f.get(i, j)] and None)))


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


# ---- the locomotive ----------------------------------------------------------------
# Every height and break of the nose, once. The cheeks, bonnet and windscreen are single flat plates.
REAR, SILL, RED0, WAIST, ROOF, SHOULDER = 189, 26, 33, 56, 62, 18
LEAN = 4 / 14                                                    # how far the face leans back, for each px up
TIP, BROW, SCREEN = 12, 40, 49                                   # half width of the tip; heights where bonnet and windscreen begin
FACE, CHEEK = 4, 32                                              # z of the tip and of the back of the cheek, at the sill
RAKE = 1.25                                                      # windscreen: px back for each px up


def lean(z, y):
    return z + (y - SILL) * LEAN


SC = lean(CHEEK, SCREEN)                                         # z of the foot of the windscreen


def wind(y):
    return SC + (y - SCREEN) * RAKE


def edge(b, p, q, m="railred", d=.9, w=2):
    """A welded bead along a hard edge: it covers the stepped cut of the plates that meet there."""
    boom(b, p, q, w, w, fill(m, d))
    for x in b.boxes[-4:]:
        x.clean = True


def livery(x, y, z):
    """Black below, a hairline, and the red blade above it."""
    return T("char", -.5) if y < RED0 else T("cream", .2) if y < RED0 + 1 else T("railred", .1)


def grille(z0, z1, y0, y1, top, Z, slant=RAKE):
    """One long intake, its ends cut at the windscreen's rake: upright bars over the dark."""
    def fn(f):
        for j in range(f.h):
            y = top - j - .5
            for i in range(f.w):
                a = Z + i + .5 - (y - y0) * slant
                if y0 - 1 < y < y1 + 1 and z0 - 1.5 < a < z1 + 1.5:
                    if y0 < y < y1 and z0 < a < z1:
                        q = int(Z + i)
                        f.set(i, j, T("char", 0) if q % 24 < 2 else T("steel", -1.2 - .6 * (y > y1 - 1.1)) if q % 3 == 1 else T("ink", 0))
                    else:
                        f.set(i, j, T("char", .9 if y > y1 else -.2))
    return Paint(fn)


def glazing(x, y, w, h):
    return box(x - 1, y - 1, w + 2, h + 2, "rubber", 0) + Paint(lambda f: [f.set(x + i, y + j, ("glass", (j < 2) + (2 if 3 <= (i + j) % 11 < 5 else 0))) for i in range(w) for j in range(h)] and None)


def raked_glass(z0, z1, y0, y1, top, Z):
    def fn(f):
        for j in range(f.h):
            y = top - j - .5
            for i in range(f.w):
                a = Z + i + .5
                if y0 - 1 < y < y1 + 1 and wind(y) + z0 - 1.6 < a < z1 + 1:
                    on = y0 < y < y1 and wind(y) + z0 < a < z1
                    q = (i + j) % 19
                    f.set(i, j, ("glass", (y > y1 - 3) + (2 if 4 <= q < 7 else 0)) if on else T("rubber", 0))
    return Paint(fn)


def cut_front(p, top, Z):
    """Trim an upright side along the back of the cheek and the windscreen."""
    def fn(f):
        p(f)
        for j in range(f.h):
            y = top - j - .5
            for i in range(f.w):
                if Z + i + .5 < (lean(CHEEK, y) if y < SCREEN else wind(y)) - .6:
                    f.set(i, j, None)
    return Paint(fn)


def loco():
    m = Model("locomotive", (2, 6), "none", res=32, contact=0, pose={"work": .3}, overhang=True)
    b = m.part("body")
    bogie(m, b, 46, "axle_a", (-20, 0, 20), 9), bogie(m, b, 151, "axle_b", (-20, 0, 20), 9)
    b.box((14, 20, 16), (50, 26, REAR - 1), fill("char", -1), only=("north", "south", "down"))
    b.box((8, 23, 24), (56, 26, REAR - 5), fill("char", -.9), only=("east", "west", "down"))
    # fuel tank between the bogies
    t = fill("char", 0) + bolts(y=1, pitch=6) + vseam(14, 28) + text("DIESEL", 5, 6, d=-1) + run(31, 1, 9, "oil")
    b.box((8, 13, 80), (56, 26, 117), fill("char", -.2), east=t, west=t, only=("east", "west", "north", "south", "down"))
    # upright sides: black sill, hairline, red blade
    Z = CHEEK
    row = lambda y: WAIST - y                                    # noqa: E731
    s = fill("railred", .1) + bolts(y=1, pitch=5, start=34) + box(0, row(RED0 + 1), 999, 1, "cream", .2) + box(0, row(RED0), 999, 99, "char", -.4)
    s += shade(0, row(RED0) + 1, 999, 1, .8) + bolts(y=-3, pitch=6)
    s += vseam(80 - Z, 118 - Z, 156 - Z, y1=row(RED0))
    s += raked_glass(3, 62, 45, 53, WAIST, Z) + door(65 - Z, 1, 13, 29) + glazing(68 - Z, 4, 7, 7)
    s += grille(84, 172, 47, 53, WAIST, Z)
    for z in (84, 102, 122, 140, 160):
        s += door(z - Z, row(44), 14, 8, False)
    s += pocket(88 - Z, 150 - Z, y=row(31), w=10, h=3)
    w = cut_front(s, WAIST, Z) + text("104T", 124 - Z, row(31)) + text("A07", 49 - Z, row(42))
    e = flip(cut_front(s, WAIST, Z)) + text("104T", REAR - 139, row(31)) + text("A07", REAR - 60, row(42))
    b.box((6, SILL, Z), (58, WAIST, REAR), None, east=e, west=w, solid=False).facet = "l"
    for lo, hi in (((8, 27, 48), (56, 53, REAR - 2)), ((15, 53, 58), (49, 61, REAR - 2)), ((9, 27, 39), (55, 48, 48)), ((14, 27, 24), (50, 42, 39)), ((22, 27, 11), (42, 39, 24))):
        b.box(lo, hi, None)                                      # the solid inside, for the light

    for sg in (-1, 1):
        X = lambda d: 32 + sg * d                                # noqa: E731
        A, B = (X(TIP), SILL, FACE), (X(TIP), BROW, lean(FACE, BROW))
        C, D = (X(26), SCREEN, SC), (X(26), SILL, CHEEK)
        E, F = (X(26), WAIST, wind(WAIST)), (X(SHOULDER), ROOF, wind(ROOF))
        poly(b, [A, B, C, D], livery).clean = True               # cheek

        def shoulder(x, y, z):
            q = -1.4 if int(z) in (80, 118, 156) else 0
            if 57.4 < y < 61 and (84 < z < 114 or 122 < z < 152 or 160 < z < 182):
                q = (-2, -.2, .9)[int(z) % 3]
            return T("char", .1 + q)
        poly(b, [E, (X(26), WAIST, REAR), (X(SHOULDER), ROOF, REAR), F], shoulder)
        edge(b, B, C), edge(b, (X(TIP), RED0 + 1, lean(FACE, RED0 + 1)), B, d=.5)
        edge(b, C, E, "char", .3), edge(b, E, F, "char", .3)

        def screen(x, y, z):
            a = abs(x - 32)
            if 1.6 < a < 24.5 - max(0, y - 55) * 1.33 and 50.6 < y < 58.4:
                q = int(x + (y - 50) * 2) % 21
                return ("glass", (y > 55.5) + (2 if 4 <= q < 8 or q == 10 else 0))
            return T("rubber", .2) if y > 50 else T("char", .3)
        poly(b, [(32, SCREEN, SC), C, E, F, (32, ROOF, wind(ROOF))], screen, back=("char", -1))
        # plough: a heavy ribbed blade, worn bright along the foot
        lo, hi = 12, 29

        def blade(x, y, z):
            if y < lo + 2:
                return T("steel", .2)
            if y > hi - 2:
                return T("char", 1.1)
            return T("char", (.9, -.1, -1.6)[int(abs(x - 32)) % 9] if int(abs(x - 32)) % 9 < 3 else -.3)
        P0, P1, P2, P3 = (X(10), lo, 0), (X(27), lo, 15), (X(27), hi, 20), (X(10), hi, 5)
        poly(b, [P0, P1, P2, P3], blade, back=("char", -1)), edge(b, P3, P2, "char", 1)
        poly(b, [(32, hi - 1, 5), (X(10), hi - 1, 5), (X(27), hi - 1, 20), (X(27), hi - 1, 34), (32, hi - 1, 34)], lambda x, y, z: T("char", -.8), back=("char", -.2))
    poly(b, [(22, 12, 0), (42, 12, 0), (42, 29, 5), (22, 29, 5)], blade)
    f0, f1 = lean(FACE, BROW), SC
    poly(b, [(32 - TIP, SILL, FACE), (32 + TIP, SILL, FACE), (32 + TIP, BROW, f0), (32 - TIP, BROW, f0)], livery).clean = True

    def bonnet(x, y, z):
        a = abs(x - 32)
        if 38 > z > 18 and a < 9 and (abs(z - 18.5) < .6 or a > 8 or z > 37):
            return T("railred", -1.3)
        return T("railred", .1 + (.5 if a < .6 else 0))
    poly(b, [(32 - TIP, BROW, f0), (32 + TIP, BROW, f0), (58, SCREEN, f1), (6, SCREEN, f1)], bonnet).clean = True
    edge(b, (32 - TIP, BROW, f0), (32 + TIP, BROW, f0))
    edge(b, (7, SCREEN, f1), (57, SCREEN, f1), "char", .4)
    # twin headlights, one over the other in a black housing on the prow
    face = fill("char", .4) + box(1, 1, 8, 11, "ink", 0)
    for y in (2, 7):
        face += light(2, y, 6, 4, "sodium", 1) + light(3, y + 1, 4, 2, "sodium", 2)
    b.box((27, 27, 3), (37, 40, 9), fill("char", 0), north=face, up=fill("char", .6), solid=False)
    # roof deck
    z0 = round(wind(ROOF))
    deck = fill("char", 0) + chequer(3, 4, 30, 200) + hseam(80 - z0, 118 - z0) + bolts(x=1, pitch=6) + bolts(x=-2, pitch=6) + smudge(18, 40, 15, 22, -1.8)
    b.box((14, ROOF - 1, z0), (50, ROOF, REAR), None, up=deck, solid=False).facet = "t"
    # rear
    def gable(f):
        for j in range(f.h):
            for i in range(f.w):
                y = ROOF - j - .5
                if abs(i + .5 - 26) > 26.6 - max(0, y - WAIST) * 1.33:
                    f.set(i, j, None)
    end = fill("char", -.2) + box(0, ROOF - WAIST, 52, WAIST - RED0, "railred", .1) + box(0, ROOF - RED0 - 1, 52, 1, "cream", .2) + bolts(y=10, pitch=6) \
        + box(17, 3, 18, 33, "rubber", .6) + door(20, 5, 12, 31) + glazing(23, 9, 6, 7) + light(4, 14, 7, 3, "red", 0) + light(-5, 14, 7, 3, "red", 0) + Paint(gable)
    b.box((6, SILL, REAR - 1), (58, ROOF, REAR), None, south=end, solid=False)
    b.box((8, 16, REAR - 5), (56, SILL, REAR), fill("char", 0), south=fill("char", 0) + hazard(0, 1, 11, 8, 4) + hazard(-1, 1, 11, 8, 4))
    coupler(b, REAR, 1, 18), coupler(b, 6, -1, 12, 3)
    # exhausts: two flat stacks each side of the deck, laid back
    for z in (86, 100):
        for x in (19, 35):
            with b.rotated("x", 25, (x, ROOF, z)):
                b.box((x, ROOF - 3, z), (x + 10, ROOF + 6, z + 7), fill("iron", -.3), up=fill("rust", -1) + box(1, 1, 8, 5, "ink", 0))
    top = fill("char", .2) + bolts(x=1, pitch=6) + bolts(x=-2, pitch=6)
    for k in range(3):
        top += Paint(lambda f, k=k: [f.set(i, j, T("ink", 0)) for i in range(f.w) for j in range(f.h) if math.hypot(i + .5 - 14, j + .5 - 12 - 22 * k) < 11] and None)
    b.box((18, ROOF, 118), (46, ROOF + 3, 186), fill("char", .2) + louvre(2, 0, 999, 3), up=top)
    for k in range(3):
        z = 130 + 22 * k
        f = m.part("fan%d" % k, anim=anim("spin", (32, 0, z), (0, 1, 0), "work", scale=400))
        f.box((22, ROOF + 3, z - 10), (42, ROOF + 4, z + 10), None, up=fan("steel", -1.7, 9), solid=False)
    b.box((25, ROOF, z0 + 4), (28, ROOF + 3, z0 + 16), fill("steel", -.9)), b.box((36, ROOF, z0 + 4), (39, ROOF + 3, z0 + 12), fill("steel", -.9))
    for z in (82, 114):
        for x in (12, 50):
            lug(b, x, ROOF - 5, z, "z", s=6)
    # steps and grab rails
    for x, d in ((4, "west"), (59, "east")):
        for z in (63, 79):
            b.box((x, 30, z), (x + 1, 52, z + 1), fill("steel", 0), only=(d, "north", "south"), solid=False)
        b.box((x, 11, 66), (x + 1, 28, 77), ladder("steel", 0), only=("east", "west"), solid=False)
    return m


# ---- the wagon ---------------------------------------------------------------------
def hairline(top):
    """The same thin line at the same height as the locomotive's, on a side whose upper edge is at `top`."""
    return box(0, top - RED0 - 1, 999, 1, "cream", .2) + box(0, top - RED0, 999, 99, "char", -.4)


def wagon():
    m = Model("cargo-wagon", (2, 5), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    bogie(m, b, 31, "axle_a", (-14, 14), 8), bogie(m, b, 129, "axle_b", (-14, 14), 8)
    b.box((24, 23, 5), (40, 31, 155), fill("char", 0), only=("east", "west", "down"))
    b.box((45, 16, 64), (52, 30, 96), fill("char", .3) + door(3, 2, 12, 10) + door(17, 2, 12, 10), only=("east", "north", "south", "down"))
    hcyl(b, "z", (23, 16), 5, 64, 96, lambda a: ("char", 1 if a in (4, 27) else .3), (fill("char", .4), fill("char", .4)), n=8)
    for z, s, d in ((0, -1, "north"), (155, 1, "south")):
        b.box((7, 22, z), (57, 31, z + 5), fill("char", .1), **{d: fill("char", .3) + bolts(y=2, pitch=7) + hazard(1, 2, 12, 8, 4) + hazard(-2, 2, 12, 8, 4)})
        coupler(b, z if s < 0 else z + 5, s)
    sill = fill("char", .4) + shade(0, 0, 999, 1, .8)
    b.box((6, 29, 0), (58, 33, 160), sill, up=fill("rust", -.8) + hseam(40, 80, 120) + smudge(26, 80, 40, 90, -.8), east=sill + pocket(56, 94, y=1, w=10, h=3), west=sill + pocket(56, 94, y=1, w=10, h=3))
    # tub: heavy riveted plate between pressed posts
    sd = RED() + bolts(y=2, pitch=4) + bolts(y=-3, pitch=4) + hairline(57) + run(30, 3, 18) + run(77, 3, 24) + run(119, 3, 16) + smudge(80, 20, 60, 6, -.8)
    ins = fill("rust", -.5) + shade(0, 10, 200, 20, -.7) + vseam(26, 52, 78, 104, 130)
    tw, te = text("W40", 85, 7) + text("60T", 109, 7), text("W40", 59, 7) + text("60T", 33, 7)
    b.box((8, 33, 2), (11, 57, 158), None, west=sd + tw, east=ins), b.box((53, 33, 2), (56, 57, 158), None, east=sd + te, west=ins)
    en = RED() + bolts(y=2, pitch=4) + ribs(14, 3, .8, start=9) + hairline(57)
    b.box((11, 33, 2), (53, 57, 5), None, north=en, south=ins), b.box((11, 33, 155), (53, 57, 158), None, south=en, north=ins)
    b.box((8, 33, 2), (11, 57, 5), None, north=RED() + hairline(57)), b.box((53, 33, 2), (56, 57, 5), None, north=RED() + hairline(57))
    b.box((8, 33, 155), (11, 57, 158), None, south=RED() + hairline(57)), b.box((53, 33, 155), (56, 57, 158), None, south=RED() + hairline(57))
    for z in (2, 27, 53, 78, 103, 129, 154):
        for x0, x1, d in ((5, 8, "west"), (56, 59, "east")):
            b.box((x0, 30, z), (x1, 58, z + 4), RED(), only=(d, "north", "south"), **{d: RED(.3) + bolts(x=1, pitch=5) + hairline(58)})
    rim = RED(.35)
    b.box((4, 57, 0), (12, 60, 160), rim, up=rim + bolts(x=3, pitch=8)), b.box((52, 57, 0), (60, 60, 160), rim, up=rim + bolts(x=3, pitch=8))
    b.box((12, 57, 0), (52, 60, 6), rim), b.box((12, 57, 154), (52, 60, 160), rim)
    for z in (52, 104):
        b.box((11, 50, z), (53, 54, z + 4), fill("char", .3), up=fill("char", .6))
    for z in (28, 128):
        for x in (7, 55):
            lug(b, x, 60, z + 2, "z")
    for x0, z in ((4, 145), (59, 7)):
        b.box((x0, 16, z), (x0 + 1, 57, z + 8), ladder("steel", 0), only=("east", "west"), solid=False)
    return m


def models():
    return [loco(), wagon()]

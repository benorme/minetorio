"""Turbine freight: a gas-turbine unit and the riveted gondola it hauls.
The front is one air intake: a raked black frame, four heavy blades, the first
compressor stage turning behind them. A low cab sits over it like a scoop and
the silencer and exhaust run back from the cab along the roof. The locomotive
faces north."""
import math
import painters
import palette
from kit import Model, anim
from kit.paint import Face, Paint

PAINTS = {"railred": "#792a23"}
painters.PALETTE = palette.make(PAINTS)                           # so that tones() knows the new paint
painters.PAINT.add("railred")                                     # and it chips and weathers like the others

from painters import (T, add, bolts, box, chequer, door, fan, fill, h01, hazard, hseam, ladder, light, louvre, pocket, recess, ribs, run, shade, slots,  # noqa: E402
                      smudge, text, vseam)
from shapes import boom, hcyl, lug, sheet, round_cap               # noqa: E402

RAIL, TOP = (18, 43), 11                                         # Field Plant's track: west edge of each rail head, its height
STRIPE = (38, 40)                                       # the livery, in heights above the ground; the wagon keeps it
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
    if _dot(n, _sub(mid, (32, 45, max(62, mid[2])))) < 0:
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
REAR, CAB, RAKE = 190, 34, .6                                              # back wall; foot of the windscreen
SHOULDER, DECK, DROP = 54, 62, .4                                          # top of the upright side, the roof


def face(y):
    """The raked plane of the intake: z at height y."""
    return 4 + (y - 28) * RAKE


def half(z):
    """Half width of the body in plan: it narrows ahead of the cab."""
    return 26 - max(0, 40 - z) / 9


def belt(z):
    """Height of the shoulder's lower edge, falling towards the nose."""
    return SHOULDER - max(0, 40 - z) * DROP


def livery(x, y, z):
    """A black mask, cut off along a line parallel to the raked front."""
    if y < 30:
        return T("char", .5)
    if z < face(y) + 13:
        return T("graphite", .9)
    if STRIPE[0] < y < STRIPE[1]:
        return T("cream", .2)
    return T("railred", .1 - 1.5 * (y < 31))


def black(x, y, z):
    return T("graphite", 1.1)


def glazing(x, y, w, h):
    def fn(f):
        f.rect(x - 1, y - 1, w + 2, h + 2, T("rubber", 0))
        for j in range(h):
            for i in range(w):
                q = (i + j) % 20
                f.set(x + i, y + j, ("glass", 1 + (j < h * .4) + (2 if 4 <= q < 8 or q == 10 else 0)))
    return Paint(fn)


def stripes(top):
    """The livery on an upright side whose upper edge is at height `top`."""
    return box(0, top - STRIPE[1], 999, STRIPE[1] - STRIPE[0], "cream", .1) + shade(0, top - STRIPE[0], 999, 1, -.8)


def numeral(s, x, y, k=2):
    """Stencil letters k times the usual size: the running number."""
    def fn(f):
        g = Face(4 * len(s), 5, pal=f.pal)
        text(s, 0, 0)(g)
        for j in range(5 * k):
            for i in range(4 * k * len(s)):
                if g.get(i // k, j // k):
                    f.set(x + i, y + j, T("cream", .5 - .5 * (h01(i, j, 3) > .8)))
    return Paint(fn)


def loco():
    m = Model("locomotive", (2, 6), "none", res=32, contact=0, pose={"work": .3}, overhang=True)
    b = m.part("body")
    X = lambda sg, d: 32 + sg * d                                # noqa: E731
    bogie(m, b, 45, "axle_a", (-20, 0, 20), 9), bogie(m, b, 151, "axle_b", (-20, 0, 20), 9)
    b.box((14, 21, 14), (50, 28, REAR - 1), fill("char", -1), only=("north", "south", "down"))
    b.box((8, 24, 18), (56, 28, REAR - 5), fill("char", -.6), only=("east", "west", "down"))

    # slung between the bogies: fuel tank, and an air reservoir each side of it
    b.box((18, 12, 80), (46, 24, 116), fill("char", .1), north=fill("char", .3) + bolts(y=1, pitch=5), south=fill("char", .3) + bolts(y=1, pitch=5), only=("north", "south", "down"))
    band = lambda a: ("steel", .3) if a in (6, 7, 26, 27) else ("char", .9) if a not in (5, 8, 25, 28) else ("char", -.6)    # noqa: E731
    for x in (13, 51):
        hcyl(b, "z", (18, x), 7, 81, 115, band, (fill("char", .6) + box(5, 5, 4, 4, "steel", .4),) * 2, n=8)

    # upright sides, with the long intake cut out of them
    Z, L = 40, REAR - 40

    def intake(f):
        for j in range(1, 13):
            i0 = 46 + round((12 - j) * .5)
            for i in range(i0, 142):
                if i not in (76, 77, 78, 109, 110, 111):
                    f.set(i, j, None)
            f.set(i0 - 1, j, T("char", .8)), f.set(142, j, T("char", .8))
    s = RED() + stripes(SHOULDER) + Paint(lambda f: f.rect(0, 24, f.w, 2, T("char", .5))) + vseam(77, 110, y0=17, y1=24)
    for x in (24, 60, 90, 124):
        s += door(x, 18, 13, 6, False)
    s += pocket(44, 105, y=20, w=10, h=3) + door(6, 0, 13, 24) + run(48, 13, 9) + run(96, 13, 10) + run(130, 13, 9) + smudge(140, 20, 14, 5, -1)
    w, e = s + Paint(intake), flip(s + Paint(intake))
    w += numeral("07", 25, 2) + text("104T", 62, 18)
    e += numeral("07", L - 41, 2) + text("104T", L - 78, 18)
    b.box((6, 28, Z), (58, SHOULDER, REAR), None, east=e, west=w, solid=False).facet = "l"
    dark = Paint(lambda f: f.rect(0, 0, f.w, f.h, T("ink", 0)))
    for x0, x1, d in ((9, 11, "west"), (53, 55, "east")):        # behind the opening: a dark plenum and three long blades
        b.box((x0, 41, 84), (x1, 54, 184), None, solid=False, **{d: dark})
        lo = 6 if d == "west" else 53
        b.box((lo, 40, 84), (lo + 5, 41, 184), None, up=fill("char", -1), solid=False), b.box((lo, 53, 84), (lo + 5, 54, 184), None, down=dark, solid=False)
        for y in (42, 46, 50):
            o = (7, 9) if d == "west" else (55, 57)
            b.box((o[0], y, 84), (o[1], y + 2, 183), fill("char", 1), only=("up", "down", d), solid=False)
    for lo, hi in (((12, 28, 46), (52, 54, REAR - 2)), ((14, 54, 46), (50, 62, REAR - 2)), ((14, 28, 30), (50, 50, 46))):
        b.box(lo, hi, None)                                      # the solid inside, for the light

    # shoulders and roof
    for sg in (-1, 1):
        def plate(x, y, z):
            i = int(z)
            return T("railred", .3 - (1.4 if i in (116, 149) else 0) - (1.3 if i in (45, 59) else 0) - 1.1 * max(0, (z - 150) / 40) * (h01(int(z) // 3, int(y) // 2, 4) > .35))
        poly(b, [(X(sg, 26), SHOULDER, 40), (X(sg, 26), SHOULDER, REAR), (X(sg, 20), DECK, REAR), (X(sg, 20), DECK, 40)], plate)
    deck = RED(.2) + hseam(43, 76) + smudge(20, 95, 18, 26, -1.8) + smudge(20, 30, 14, 34, -.9)
    b.box((12, 61, 73), (52, 62, REAR), None, up=deck, solid=False).facet = "t"

    # the nose: cheeks, falling shoulders and a flat bonnet, all behind one raked plane
    z1 = (4 + RAKE * (SHOULDER - 40 * DROP - 28)) / (1 - RAKE * DROP)   # where the frame's plane meets each edge
    z2 = z1 + 8 * RAKE / (1 - RAKE * DROP)
    y1, y2 = belt(z1), belt(z2) + 8
    inside = ("graphite", -.6)
    for sg in (-1, 1):
        poly(b, [(X(sg, half(4)), 28, 4), (X(sg, 26), 28, 40), (X(sg, 26), SHOULDER, 40), (X(sg, half(z1)), y1, z1)], livery, back=inside).clean = True
        poly(b, [(X(sg, half(z1)), y1, z1), (X(sg, 26), SHOULDER, 40), (X(sg, 20), DECK, 40), (X(sg, half(z2) - 6), y2, z2)], livery, back=inside).clean = True
    poly(b, [(X(-1, half(z2) - 6), y2 - 2 * DROP, z2 - 2), (X(1, half(z2) - 6), y2 - 2 * DROP, z2 - 2), (X(1, half(CAB) - 6), belt(CAB) + 8, CAB), (X(-1, half(CAB) - 6), belt(CAB) + 8, CAB)], black, back=inside).clean = True

    # the intake: a heavy frame, four blades, and the first compressor stage behind them
    N = (0, .514, -.857)
    n0 = len(b.boxes)
    P = [(X(sg, d), y, face(y)) for sg, d, y in ((-1, 20.6, 29), (-1, 20.9, y1 - 1.6), (-1, 16, y2 - 1.8), (1, 16, y2 - 1.8), (1, 20.9, y1 - 1.6), (1, 20.6, 29))]
    rim = fill("char", 1.5) + bolts(x=1, pitch=6)
    for p, q in zip(P, P[1:] + P[:1]):
        l = math.dist(p, q)
        g = [(k - j) / l * 1.2 for j, k in zip(p, q)]
        boom(b, [j - k for j, k in zip(p, g)], [j + k for j, k in zip(q, g)], 4, 6, rim, fill("char", .5), up=N)
    for q in b.boxes[n0:]:
        q.clean = True
    b.box((11, 28, 7), (53, 29, 30), None, up=fill("graphite", -.8), solid=False)
    b.box((10, 28, 28), (54, 57, 29), None, north=dark + Paint(lambda f: [f.set(i, j, None) for i in range(f.w) for j in range(f.h) if abs(i + .5 - 22) > min(22, 23.5 - max(0, 21 - j) * .75)] and None), solid=False)
    bell = Paint(lambda f: [f.set(i, j, T("steel", -1 + (j < 15) * .8)) for i in range(f.w) for j in range(f.h) if 13.6 < math.hypot(i + .5 - 15, j + .5 - 15) < 15] and None)
    b.box((17, 26, 26), (47, 56, 27), None, north=bell, solid=False)
    stage = m.part("compressor", anim=anim("spin", (32, 41, 24), (0, 0, 1), "work", scale=720))
    stage.box((18, 27, 24), (46, 55, 25), None, north=fan("steel", .2, 11), solid=False)
    stage.box((28, 37, 20), (36, 45, 24), fill("steel", -.6), north=fill("steel", -.1) + box(2, 2, 4, 4, "steel", .7), only=("north", "east", "west", "up", "down"))
    for k, y in enumerate((33, 38, 43, 48)):
        d, z = (19, 19, 19, 17)[k], round(face(y + 1))
        b.box((32 - d, y, z), (32 + d, y + 2, z + 6), fill("steel", -.5), up=fill("steel", -.7), down=fill("char", -.8), solid=False)
    for x in (21, 40):
        b.box((x, 29, 6), (x + 3, 55, 8), fill("char", .4), only=("north", "east", "west"), rot=("x", 31, (x, 29, 6)), solid=False)

    # plough, with a lamp low in each corner
    for sg in (-1, 1):
        def blade(x, y, z):
            if y > 26 or y < 15:
                return T("char", 1.2) if y > 26 else T("steel", -.2)
            return T("char", .1 - 1.2 * (int(abs(x - 32)) % 8 == 0))
        poly(b, [(X(sg, 0), 12, -1), (X(sg, 23), 12, 11), (X(sg, 23), 28, 11), (X(sg, 0), 28, 2)], blade)
        x = X(sg, 17) - 3
        b.box((x, 20, 3), (x + 6, 26, 9), fill("char", .7), north=fill("char", .7) + light(1, 1, 4, 4, "sodium", 1), only=("north", "east", "west", "up", "down"))
    coupler(b, 4, -1, 11, 4)

    # the cab: a low scoop over the intake, screen and cheeks one black band
    def screen(x, y, z):
        a = abs(x - 32)
        if 1.2 < a < 17.5 - (y - 61) * .42 and 62.6 < y < 71.4:
            q = int(x + y * 1.3) % 17
            return ("glass", 1 + (y > 67) + (2 if 3 <= q < 7 or q == 9 else 0))
        return T("rubber", .4)
    foot = belt(CAB) + 7.4
    poly(b, [(12.4, foot, CAB - 61 + foot), (51.6, foot, CAB - 61 + foot), (46, 73, 46), (18, 73, 46)], screen)
    for sg in (-1, 1):
        def flank(x, y, z):
            u = z - (y - 61)
            if 62.6 < y < 71.4 and (38 < u < 48 or 50 < z < 61):
                q = int(z + y) % 13
                return ("glass", 1 + (y > 67) + (2 if 3 <= q < 6 else 0))
            return T("rubber", .4) if u < 49 or 62 < y < 72 and z < 62 else T("railred", .2)
        poly(b, [(X(sg, 19.6), 59.6, CAB - 1.4), (X(sg, 19.6), 59.6, 74), (X(sg, 14), 73, 74), (X(sg, 14), 73, 46)], flank)
    b.box((18, 72, 46), (46, 73, 74), None, up=RED(.3) + hseam(18) + bolts(x=1, pitch=5) + bolts(x=-2, pitch=5), solid=False)
    b.box((13, 61, 73), (51, 73, 74), None, solid=False, south=RED() + louvre(12, 3, 14, 7) + Paint(
        lambda f: [f.set(i, j, None) for j in range(f.h) for i in range(f.w) if abs(i + .5 - 19) > 14.3 + j * 5 / 12] and None))
    b.box((16, 61, 48), (48, 72, 72), None)
    b.box((17, 73, 43), (47, 75, 52), fill("graphite", 1), up=fill("graphite", 1.4))                 # the brow
    b.box((26, 75, 45), (38, 79, 52), fill("graphite", 1), north=fill("char", .8) + light(1, 1, 4, 2, "sodium", 1) + light(7, 1, 4, 2, "sodium", 1))
    for x in (22, 40):                                           # horns
        b.box((x, 74, 55), (x + 2, 76, 64), fill("char", .9), solid=False)

    # silencer drum, half sunk in the roof, and the exhaust it feeds
    def drum(a):
        if a in (3, 20, 37, 54):
            return "char", 1.2
        if a in (4, 21, 38, 55):
            return "char", -1
        return ("rust", -.2 + .5 * h01(a, 3)) if a > 44 + 6 * h01(a, 1) else ("steel", -1.5 + .3 * h01(a, 2))
    cap = fill("char", .6) + bolts(y=4, pitch=5)
    hcyl(b, "z", (62, 32), 12, 80, 140, drum, (cap, None), n=8)
    for z in (88, 120):
        for x0 in (16, 42):
            b.box((x0, 62, z), (x0 + 6, 67, z + 5), fill("char", .6), only=("east", "west", "north", "south", "up"))
    b.box((15, 62, 138), (49, 72, 184), None, up=fill("char", .5) + bolts(x=1, pitch=5) + bolts(x=-2, pitch=5), side=fill("char", .4) + bolts(y=1, pitch=5) + ribs(12, 2, .7, start=5))
    for z in (142, 156, 170):                                    # three wide throats, splitters down in the dark
        throat = fill("char", .9) + box(1, 1, 28, 9, "rust", -.4) + box(2, 2, 26, 7, "oil", -1.4) + box(2, 7, 26, 2, "rust", -1.3) + box(14, 2, 2, 7, "rust", -.9)
        b.box((17, 72, z), (47, 76, z + 11), fill("rust", -1), up=throat)
    for z in (76, 186):
        for x in (14, 48):
            lug(b, x, 62, z, "z", s=6)

    # rear wall: gangway door, tail lamps
    def gable(f):
        for j in range(8):
            for i in range(f.w):
                if abs(i + .5 - 26) > 20.3 + j * .75:
                    f.set(i, j, None)
    end = RED() + box(17, 2, 18, 32, "rubber", .6) + door(20, 3, 12, 30) + glazing(23, 7, 6, 8) + Paint(lambda f: [f.rect(x, 22, 17, 2, T("cream", .1)) for x in (0, 35)] and None) \
        + light(5, 15, 5, 2, "red", 0) + light(-6, 15, 5, 2, "red", 0) + Paint(lambda f: f.rect(0, 32, 52, 2, T("char", .5))) + Paint(gable)
    b.box((6, 28, REAR - 1), (58, 62, REAR), None, south=end, solid=False)
    b.box((8, 18, REAR - 5), (56, 28, REAR), fill("char", .3), south=fill("char", .3) + hazard(0, 1, 12, 8, 4) + hazard(-1, 1, 12, 8, 4))
    coupler(b, REAR, 1, 17)

    # steps and grab rails: how the driver gets up
    for x, d in ((4, "west"), (59, "east")):
        for z in (44, 60):
            b.box((x, 32, z), (x + 1, 54, z + 1), fill("steel", .4), only=(d, "north", "south"), solid=False)
        b.box((x + (1 if d == "west" else -1), 12, 47), (x + (2 if d == "west" else 0), 29, 57), ladder("steel", .3), only=("east", "west"), solid=False)
    return m


# ---- the wagon ---------------------------------------------------------------------
def wagon():
    m = Model("cargo-wagon", (2, 5), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    bogie(m, b, 31, "axle_a", (-14, 14), 8), bogie(m, b, 129, "axle_b", (-14, 14), 8)
    b.box((24, 23, 5), (40, 33, 155), fill("char", 0), only=("east", "west", "down"))
    b.box((45, 16, 64), (52, 30, 96), fill("char", .3) + door(3, 2, 12, 10) + door(17, 2, 12, 10), only=("east", "north", "south", "down"))
    hcyl(b, "z", (23, 16), 5, 64, 96, lambda a: ("char", 1 if a in (4, 27) else .3), (fill("char", .4), fill("char", .4)), n=8)
    for z, s, d in ((0, -1, "north"), (155, 1, "south")):
        b.box((7, 22, z), (57, 33, z + 5), fill("char", .1), **{d: fill("char", .3) + bolts(y=2, pitch=7) + hazard(1, 2, 12, 8, 4) + hazard(-2, 2, 12, 8, 4)})
        coupler(b, z if s < 0 else z + 5, s)
    sill = fill("char", .4) + shade(0, 0, 999, 1, .8)
    b.box((6, 32, 0), (58, 37, 160), sill, up=fill("rust", -.8) + hseam(40, 80, 120) + smudge(26, 80, 40, 90, -.8), east=sill + pocket(56, 94, y=1, w=10, h=3), west=sill + pocket(56, 94, y=1, w=10, h=3))
    # tub: heavy riveted plate between pressed posts
    sd = RED() + bolts(y=2, pitch=4) + bolts(y=-3, pitch=4) + stripes(62) + run(30, 3, 18) + run(77, 3, 24) + run(119, 3, 16) + smudge(80, 30, 60, 7, -.8)
    ins = fill("rust", -.5) + shade(0, 16, 200, 20, -.7) + vseam(26, 52, 78, 104, 130)
    tw, te = text("W40", 85, 7) + text("60T", 109, 7), text("W40", 59, 7) + text("60T", 33, 7)
    b.box((8, 37, 2), (11, 62, 158), None, west=sd + tw, east=ins), b.box((53, 37, 2), (56, 62, 158), None, east=sd + te, west=ins)
    en = RED() + bolts(y=2, pitch=4) + ribs(14, 3, .8, start=9) + stripes(62)
    b.box((11, 37, 2), (53, 62, 5), None, north=en, south=ins), b.box((11, 37, 155), (53, 62, 158), None, south=en, north=ins)
    b.box((8, 37, 2), (11, 62, 5), None, north=RED() + stripes(62)), b.box((53, 37, 2), (56, 62, 5), None, north=RED() + stripes(62))
    b.box((8, 37, 155), (11, 62, 158), None, south=RED() + stripes(62)), b.box((53, 37, 155), (56, 62, 158), None, south=RED() + stripes(62))
    for z in (2, 27, 53, 78, 103, 129, 154):
        for x0, x1, d in ((5, 8, "west"), (56, 59, "east")):
            b.box((x0, 33, z), (x1, 63, z + 4), RED(), only=(d, "north", "south"), **{d: RED(.3) + bolts(x=1, pitch=5) + stripes(63)})
    rim = RED(.35)
    b.box((4, 62, 0), (12, 65, 160), rim, up=rim + bolts(x=3, pitch=8)), b.box((52, 62, 0), (60, 65, 160), rim, up=rim + bolts(x=3, pitch=8))
    b.box((12, 62, 0), (52, 65, 6), rim), b.box((12, 62, 154), (52, 65, 160), rim)
    for z in (52, 104):
        b.box((11, 55, z), (53, 59, z + 4), fill("char", .3), up=fill("char", .6))
    for z in (28, 128):
        for x in (7, 55):
            lug(b, x, 65, z + 2, "z")
    for x0, z in ((4, 145), (59, 7)):
        b.box((x0, 16, z), (x0 + 1, 62, z + 8), ladder("cream", 0), only=("east", "west"), solid=False)
    return m


def models():
    return [loco(), wagon()]

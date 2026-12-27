"""Fast freight: a streamlined cab-unit diesel and the riveted gondola it hauls.
The nose is lofted from flat plates between cross-sections (`poly`), so it rakes
and rounds; one cream stripe runs from its point down the whole train at one
height. Rail red over black running gear. The locomotive faces north."""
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
from shapes import hcyl, lamp, lug, round_cap, sheet               # noqa: E402

RAIL, TOP = (18, 43), 11                                         # Field Plant's track: west edge of each rail head, its height
STRIPE, PIN = (41, 46), 38                                       # the livery, in heights above the ground; the wagon keeps it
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
REAR = 189
S = [(3, 12, 36, 9, 40, 5, 42), (10, 19, 43, 15, 49, 8, 52), (22, 24, 48, 20, 54, 12, 57), (38, 26, 50, 22, 57, 14, 60)]   # nose stations: z, then half width and height at belt, shoulder, top


def wind(x, y):
    """Where the raked windscreen stands: two panes, swept back from a centre post."""
    return 38 + (y - 60) * .66 + abs(x - 32) * .2


def livery(x, y, z):
    """Nose paint: the stripe drops along the nose and closes at its point."""
    c = 43.5 - 9.5 * max(0, (40 - z) / 37) ** 1.4
    if y < 30:
        return T("char", .5)
    if abs(y - c) < 2.5:
        return T("cream", .2)
    if 5 <= c - y < 6:
        return T("cream", -.3)
    return T("railred", .1 - (1.5 if abs(z - 38.4) < .5 or abs(z - 22) < .5 and y > c else 0))


def porthole(cx, cy, r=6):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = math.hypot(x + .5 - cx, y + .5 - cy)
                if q < r:
                    k = (x + y) % 9
                    f.set(x, y, ("glass", 1 + (y < cy - 1) + (2 if 3 <= k < 5 else 0)) if q < r - 1.7 else T("steel", .5 if y < cy else -.6))
                elif q < r + .9 and y > cy:
                    add(f, x, y, -1.3)
    return Paint(fn)


def glazing(x, y, w, h):
    def fn(f):
        f.rect(x - 1, y - 1, w + 2, h + 2, T("rubber", 0))
        for j in range(h):
            for i in range(w):
                q = (i + j) % 20
                f.set(x + i, y + j, ("glass", 1 + (j < h * .4) + (2 if 4 <= q < 8 or q == 10 else 0)))
    return Paint(fn)


def grille(x, y, w, h):
    """Air intake: upright bars over the dark, in a bolted frame."""
    def fn(f):
        for j in range(-1, h + 1):
            for i in range(-1, w + 1):
                if i in (-1, w) or j in (-1, h):
                    f.set(x + i, y + j, T("char", 1 if j < 0 else .3))
                else:
                    f.set(x + i, y + j, T("steel", -.3 - (j == 0)) if i % 3 == 1 else T("char", -.4) if j == h // 2 else T("ink", 0))
    return Paint(fn)


def stripes(top):
    """The livery on an upright side whose upper edge is at height `top`."""
    return box(0, top - STRIPE[1], 999, STRIPE[1] - STRIPE[0], "cream", .1) + shade(0, top - STRIPE[0], 999, 1, -1) + box(0, top - PIN - 1, 999, 1, "cream", -.3)


def wide(x, y, w, h, m, d=0):
    return Paint(lambda f: f.rect(x, y, min(w, f.w - x), h, T(m, d)))


def loco():
    m = Model("locomotive", (2, 6), "none", res=32, contact=0, pose={"work": .3}, overhang=True)
    b = m.part("body")
    bogie(m, b, 44, "axle_a", (-20, 0, 20), 9), bogie(m, b, 150, "axle_b", (-20, 0, 20), 9)
    b.box((14, 21, 14), (50, 28, REAR - 1), fill("char", -1), only=("north", "south", "down"))
    b.box((8, 25, 18), (56, 28, REAR - 5), fill("char", -.6), only=("east", "west", "down"))
    # fuel tank between the bogies, air bottles along its foot
    t = fill("char", .4) + bolts(y=1, pitch=6) + vseam(14, 28) + text("DIESEL", 5, 6) + run(31, 1, 9, "oil")
    b.box((8, 13, 78), (56, 28, 116), fill("char", .1), east=t, west=t, only=("east", "west", "north", "south", "down"))
    # upright sides, cut away at the front along the windscreen
    Z = 38

    def cut(p):
        def fn(f):
            p(f)
            for j in range(f.h):
                for i in range(f.w):
                    if Z + i + .5 < wind(58, 64 - j - .5) - 1.1:
                        f.set(i, j, None)
        return Paint(fn)
    s = RED() + hseam(2, x0=8) + bolts(y=1, pitch=5, start=12) + stripes(64) + Paint(lambda f: f.rect(0, 34, f.w, 2, T("char", .5)))
    s += vseam(35, 73, 111, y1=34) + shade(35, 18, 1, 5, 1.3) + shade(73, 18, 1, 5, 1.3)
    s += glazing(10, 5, 10, 10) + door(22, 3, 12, 31) + glazing(25, 6, 6, 9)
    for x in (43, 81, 119):
        s += porthole(x, 10)
    for x in (52, 90, 128):
        s += grille(x, 5, 18, 11) + run(x + 13, 17, 12) + smudge(x + 9, 19, 12, 12, -1.3)
    for x in (39, 90, 121):
        s += door(x, 27, 12, 7, False)
    s += pocket(76, 137, y=29, w=10, h=3)
    w = cut(s) + text("A07", 56, 28) + text("104T", 104, 28)
    e = flip(cut(s)) + text("104T", 151 - 119, 28) + text("A07", 151 - 67, 28)
    b.box((6, 28, Z), (58, 64, REAR), None, east=e, west=w, solid=False).facet = "l"
    for lo, hi in (((8, 28, 46), (56, 64, REAR - 2)), ((14, 64, 52), (50, 74, REAR - 2)), ((10, 28, 22), (54, 50, 46)), ((16, 28, 8), (48, 44, 22))):
        b.box(lo, hi, None)                                      # the solid inside, for the light
    # rolled shoulders and the roof
    for sg in (-1, 1):
        X = lambda d: 32 + sg * d                                # noqa: E731
        for (d0, y0), (d1, y1), k in (((26, 64), (22, 72), .15), ((22, 72), (14, 77), .3)):
            def plate(x, y, z, k=k):
                q = 1.4 if int(z) in (73, 111, 149) else 0
                return T("railred", k - q)
            poly(b, [(X(d0), y0, wind(X(d0), y0) - 1.2), (X(d0), y0, REAR), (X(d1), y1, REAR), (X(d1), y1, wind(X(d1), y1) - 1.2)], plate)
        # windscreen
        def screen(x, y, z):
            a = abs(x - 32)
            if 2 < a < 20.5 and 62 < y < 72.5 and a + (y - 62) * .55 < 24:
                q = int(x + y * 1.3) % 17
                return ("glass", 1 + (y > 68) + (2 if 3 <= q < 7 or q == 9 else 0))
            return T("rubber", .3) if 1 < a < 22 and 61 < y < 73.6 else T("railred", .2)
        poly(b, [(X(d), y, wind(X(d), y)) for d, y in ((0, 57), (26, 49), (26, 64), (22, 72), (14, 77), (0, 77))], screen, back=("railred", -.6))
        # the nose
        for A, B in zip(S, S[1:]):
            P = lambda q, i: (X(q[1 + 2 * i]), q[2 + 2 * i], q[0])       # noqa: E731
            poly(b, [(X(A[1]), 28, A[0]), P(A, 0), P(B, 0), (X(B[1]), 28, B[0])], livery).clean = True
            for i in (0, 1):
                for tri in ([P(A, i), P(A, i + 1), P(B, i + 1)], [P(A, i), P(B, i + 1), P(B, i)]):
                    poly(b, tri, livery).clean = True
        q = S[-1]                                                # the bonnet runs on under the windscreen
        poly(b, [(X(q[1]), q[2], q[0]), (X(q[3]), q[4], q[0]), (X(q[3]), q[4], 48), (X(q[1]), q[2], 48)], livery).clean = True
        # lamp fairing: a low spine that dies into the bonnet
        poly(b, [(X(5), 37, 2), (X(5), 48, 2), (X(3), 56, 20), (X(3), 46, 20)], livery).clean = True
        # plough
        def blade(x, y, z):
            if y > 25 or y < 14:
                return T("char", .9)
            return T("safety", .3) if y > 19 and int(abs(x - 32) + y) // 4 % 2 else T("ink") if y > 19 else T("char", .1)
        poly(b, [(X(0), 13, 0), (X(24), 13, 14), (X(24), 28, 18), (X(0), 28, 4)], blade)
    for A, B in zip(S, S[1:]):
        poly(b, [(32 - A[5], A[6], A[0]), (32 + A[5], A[6], A[0]), (32 + B[5], B[6], B[0]), (32 - B[5], B[6], B[0])], livery).clean = True
    A = S[0]
    poly(b, [(32 + g * d, y, A[0]) for g, d, y in ((-1, 12, 28), (1, 12, 28), (1, 12, 36), (1, 9, 40), (1, 5, 42), (-1, 5, 42), (-1, 9, 40), (-1, 12, 36))], livery)

    def roofcut(f):
        for j in range(f.h):
            for i in range(f.w):
                if 48 + j + .5 < wind(18 + i + .5, 77):
                    f.set(i, j, None)
    roof = fill("char", .5) + chequer(3, 24, 22, 200) + box(0, 0, 28, 20, "railred", .3) + hseam(19, 60, 100) + bolts(x=1, pitch=6) + bolts(x=-2, pitch=6) + smudge(14, 42, 13, 20, -1.8) + Paint(roofcut)
    b.box((18, 76, 48), (46, 77, REAR), None, up=roof, solid=False).facet = "t"
    # rear: a gangway door in its rubber, tail lamps, lifting eyes
    def gable(f):
        for j in range(f.h):
            for i in range(f.w):
                a, y = abs(i + .5 - 26), 77 - j - .5
                if y > 64 and a > .7 + (26 - (y - 64) * .5 if y < 72 else 22 - (y - 72) * 1.6):
                    f.set(i, j, None)
    end = RED() + bolts(y=15, pitch=6) + box(17, 8, 18, 41, "rubber", .6) + door(20, 11, 12, 37) + glazing(23, 15, 6, 8) \
        + Paint(lambda f: [f.rect(x, 31, 15 if x else 14, 5, T("cream", .1)) for x in (0, 37)] and None) + light(5, 21, 4, 4, "red", 0) + light(-6, 21, 4, 4, "red", 0) \
        + Paint(lambda f: f.rect(0, 47, 52, 2, T("char", .5))) + Paint(gable)
    b.box((6, 28, REAR - 1), (58, 77, REAR), None, south=end, solid=False)
    b.box((8, 18, REAR - 5), (56, 28, REAR), fill("char", .3), south=fill("char", .3) + hazard(0, 1, 12, 8, 4) + hazard(-1, 1, 12, 8, 4))
    coupler(b, REAR, 1, 18), coupler(b, 4, -1, 11, 4)
    # headlamp in its cowl, marker lamps on the cheeks
    q = S[-1]
    poly(b, [(32 - q[5], q[6], q[0]), (32 + q[5], q[6], q[0]), (32 + q[5], q[6], 46), (32 - q[5], q[6], 46)], livery).clean = True
    poly(b, [(27, 48, 2), (37, 48, 2), (35, 56, 20), (29, 56, 20)], livery).clean = True
    b.box((27, 38, 2), (37, 48, 3), None, north=RED(.2) + box(1, 1, 8, 8, "char", -.6) + light(2, 2, 6, 6, "sodium", 1) + light(3, 3, 3, 3, "sodium", 2), solid=False)
    # roof line: exhausts, one long radiator hatch, horns, eyes
    for z in (82, 98):
        b.box((25, 77, z), (39, 81, z + 9), fill("rust", -.9), up=fill("rust", -.6) + box(2, 2, 10, 5, "oil", -1))
    top = fill("char", .7) + bolts(x=1, pitch=6) + bolts(x=-2, pitch=6)
    for k in range(3):
        top += Paint(lambda f, k=k: [f.set(i, j, T("ink", 0)) for i in range(f.w) for j in range(f.h) if math.hypot(i + .5 - 13, j + .5 - 13 - 24 * k) < 11] and None)
    b.box((19, 77, 112), (45, 80, 186), fill("char", .4) + louvre(2, 0, 999, 3), up=top)
    for k in range(3):
        z = 125 + 24 * k
        f = m.part("fan%d" % k, anim=anim("spin", (32, 0, z), (0, 1, 0), "work", scale=400))
        f.box((22, 80, z - 10), (42, 81, z + 10), None, up=fan("steel", -.5, 7), solid=False)
    for x in (25, 36):
        b.box((x, 78, 56), (x + 3, 81, 66), fill("steel", -.2)), b.box((x + 1, 77, 60), (x + 2, 78, 62), fill("char", 0), only=("east", "west", "north", "south"))
    for z in (72, 108):
        for x in (15, 47):
            lug(b, x, 74, z, "z", s=6)
    # steps and grab rails: how the driver gets up
    for x, d in ((4, "west"), (59, "east")):
        for z in (59, 73):
            b.box((x, 33, z), (x + 1, 60, z + 1), fill("steel", .4), only=(d, "north", "south"), solid=False)
        b.box((x + (1 if d == "west" else -1), 12, 61), (x + (2 if d == "west" else 0), 29, 71), ladder("cream", 0), only=("east", "west"), solid=False)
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
    sd = RED() + bolts(y=2, pitch=4) + bolts(y=-3, pitch=4) + stripes(68) + run(30, 3, 18) + run(77, 3, 24) + run(119, 3, 16) + smudge(80, 30, 60, 7, -.8)
    ins = fill("rust", -.5) + shade(0, 16, 200, 20, -.7) + vseam(26, 52, 78, 104, 130)
    tw, te = text("W40", 85, 7) + text("60T", 109, 7), text("W40", 59, 7) + text("60T", 33, 7)
    b.box((8, 37, 2), (11, 68, 158), None, west=sd + tw, east=ins), b.box((53, 37, 2), (56, 68, 158), None, east=sd + te, west=ins)
    en = RED() + bolts(y=2, pitch=4) + ribs(14, 3, .8, start=9) + stripes(68)
    b.box((11, 37, 2), (53, 68, 5), None, north=en, south=ins), b.box((11, 37, 155), (53, 68, 158), None, south=en, north=ins)
    b.box((8, 37, 2), (11, 68, 5), None, north=RED() + stripes(68)), b.box((53, 37, 2), (56, 68, 5), None, north=RED() + stripes(68))
    b.box((8, 37, 155), (11, 68, 158), None, south=RED() + stripes(68)), b.box((53, 37, 155), (56, 68, 158), None, south=RED() + stripes(68))
    for z in (2, 27, 53, 78, 103, 129, 154):
        for x0, x1, d in ((5, 8, "west"), (56, 59, "east")):
            b.box((x0, 33, z), (x1, 69, z + 4), RED(), only=(d, "north", "south"), **{d: RED(.3) + bolts(x=1, pitch=5) + stripes(69)})
    rim = RED(.35)
    b.box((4, 68, 0), (12, 71, 160), rim, up=rim + bolts(x=3, pitch=8)), b.box((52, 68, 0), (60, 71, 160), rim, up=rim + bolts(x=3, pitch=8))
    b.box((12, 68, 0), (52, 71, 6), rim), b.box((12, 68, 154), (52, 71, 160), rim)
    for z in (52, 104):
        b.box((11, 60, z), (53, 64, z + 4), fill("char", .3), up=fill("char", .6))
    for z in (28, 128):
        for x in (7, 55):
            lug(b, x, 71, z + 2, "z")
    for x0, z in ((4, 145), (59, 7)):
        b.box((x0, 16, z), (x0 + 1, 68, z + 8), ladder("cream", 0), only=("east", "west"), solid=False)
    return m


def models():
    return [loco(), wagon()]

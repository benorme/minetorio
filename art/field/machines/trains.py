"""Trains: one hexagonal bar of railway red, sawn into lengths on a slant."""
import math
from kit import anim, Model
from kit.paint import Paint
from painters import (
    _G, add, bolts, box, chequer, door, door as leaf, fan, fill, frame, h01, hazard, hseam, ladder, light, louvre, noise, NOTHING, rail, recess,
    ribs, run, shade, slots, smudge, T, text, vseam)
from shapes import _cross, _dot, bar, FACES, hcyl, lamp, lug, round_cap, sheet, strut, vcyl
from contextlib import contextmanager


# ==== locomotive, cargo-wagon ==== from fp-loco-b/train.py
# The train as one extrusion: a hexagonal steel bar, sawn into lengths on one slant.
#
# Section (half width at a height): 20 at the underside (26), 28 at the crease (41),
# 18 at the roof (65). Both sloping sides are whole-number triangles, 17 and 26 long.
# Every cut runs back 3 for every 4 it climbs. The engine is authored facing north.

RED, K = "railred", .75
LOW, MIDL, TOP = (20, 26), (28, 41), (18, 65)                    # the section: (half width, height)
RAIL, HEAD, R = (18, 43), 11, 8                                  # as Field Plant's track
UP, OUT = (0, .8, .6), (0, .6, -.8)                              # along a cut, and out of a leading cut
red = lambda d=0: fill(RED, d)                                   # noqa: E731
dark = lambda d=0: fill("char", d)                               # noqa: E731


def cut(z, y):
    """Where a cut that starts at z on the underside stands at height y."""
    return z + (y - LOW[1]) * K


# ---- plates at any angle -----------------------------------------------------------
def obox(b, C, t, u, w, h, d, paint, **kw):
    """A box w along t, h along u, d along t x u, centred on C. Its faces keep
    their names from standing upright: south is out, up is the far end of u."""
    n = _cross(t, u)
    M = [[t[k], u[k], n[k]] for k in range(3)]
    c = max(-1, min(1, (M[0][0] + M[1][1] + M[2][2] - 1) / 2))
    a = math.acos(c)
    if a > math.pi - 1e-3:
        v = [math.sqrt(max(0, (M[k][k] + 1) / 2)) for k in range(3)]
        m = v.index(max(v))
        ax = tuple(v[k] if k == m else (M[m][k] + M[k][m]) / 4 / v[m] for k in range(3))
    else:
        s = 2 * math.sin(a)
        ax = (M[2][1] - M[1][2]) / s, (M[0][2] - M[2][0]) / s, (M[1][0] - M[0][1]) / s
    dim, best = (w, h, d), None
    for i in range(343):
        lo = [round(C[k] - dim[k] / 2) + (i // 7 ** k) % 7 - 3 for k in range(3)]
        e = [C[k] - lo[k] - dim[k] / 2 for k in range(3)]
        q = abs(_dot(e, ax)) + .002 * math.sqrt(_dot(e, e))
        if best is None or q < best[0]:
            best = q, lo, e
    _, lo, e = best
    al = _dot(e, ax)
    e = [e[k] - al * ax[k] for k in range(3)]
    q, f = _cross(ax, e), 1 / (2 * math.tan(a / 2)) if a < math.pi - 1e-3 else 0
    pivot = tuple(round(lo[k] + dim[k] / 2 + e[k] / 2 + q[k] * f, 4) for k in range(3))
    x = b.box(lo, [lo[k] + dim[k] for k in range(3)], paint, solid=False, rot=(ax, round(math.degrees(a), 5), pivot), **kw)
    x.facet, x.plain = "lrtb", True
    return x


def half(y):
    """The bar's half width at height y."""
    return LOW[0] + (y - LOW[1]) * 8 / 15 if y < MIDL[1] else MIDL[0] - (y - MIDL[1]) * 10 / 24


def unit(v):
    l = math.sqrt(_dot(v, v))
    return tuple(k / l for k in v)


def corner(side, p, z):
    return (32 + side * p[0], p[1], cut(z, p[1]))


def flank(b, side, p, q, z0, z1, paint, ends=(1, 1), inner=None):
    """One long sloping side of the bar, from cut z0 to cut z1. `paint(S)` gets
    its layout: S(z, w) is the texel where a mark w wide starting at z begins,
    S.h the height. ends: 1 where the plate stops on a cut, 0 square."""
    dx, dy = side * (q[0] - p[0]), q[1] - p[1]
    L = math.hypot(dx, dy)
    a0, a1 = min(cut(z0, p[1]), cut(z0, q[1])) if ends[0] else z0, max(cut(z1, p[1]), cut(z1, q[1])) if ends[1] else z1
    a0, a1 = math.floor(a0), math.ceil(a1)
    W, H = a1 - a0, round(L)
    t, u = (0, 0, -side), (dx / L, dy / L, 0)
    n = _cross(t, u)
    C = (32 + side * (p[0] + q[0]) / 2 - n[0] / 2, (p[1] + q[1]) / 2 - n[1] / 2, (a0 + a1) / 2)

    def S(z, w=0):
        return round(z - a0) if side < 0 else round(a1 - z - w)
    S.w, S.h, S.side = W, H, side
    S.at = lambda i, j: (a0 + i + .5 if side < 0 else a1 - i - .5, q[1] - (j + .5) / H * dy)      # (z, y) of a texel

    def trim(p, sd):
        def fn(f):
            p(f)
            for j in range(f.h):
                y = q[1] - (j + .5) / f.h * dy
                for i in range(f.w):
                    z = a0 + i + .5 if sd < 0 else a1 - i - .5
                    if ends[0] and z < cut(z0, y) + 1 or ends[1] and z > cut(z1, y) - 1:
                        f.set(i, j, None)
        return Paint(fn)
    return obox(b, C, t, u, W, H, 1, None, south=trim(paint(S), side), north=inner and trim(inner, -side))


def band(b, side, p, q, z, back, w, d, proud, paint, grow=1, **kw):
    """The bar's sawn edge on one side: a strap w wide along the cut, d deep.
    back: 1 at a leading cut, -1 at a trailing one."""
    A, B = corner(side, p, z), corner(side, q, z)
    e = tuple(j - i for i, j in zip(A, B))
    L = math.sqrt(_dot(e, e))
    u = unit(e)
    n = unit((side * (q[1] - p[1]), p[0] - q[0], 0))
    t = _cross(u, n)
    s = t if t[2] * back > 0 else tuple(-k for k in t)
    C = [(A[k] + B[k]) / 2 + s[k] * w / 2 + n[k] * (proud - d / 2) - (u[k] * grow / 2 if p == MIDL else 0) for k in range(3)]      # the upper strap stops level with the top
    return obox(b, C, t, u, w, round(L) + grow, d, paint, **kw)


def plate(b, side, p, q, z0, z1, h0, h1, out, paint, d=1, only=("south",), **kw):
    """A flat piece lying on a sloping side: z0 to z1, h0 to h1 up the slope from p."""
    dx, dy = side * (q[0] - p[0]), q[1] - p[1]
    L = math.hypot(dx, dy)
    t, u = (0, 0, -side), (dx / L, dy / L, 0)
    n, h = _cross(t, u), (h0 + h1) / 2
    C = (32 + side * p[0] + u[0] * h + n[0] * (out - d / 2), p[1] + u[1] * h + n[1] * (out - d / 2), (z0 + z1) / 2)
    return obox(b, C, t, u, z1 - z0, h1 - h0, d, paint, only=only, **kw)


def face(b, z, y0, y1, x0, x1, out, paint, lead=True, d=1, only=("south",), **kw):
    """A plate lying in a cut, from y0 to y1; `out` is how far it stands off it."""
    s = 1 if lead else -1
    t, n = (-s, 0, 0), tuple(s * k for k in OUT)
    ym = (y0 + y1) / 2
    C = ((x0 + x1) / 2, ym + n[1] * (out - d / 2), cut(z, ym) + n[2] * (out - d / 2))
    return obox(b, C, t, UP, x1 - x0, round((y1 - y0) * 1.25), d, paint, only=only, **kw)


def section(paint, y0=LOW[1], y1=TOP[1]):
    """Trim a plate lying in a cut to the bar's section, a hair inside it."""
    def fn(f):
        paint(f)
        for j in range(f.h):
            h = half(y1 - (j + .5) / f.h * (y1 - y0))
            for i in range(f.w):
                if abs(i + .5 - f.w / 2) > h - 1.5:
                    f.set(i, j, None)
    return Paint(fn)


# ---- running gear --------------------------------------------------------------------
def disc(f):
    """A solid rolled wheel, bright only on its tread."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            f.set(x, y, None if r > c + .1 else T("steel", .6) if r > c - 1.4 else T("char", -.8 if r > c - 3 else .3 if r > 2.5 else 1.2))


def bogie(m, b, zs, name):
    """Axles in a fabricated frame: a deep beam, axle boxes hung from it, coil springs."""
    for i, q in enumerate(zs):
        a = m.part("%s%d" % (name, i), anim=anim("spin", (32, HEAD + R, q), (1, 0, 0), "travel", scale=-360))
        for x in RAIL:
            a.box((x, HEAD, q - R), (x + 3, HEAD + 2 * R, q + R), None, east=Paint(disc), west=Paint(disc), solid=False).facet = "lrtb"
        a.box((21, HEAD + R - 2, q - 2), (43, HEAD + R + 2, q + 2), fill("steel", -1.6), only=("up", "down", "north", "south"))
    lo, hi = zs[0] - 8, zs[-1] + 8
    for x0, x1, o in ((11, 15, "west"), (49, 53, "east")):
        beam = fill("iron", .4) + shade(0, 0, 200, 1, .9) + shade(0, 5, 200, 1, -.9) + bolts(y=2, pitch=6, start=2)
        b.box((x0, 18, lo), (x1, 24, hi), fill("iron", -.4), only=(o, "north", "south", "down"), **{o: beam})
        for q in zs:
            ab = fill("iron", .6) + frame("iron", .4, 1) + box(3, 3, 4, 4, "char", -.4) + box(4, 4, 2, 2, "steel", 0)
            b.box((x0 - 1, 13, q - 5), (x1 + 1, 22, q + 5), fill("iron", -.3), only=(o, "north", "south", "down"), **{o: ab})
        for q, r in zip(zs, zs[1:]):                              # springs between the boxes
            c, w = (q + r) // 2, min(4, (r - q - 10) // 2)
            b.box((x0, 13, c - w), (x1, 19, c + w), fill("char", -.6), only=(o,), **{o: fill("steel", -1) + slots((.9, -1.5))})


def coupler(b, z, d, reach=16):
    """An automatic coupler: a shank from under the sill, a head with its jaw."""
    k = lambda a, c: (min(z + d * a, z + d * c), max(z + d * a, z + d * c))                    # noqa: E731
    a, c = k(-6, reach - 6)
    b.box((29, 19, a), (35, 24, c), fill("char", .1), only=("up", "down", "east", "west"))
    a, c = k(reach - 6, reach)
    e = "north" if d < 0 else "south"
    b.box((28, 17, a), (36, 25, c), dark(.6), **{e: dark(.6) + frame("char", .9, 1) + box(2, 0, 4, 8, "ink", 0) + box(2, 2, 2, 4, "steel", .2)})


# ---- paint --------------------------------------------------------------------------
def big(s, x, y, m="stencil", d=0):
    """Road number: stencil letters at twice the size."""
    def fn(f):
        X = x
        for c in s:
            for j, r in enumerate(_G[c]):
                for i, q in enumerate(r):
                    if q == "#":
                        for a in (0, 1):
                            for e in (0, 1):
                                f.set(X + 2 * i + a, y + 2 * j + e, T(m, d + .2 - 1.0 * h01(X + 2 * i + a, y + 2 * j + e, 5)))
            X += 8
    return Paint(fn)


def coat(S, d=0, seed=0, low=False):
    """The bar's red: one calm sheet, faded in broad patches, washed down from
    the roof; the lower side carries what the wheels throw up."""
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                z, y = S.at(i, j)
                k = d + .5 * (noise(z, y * .35, 13, 11 + seed) - .5) + .3 * (noise(z, y * 2, 40, 12 + seed) - .5) + .28 * (h01(round(z), j, 13) - .5)
                t = T(RED, k)
                if low:
                    e = 1 - (y - LOW[1]) / 15
                    t = T(RED, k - 1.1 * e)
                    if e + .25 * noise(z, 0, 9, 15) + .3 * h01(round(z), j // 2, 14) > 1.12:      # brake dust and ballast, thick at the sill
                        t = T("rust", -1.5 + .5 * noise(z, y, 5, 16)) if h01(i, j, 19) > .5 else T("dirt", -1.9)
                f.set(i, j, t)
        if not low:                                              # rain runs, few and long
            for i in range(f.w):
                z = S.at(i, 0)[0]
                if h01(round(z), 3, 17 + seed) > .93:
                    n = 5 + int(15 * h01(round(z), 4, 18))
                    for j in range(n):
                        add(f, i, j + 1, -.55 * (1 - j / n))
    return Paint(fn)


def flat(d=0, seed=0):
    """The same red on a level or upright plate."""
    return Paint(lambda f: [f.set(i, j, T(RED, d + .8 * (noise(i, j, 17, 40 + seed) - .5) + .3 * (h01(i // 2, j // 2, 41) - .5))) for j in range(f.h) for i in range(f.w)] and None)


def within(x, y, w, h, paint):
    """`paint` worked into what is already there, inside a rectangle."""
    def fn(f):
        g = paint(f.crop(x, y, w, h))
        for j, row in enumerate(g.px):
            f.px[y + j][x:x + w] = row
    return Paint(fn)


def slant(S, z, w, paint):
    """`paint` only between two cuts, z to z + w at the underside."""
    def fn(f):
        g = paint(type(f)(f.w, f.h, pal=f.pal))
        for j in range(f.h):
            for i in range(f.w):
                Z, y = S.at(i, j)
                if cut(z, y) <= Z < cut(z + w, y) and g.px[j][i]:
                    f.px[j][i] = g.px[j][i]
    return Paint(fn)


def edge(d=0):
    """The sawn edge: steel plate worn bare and gone dull, bolted on."""
    return fill("alu", d - .25) + Paint(lambda f: [add(f, i, j, .6 * (noise(i, j, 11, 21 + f.h) - .5)) for j in range(f.h) for i in range(f.w)] and None) + (bolts(x=1, pitch=8, start=4, d=.8))


def hoops(b, z, back, paint, top=TOP, w=4, d=4, proud=1.0, **kw):
    for s in (-1, 1):
        for p, q in ((LOW, MIDL), (MIDL, top)):
            band(b, s, p, q, z, back, w, d, proud, paint, **kw).clean = True


def glazing(f):
    """Windscreen: two flat panes, a post, black rubber; sky in the upper part."""
    c = f.w // 2
    for j in range(f.h):
        for i in range(f.w):
            r = (i + j) % 34
            f.set(i, j, ("glass", 1 + (2 if j < f.h * .3 else 1 if j < f.h * .62 else 0) + (1 if 5 <= r < 11 or r == 13 else 0)))
    f.rect(c - 1, 0, 2, f.h, T("rubber", .4))
    f.rect(0, 0, f.w, 1, T("rubber", 0)), f.rect(0, f.h - 1, f.w, 1, T("rubber", 0))


def side_glass(S, z, z1, y0, y1):
    """The cab side window: it starts at the sawn edge, so the glass turns the corner."""
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                Z, y = S.at(i, j)
                if cut(z, y) <= Z < z1 and y0 <= y < y1:
                    e = Z > z1 - 1 or y < y0 + 1 or y >= y1 - 1 or abs(Z - (z1 - 12)) < .6
                    r = (Z + y) % 30
                    f.set(i, j, T("rubber", .2) if e else ("glass", 1 + (1 if y > y0 + 9 else 0) + (1 if r < 5 or 7 <= r < 9 else 0)))
    return Paint(fn)


def rod(b, z, p, q, out, w=1, paint=None, lead=True, d=1):
    """A thin bar standing off a cut, between two points (x, y)."""
    P, Q = ((v[0], v[1], cut(z, v[1])) for v in (p, q))
    e = tuple(j - i for i, j in zip(P, Q))
    n = OUT if lead else tuple(-k for k in OUT)
    C = [(P[k] + Q[k]) / 2 + n[k] * out for k in range(3)]
    return obox(b, C, _cross(unit(e), n), unit(e), w, round(math.sqrt(_dot(e, e))), d, paint, only=("south", "east", "west"))


# ---- the engine ---------------------------------------------------------------------
Z0, Z1, JOINT = 2, 178, 118                                      # cuts at the underside: front, tail, and where the cooler is bolted on
FRONT, REAR = (14, 31, 48), (132, 149, 166)
RF = TOP[1]


def loco():
    m = Model("locomotive", (2, 6), "none", res=32, contact=0, overhang=True, pose={"work": .3})
    b = m.part("body")
    bogie(m, b, FRONT, "axle_a"), bogie(m, b, REAR, "axle_b")
    a, j, c = round(cut(Z0, RF)), round(cut(JOINT, RF)), round(cut(Z1, RF))

    # the bar: two sloping sides to a flank, one sheet each, cut to cut
    def lower(S):
        p = coat(S, -.5, low=True)
        p += within(S(57, 12), 0, 12, 15, door(0, -8, 12, 22, handle=False) + box(1, -4, 10, 2, "steel", -1) + box(1, -8, 10, 2, "steel", -1))     # foot of the cab door, two toe-holds
        for z, w in ((78, 14), (94, 14)):
            p += within(S(z, w), 3, w, 10, door(0, 0, w, 9))
        return p + text("116T", S(152, 15), 5) + shade(0, 0, 400, 1, .7)

    def upper(S):
        p = coat(S, -.2) + side_glass(S, Z0 + 3, 50, 45.5, 61.5)
        p += within(S(57, 12), 5, 12, 21, door(0, 0, 12, 30) + box(3, 3, 6, 8, "rubber", 0) + box(4, 4, 4, 6, "glass", -1))
        p += big("07", S(94, 14), 9) + smudge(S(140), 0, 22, 13, -1.6)
        gr = fill("char", -.2) + louvre(0, 0, 400, 26)
        return p + slant(S, JOINT + 2, 80, gr + shade(0, 0, 400, 2, -1.5) + shade(0, 24, 400, 2, 1))
    for s in (-1, 1):
        flank(b, s, LOW, MIDL, Z0, Z1, lower).clean = True
        flank(b, s, MIDL, TOP, Z0, Z1, upper).clean = True
    hoops(b, Z0, 1, edge()), hoops(b, Z1, -1, edge())
    hoops(b, JOINT, 1, red(-.05) + bolts(x=1, pitch=5), w=4, d=2, proud=.6, grow=0, only=("south", "east", "west"))
    sill = dark(.1) + shade(0, 0, 200, 1, .9)
    b.box((12, 23, 3), (52, 26, 179), dark(-.8), east=sill, west=sill)
    for z in (70, 118):                                          # jacking pads, where it is lifted
        b.box((9, 22, z), (55, 27, z + 8), dark(.6), only=("east", "west", "north", "south", "up"), east=dark(.6) + box(2, 1, 4, 1, "safety", 0), west=dark(.6) + box(2, 1, 4, 1, "safety", 0))

    # roof: the cab, then a land either side of the slot the machinery sits down in
    b.box((14, RF - 3, a), (50, RF + 1, a + 4), edge(.3)).clean = True
    b.box((14, RF - 13, a + 4), (50, RF, 62), flat(-.2), up=flat(-.25) + hseam(20) + bolts(y=22, pitch=8, start=5) + text("07", 15, 9)).clean = True
    for x0, x1, o in ((14, 20, "east"), (44, 50, "west")):
        b.box((x0, RF - 2, 62), (x1, RF, c - 5), None, up=flat(-.15, x0) + bolts(x=2 if x0 < 32 else 3, pitch=9, start=4)).clean = True
        b.box((x0, RF - 13, 62), (x1, RF, c - 14), None, only=(o,), **{o: red(-.8) + shade(0, 5, 200, 9, -.8)}).clean = True
    b.box((14, RF - 3, c - 4), (50, RF + 1, c), edge(.3)).clean = True
    b.box((20, RF - 13, 62), (44, RF - 12, c - 14), None, up=dark(-1.4))
    b.box((14, RF - 3, j), (50, RF + 1, j + 3), red(0), up=flat(0) + bolts(y=1, pitch=5))
    b.box((23, RF - 12, 66), (41, RF - 3, 86), dark(.1), up=dark(.2) + frame("char", .7, 1) + louvre(2, 2, 14, 16))                              # air filter
    hcyl(b, "z", (RF - 7, 32), 7, 90, 124, lambda k: ("rust", -.6) if k in (3, 30) else ("steel", -1.3 + .5 * h01(k, 3)), (fill("char", .2), fill("char", .2)), n=8)     # silencer
    out = fill("char", .3) + smudge(6, 5, 9, 8, -1.6)
    b.box((24, RF - 12, 128), (40, RF + 3, 139), fill("char", 0) + smudge(6, 0, 12, 7, -1, "rust"), up=out + box(2, 2, 5, 7, "ink", 0) + box(9, 2, 5, 7, "ink", 0))        # exhaust
    def deck(f):
        """The cooler's top plate: two round wells, black inside a rolled lip."""
        fill("char", -.2)(f)
        for z in (164, 189):
            for y in range(f.h):
                for x in range(f.w):
                    q = math.hypot(x + .5 - 12, y + .5 + j + 3 - z)
                    if q < 11.6:
                        f.set(x, y, T("steel", -.9) if q > 10.5 else T("ink", 0))
    b.box((20, RF - 7, j + 3), (44, RF - 5, c - 8), None, up=Paint(deck))
    for i, z in enumerate((164, 189)):
        fn = m.part("fan%d" % i, anim=anim("spin", (32, 0, z), (0, 1, 0), "work", scale=400 * (1 - 2 * i)))
        fn.box((22, RF - 5, z - 10), (42, RF - 4, z + 10), None, up=fan("steel", -1.5, 5), solid=False)
        b.box((20, RF - 3, z - 1), (44, RF - 2, z + 1), None, up=fill("steel", -.5), solid=False)

    # the face
    gl = face(b, Z0, 42, 64, 4, 60, -4, section(Paint(glazing), 42, 64))
    lp = flat(-.2, 3) + frame(RED, .3, 1) + bolts(y=2, pitch=6, start=5) + text("07", 21, 7)
    face(b, Z0, 24, 42, 8, 56, -2, section(lp, 24, 42), d=3, only=("south", "up"), up=dark(.5))
    for s in (-1, 1):
        x = 32 + s * 17
        inn = 5 if s > 0 else 1                                                                    # a lit beam outside, a dark one inside it
        face(b, Z0, 36, 40, x - 5, x + 5, 0, dark(.5), d=3, only=None, south=dark(.7) + light(6 - inn, 1, 3, 3, "sodium", 1) + box(inn + (1 if s > 0 else 0), 1, 3, 3, "steel", 1.2) + box(inn + (1 if s > 0 else 0), 3, 3, 1, "steel", -.4))
        rod(b, Z0, (28 + s * 10, 44), (23 + s * 10, 56), -2, paint=fill("char", 1.8))              # wipers
        bar(b, (32 + s * 9, 26, -1), (32 + s * 7, 17, -8), fill("rubber", .8), 2)                  # brake and control hoses
    rod(b, Z0, (17, 43), (47, 43), 0, paint=fill("steel", .4))                                     # rail to hold when cleaning the glass
    face(b, Z0, 61, 64, 26, 38, -1, dark(.3), d=3, only=("south", "down"), south=dark(.4) + light(2, 1, 3, 2, "sodium", 1) + light(7, 1, 3, 2, "sodium", 1))
    guard = dark(.3) + ribs(9, 1, .5) + box(0, -1, 60, 2, "steel", -.5) + box(0, -4, 60, 1, "char", -.8)
    face(b, Z0, 13, 26, 12, 52, 0, guard, d=3, only=None, east=dark(0), west=dark(0))
    b.box((15, 15, -1), (49, 23, 7), dark(-.6))                                                    # its bracket
    coupler(b, 1, -1, 13)

    # the tail
    face(b, Z1, 24, 64, 4, 60, -3, section(dark(-.5) + louvre(16, 4, 24, 26) + frame("char", 0, 1), 24, 64), lead=False, only=("south", "north"), north=section(dark(-1), 24, 64))
    for s in (-1, 1):
        x = 32 + s * 19
        face(b, Z1, 37, 41, x - 3, x + 3, -1, dark(.3), lead=False, d=2, only=None, south=dark(.2) + light(1, 1, 4, 3, "red", 0))
    coupler(b, 179, 1)

    # between the bogies: fuel tank under the cab side
    tk = dark(.4) + frame("char", .8, 1) + text("DIESEL", 6, 4) + run(30, 1, 6, "oil")
    b.box((14, 10, 76), (50, 23, 108), dark(.1), east=tk, west=tk)
    for s in (-1, 1):                                            # cab steps and grab rails
        x = 9 if s < 0 else 54
        b.box((x, 6, 58), (x + 1, 26, 68), ladder("steel", -.2), only=("east", "west"), solid=False)
        for z in (54, 71):
            plate(b, s, MIDL, TOP, z, z + 1, -1, 17, 2, fill("steel", .4), only=("south", "east", "west"))
    return m


# ---- the wagon ----------------------------------------------------------------------
# Six tiles long, as the engine: the simulation couples every vehicle 7 tiles from
# centre to centre, and then each slot is 26 to 30 px wide and the couplers meet.
W0, W1, WT = -16, 182, (28 - 20 * 10 / 26, 41 + 20 * 24 / 26)


def ore(seed=0, ragged=False):
    """Broken ore: angular lumps a hand to a forearm across, each lit on its north side."""
    G = 4
    pts = {}

    def lump(i, j):
        if (i, j) not in pts:
            pts[i, j] = (i + .15 + .7 * h01(i, j, 60 + seed)) * G, (j + .15 + .7 * h01(i, j, 61 + seed)) * G, h01(i, j, 62 + seed)
        return pts[i, j]

    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                e = min(x, y, f.w - 1 - x, f.h - 1 - y)
                if ragged and e < 6 * noise(x, y, 4, 33 + seed):
                    continue
                near = sorted((math.hypot(x + .5 - p[0], y + .5 - p[1]), p) for p in (lump(x // G + a, y // G + c) for a in (-1, 0, 1) for c in (-1, 0, 1)))
                (d0, p), (d1, _) = near[:2]
                k = 1.6 * (p[2] - .5) + (.8 if y + .5 < p[1] - .6 else -.4) - (1.5 if d1 - d0 < .7 else 0) + (.5 if ragged else 0)
                f.set(x, y, T("rust" if p[2] > .93 else "stone", k - .6))
    return Paint(fn)


def chassis(m, b):
    """What every wagon rides on: two bogies, the sill and the couplers."""
    bogie(m, b, (16, 42), "axle_a"), bogie(m, b, (144, 170), "axle_b")
    sill = dark(.1) + shade(0, 0, 200, 1, .9)
    b.box((12, 23, W0 + 1), (52, 26, W1 + 1), dark(-.8), east=sill, west=sill)
    coupler(b, W0 - 1, -1), coupler(b, W1 + 1, 1)


def wagon():
    m = Model("cargo-wagon", (2, 6), "none", res=32, contact=0, overhang=True, pose={"progress": .8})
    b = m.part("body")
    chassis(m, b)
    y, h = round(WT[1]), round(WT[0])

    def lower(S):
        return coat(S, -.5, 5, True) + shade(0, 0, 400, 1, .7) + text("22T", S(112, 11), 7)

    def upper(S):
        return coat(S, -.2, 5) + text("W14", S(97, 11), 8)
    ins = fill("rust", -.7) + Paint(lambda f: [add(f, i, j, 1.3 * (noise(i, j, 9, 50) - .5)) for j in range(f.h) for i in range(f.w)] and None)
    for s in (-1, 1):
        flank(b, s, LOW, MIDL, W0, W1, lower, inner=ins).clean = True
        flank(b, s, MIDL, WT, W0, W1, upper, inner=ins).clean = True
        x = 32 + s * h
        b.box((min(x + s, x - s * 4), y - 2, round(cut(W0, y)) + 4), (max(x + s, x - s * 4), y + 1, round(cut(W1, y)) - 4), red(0), up=flat(0, s) + bolts(x=2, pitch=9), only=("up", "east", "west"))
    hoops(b, W0, 1, edge(), WT), hoops(b, W1, -1, edge(), WT)
    for i in range(1, 7):
        hoops(b, W0 + (W1 - W0) * i / 7 - 2, 1, red(0), WT, w=4, d=2, proud=.8, grow=0, only=("south", "east", "west"))
    b.box((12, 26, W0 + 6), (52, 27, W1 - 1), None, up=fill("rust", -.8))
    for z, ld in ((W0, True), (W1, False)):
        a = round(cut(z, y)) - (0 if ld else 4)
        b.box((32 - h, y - 3, a), (32 + h, y + 1, a + 4), edge(.3)).clean = True
        en = section(flat(-.2, 7) + ribs(12, 2, .6, start=9), 25, WT[1])
        face(b, z, 25, WT[1], 4, 60, -2, None, lead=ld, only=("south", "north"), south=en, north=section(ins, 25, WT[1])).clean = True
    for s, z in ((1, W0 + 12), (-1, W1 - 12)):                   # hand and foot irons, climbing with the cut
        for p, q, n in ((LOW, MIDL, 2), (MIDL, WT, 3)):
            for i in range(n):
                k = 4 + 6 * i
                zz = round(cut(z, p[1] + (q[1] - p[1]) * k / math.dist(p, q)))
                plate(b, s, p, q, zz - 4, zz + 4, k, k + 1, 2, fill("steel", -.7), only=("south", "up"), up=fill("steel", -.3))
    load = m.part("load", anim=anim("slide", (0, 0, 0), UP, "progress", scale=30))           # it fills along the slant, so it always fits
    load.box((13, 28, W0 + 7), (51, 29, W1 - 4), None, up=ore(), solid=False)
    load.box((18, 31, W0 + 14), (46, 32, W1 - 11), None, up=ore(3, True), solid=False)
    return m


# ==== fluid-wagon ==== from fp-wagon-fluid/tankwagon.py
# Fluid wagon: a steel pressure barrel lying in the approved train's sawn bar.
#
# The bar is cut open above its crease. What stays is the red cradle, the sawn hoop
# at each end and the bar's top edge, now a walkway; the barrel lies where the ore
# would. Chassis, section, cut and helpers are the approved wagon's (fp-loco-b).

MID = 96                                                         # the middle: hatch, gauge, valve and flange stand in one line
CY, R_FLUID, FACET = 43.5, 22.5, 9                                     # the barrel: axis height, radius to a flat, a flat's width
B0, B1 = 16, 180                                                 # its straight part
DISH = ((0, R_FLUID), (3, 19), (6, 10))                                # its ends: (how far out, radius)
TAN = math.tan(math.pi / 16)


# ---- the barrel ---------------------------------------------------------------------
MARK = {(4 * k + i, j) for k, c in enumerate("T08") for j, r in enumerate(_G[c]) for i, v in enumerate(r) if v == "#"}      # upright from both sides


def skin(z, s, side):
    """The barrel's sheet: z along it, s round it from the crown, in px."""
    i, j, a = math.floor(z), math.floor(abs(s)), abs(s)
    if (math.floor(z - 73 if side < 0 else 84 - z), j - 26) in MARK:
        return "ink", .2 * h01(i, j, 5)
    d = -.15 + .18 * (noise(z, s, 31, 3) - .5)
    q = (z - B0) % 41                                         # four rolled strakes, welded
    if q < 1:
        return "alu", d - 1.2
    if q < 2:
        return "alu", d + .7
    for c in (49, 147):                                          # the two straps that hold it down
        if abs(z - c) < 3:
            return "char", .5 - (1.2 if abs(z - c) > 2 else 0) + (1.2 if j % 6 == 2 and abs(z - c) < 1 else 0)
    n = 9 + 26 * h01(i, 1, 6)                                    # runs from the hatch, few and thin
    if abs(z - MID) < 13 and h01(i, 2, 6) > .45 and 9 < a < n:
        d -= 1.3 * (1 - (a - 9) / (n - 9))
    return "alu", d - .6 * max(0, (a - 30) / 8)


def barrel(b):
    """Nine flats of a sixteen-sided barrel; the rest is out of sight in the cradle.
    Each is a level strip turned about z alone, so every joint closes exactly."""
    for k in range(-4, 5):
        p, w = k * math.pi / 8, FACET if k else FACET + 1

        def fn(f, p=p, side=-1 if k < 0 else 1):
            for j in range(f.h):
                for i in range(f.w):
                    f.set(i, j, T(*skin(B0 + j + .5, p * R_FLUID + i + .5 - f.w / 2, side)))
        rot = None
        if k:                                                    # the pivot that brings the strip's middle home
            c, s, x, y = math.cos(p), math.sin(p), 27 + w / 2, 66
            X, Y = 32 + R_FLUID * s - (c * x + s * y), CY + R_FLUID * c - (c * y - s * x)
            h = 2 * (1 - c)                                      # determinant of (1 - turn)
            rot = "z", -math.degrees(p), (round(((1 - c) * X + s * Y) / h, 5), round(((1 - c) * Y - s * X) / h, 5), B0)
        b.box((27, 65, B0), (27 + w, 66, B1), None, up=Paint(fn), solid=False, rot=rot).clean = True
        b.boxes[-1].facet = "lr"
    b.box((16, 40, B0), (48, 62, B1), None)                      # unseen solid, so that neighbours are shaded by it
    for z, e in ((B0, -1), (B1, 1)):
        for (o0, r0), (o1, r1) in zip(DISH, DISH[1:]):
            for k in range(-4, 5):
                gore(b, k * math.pi / 8, z + e * o0, r0, z + e * o1, r1, e)
        o, r = DISH[-1]

        def cap(f, r=r):
            for j in range(f.h):
                for i in range(f.w):
                    x, y = i + .5 - f.w / 2, 10 - j
                    if max(x * math.sin(k * math.pi / 8) + y * math.cos(k * math.pi / 8) for k in range(16)) < r + .5:
                        f.set(i, j, T("alu", -.5))
            f.rect(6, 4, 10, 6, T("char", -.2)), f.rect(7, 5, 8, 1, T("stencil", -.6)), f.rect(7, 7, 6, 1, T("stencil", -.9))      # maker's plate
        z += e * o
        b.box((21, 40, min(z, z - e)), (43, 54, max(z, z - e)), None, solid=False, **{"south" if e > 0 else "north": Paint(cap)}).raw = True


def gore(b, p, za, ra, zb, rb, e):
    """One flat of a dished end, from radius ra at za to rb at zb."""
    q = (math.sin(p), math.cos(p), 0)
    dr, dz = ra - rb, abs(zb - za)
    L = math.hypot(dr, dz)
    n = (q[0] * dz / L, q[1] * dz / L, e * dr / L)
    u = (q[0] * dr / L, q[1] * dr / L, -e * dz / L)
    rm = (ra + rb) / 2
    got = 1 if n[1] >= max(abs(n[0]), abs(n[2])) - 1e-6 else .8 if abs(n[2]) >= abs(n[0]) - 1e-6 else .6
    d = math.log((n[0] ** 2 * .6 + n[2] ** 2 * .8 + n[1] ** 2) / got) / math.log(1.24) - .5     # lit for its true angle
    C = tuple(c - .5 * k for c, k in zip((32 + q[0] * rm, CY + q[1] * rm, (za + zb) / 2), n))

    def fn(f):
        for j in range(f.h):
            half_ = (rb + (f.h - j - .5) / f.h * dr) * TAN + .55
            for i in range(f.w):
                if abs(i + .5 - f.w / 2) <= half_:
                    f.set(i, j, T("alu", d))
    obox(b, C, _cross(u, n), u, math.ceil(2 * ra * TAN + .4), round(L + .4), 1, None, south=Paint(fn)).raw = True


# ---- on it --------------------------------------------------------------------------
def wheel(m="steel", d=0):
    """A valve handwheel seen square on, nine across."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                a, e = x + .5 - c, y + .5 - c
                r = math.hypot(a, e)
                f.set(x, y, T(m, d + (.5 if e < 0 else -.3)) if c - 1.5 < r < c + .1 else T(m, d - .6) if r < 1.6 or (min(abs(a), abs(e)) < .6 and r < c) else None)
    return Paint(fn)


def top_gear(b):
    """The manway in the middle; the vapour valve and a relief valve beside it."""
    lid = fill("steel", -.4) + frame("steel", -.8, 1) + Paint(studs) + box(None, None, 8, 2, "char", .3) + box(None, None, 8, 1, "steel", 1)
    vcyl(b, (32, MID), 9, 62, 70, fill("steel", -.9) + shade(0, 3, 200, 1, -1.4) + bolts(y=1, pitch=4), lid, n=8)
    b.box((28, 64, 116), (36, 69, 124), dark(.2), up=dark(.4) + frame("char", .8, 1), only=FACES)
    b.box((31, 69, 119), (33, 73, 121), fill("steel", -.4), only=FACES[1:])
    b.box((28, 73, 116), (37, 74, 125), None, up=wheel("steel", .2), down=wheel("steel", -.8), solid=False).facet = "lrtb"
    b.box((30, 64, 72), (34, 72, 76), fill("steel", -.5) + shade(0, 3, 9, 1, -1.4), up=fill("steel", .1) + box(1, 1, 2, 2, "ink", 0), only=FACES)


def studs(f):
    """The nuts of the lid, one to each corner and side."""
    for k in range(8):
        a = math.pi * (k + .5) / 4
        f.set(int(f.w / 2 + 7.2 * math.cos(a)), int(f.h / 2 + 7.2 * math.sin(a)), T("steel", 1.2))


def filling(b):
    """Down from the barrel, through the sill, out to a flange each side where a
    pump meets it. The valve chest beside it shuts both."""
    fl = fill("steel", -.2) + Paint(ring)
    for s in (-1, 1):
        x = 32 + s * 20
        vcyl(b, (x, MID), 5, 9, 23, fill("alu", -.6) + shade(0, 0, 99, 2, -.8), n=8)
        hcyl(b, "x", (13, MID), 5, *sorted((x + s * 2, 32 + s * 26)), lambda q: ("alu", -.5), n=8)
        hcyl(b, "x", (13, MID), 7, *sorted((32 + s * 26, 32 + s * 28)), lambda q: ("steel", -.9), (None, fl) if s > 0 else (fl, None), n=8)
        x = 32 + s * 22
        b.box((min(x, x + s), 11, 107), (max(x, x + s), 20, 116), None, only=("east", "west"), east=wheel("steel", .3), west=wheel("steel", .3), solid=False).facet = "lrtb"
    chest = dark(.2) + frame("char", .7, 1) + bolts(y=2, pitch=4)
    b.box((12, 12, 104), (52, 23, 119), chest, only=("north", "south", "east", "west"))


def ring(f):
    """A flange face: eight studs round a dark bore."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            if r < 3.8:
                f.set(x, y, T("ink", 0) if r < 2.9 else T("steel", .9))
    for k in range(8):
        a = math.pi * (k + .5) / 4
        f.set(int(c + 5.3 * math.cos(a)), int(c + 5.3 * math.sin(a)), T("char", -.5))


def gauge(m, b, s):
    """Level gauge in the plane of the bar's side. The strip is the liquid: plain
    grey, for the game to tint; it slides up out of the cover as the tank fills."""
    z0, z1 = MID - 7, MID + 7
    plate(b, s, MIDL, WT, z0 + 1, z1 - 1, 8, 20, 1, fill("ink", 0)).raw = True

    def case(f):
        frame("steel", -.2, 1)(f)
        f.rect(1, 1, 12, 19, T("char", .6))
        f.rect(3, 1, 8, 9, None)
        for y in range(1, 10, 2):
            f.set(2, y, T("stencil", .3)), f.set(11, y, T("stencil", .3))
        f.rect(2, 12, 10, 1, T("steel", -.3))
        for x, y in ((2, 18), (11, 18), (2, 14), (11, 14)):
            f.set(x, y, T("steel", .6))
    plate(b, s, MIDL, WT, z0, z1, 0, 20, 3, Paint(case), d=1, only=("south", "east", "west"), east=dark(.2), west=dark(.2)).clean = True
    dx, dy = s * (WT[0] - MIDL[0]), WT[1] - MIDL[1]
    L = math.hypot(dx, dy)
    g = m.part("fluid_" + ("e" if s > 0 else "w"), anim=anim("slide", (0, 0, 0), (dx / L, dy / L, 0), "progress", scale=9))
    glint = Paint(lambda f: [f.set(x, y, T("fluid", .9 if x == 1 else -.5 if x == f.w - 1 else .1)) for y in range(f.h) for x in range(f.w)] and None)
    plate(g, s, MIDL, WT, MID - 4, MID + 4, 1, 10, 2, glint).raw = True


# ---- the wagon ----------------------------------------------------------------------
def wagon_fluid():
    m = Model("fluid-wagon", (2, 6), "none", res=32, contact=0, overhang=True, pose={"progress": .7})
    b = m.part("body")
    chassis(m, b)
    y, h = round(WT[1]), round(WT[0])

    def lower(S):
        return coat(S, -.5, 5, True) + shade(0, 0, 400, 1, .7) + text("26T", S(84, 11), 7)
    for s in (-1, 1):
        flank(b, s, LOW, MIDL, W0, W1, lower).clean = True
        for i in range(1, 7):                                    # the ore wagon's ribs, on the cradle; two of them go on up to the walkway
            z = W0 + (W1 - W0) * i / 7 - 2
            band(b, s, LOW, MIDL, z, 1, 4, 2, .8, red(0), grow=0, only=("south", "east", "west")).clean = True
            if i in (2, 5):
                band(b, s, MIDL, WT, z, 1, 5, 2, .8, red(0) + bolts(x=2, pitch=7), grow=0, only=("south", "north", "east", "west")).clean = True
        x = 32 + s * 28
        b.box((min(x, x - s * 5), 40, round(cut(W0, 41)) + 4), (max(x, x - s * 5), 42, round(cut(W1, 41)) - 4), red(0), up=flat(0, s) + bolts(x=2, pitch=9), only=("up", "east" if s > 0 else "west"))
        x = 32 + s * h
        walk = dark(.2) + Paint(lambda f, s=s: [f.set(i, j, T("railred", .1)) for j in range(f.h) for i in ((0,) if s < 0 else (f.w - 1,))] and None)
        b.box((min(x + s, x - s * 4), y - 2, round(cut(W0, y)) + 4), (max(x + s, x - s * 4), y + 1, round(cut(W1, y)) - 4), red(0), up=walk, only=("up", "east", "west"))
        gauge(m, b, s)
        plate(b, s, MIDL, WT, 113, 122, 0, 20, 2, ladder("steel", -.4)).clean = True
        plate(b, s, LOW, MIDL, 113, 122, 0, 17, 2, ladder("steel", -.5)).clean = True
        b.box((min(x, x + s), y + 1, 70), (max(x, x + s), y + 12, 128), rail("steel", -.4), only=("east", "west"), solid=False)
    b.box((8, 39, round(cut(W0, 40)) + 2), (56, 40, round(cut(W1, 40)) - 2), None, up=dark(-.8))
    for z, back in ((W0, 1), (W1, -1)):
        for s in (-1, 1):
            band(b, s, LOW, MIDL, z, back, 4, 4, 1.0, edge(), only=("south", "north", "east", "west")).clean = True
            band(b, s, MIDL, WT, z, back, 4, 4, 1.0, edge(), only=("south", "north", "east", "west")).clean = True
    for z, ld in ((W0, True), (W1, False)):
        a = round(cut(z, y)) - (0 if ld else 4)
        b.box((32 - h, y - 3, a), (32 + h, y + 1, a + 4), edge(.3)).clean = True
        shield = section(flat(-.2, 7) + bolts(y=2, pitch=6, start=5) + shade(0, 0, 99, 1, .8), 25, 43)
        face(b, z, 25, 43, 4, 60, -2, None, lead=ld, only=("south", "north", "up"), south=shield, north=section(red(-.8), 25, 43), up=red(.3)).clean = True
    barrel(b), top_gear(b), filling(b)
    return m


# ==== artillery-wagon ==== from fp-wagon-artillery-c/wagon.py
# The artillery wagon as a heavy railway gun mount: no hull, no panels, one bare girder
# carriage. Two deep riveted beams run the whole length and dip between the bogies; across
# the dip lies the ring the approved turret's gun turns on.
#
# At each corner an outrigger lies folded along its beam with a screw jack at its tip.
# `progress` does everything that has to be done before firing, together: the outriggers
# swing out, the jacks run down to the ground, the barrel's rest folds on to the deck and
# the cradle lifts. 0 is travelling, 1 is planted and raised.
#
# The approved artillery turret's gun, part for part, as it was fitted to the first
# artillery wagon: carriage > cradle > barrel, driven by `aim`, `progress` and `work`.
#
# Written in the turret's own coordinates and moved into place by `Moved`.
# `progress` lifts the cradle, 0 level for travelling, 1 the turret's own 32 degrees.

RING = 112                                    # the gun turns here, 16 behind the wagon's middle
LIFT = 18                                     # from the turret's height to the wagon's
BY = (-16, LIFT, RING - 48)                   # from the turret's coordinates to the wagon's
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


def shoulder(b, axis, c, lo, hi, skip=()):
    """The shell's shoulder: eight flats four wide, which close where three would not."""
    y, q = c
    for a in (0, 45):
        for dy, dq, fs in ((3, 2, ("up", "down")), (2, 3, ("east", "west") if axis == "z" else ("north", "south"))):
            l, h = ((q - dq, y - dy, lo), (q + dq, y + dy, hi)) if axis == "z" else ((lo, y - dy, q - dq), (hi, y + dy, q + dq))
            b.box(l, h, fill("graphite", 2.1), only=[f for f in fs if (a, f) not in skip], solid=False, rot=(axis, a, (q, y, lo) if axis == "z" else (lo, y, q)))


# ---- the turret's gun ----------------------------------------------------------------
def shell(b, axis, c, a0, nose=1, under=False):
    """The turret's shell: base, copper driving band, painted body, bare fuze. 26 long, 8 across."""
    def lay(z0, z1, r, tone):
        lo, hi = (a0 + z0, a0 + z1) if nose > 0 else (a0 + 26 - z1, a0 + 26 - z0)
        hcyl(b, axis, c, r, lo, hi, lambda a: tone(z0 + a if nose > 0 else z1 - 1 - a), n=8, under=under)
        if r <= 4:
            b.boxes.pop()
    lay(0, 17, 4, lambda a: ("copper", 1.2 if a == 4 else .3) if 3 <= a < 6 else ("steel", -.6) if a < 1 else ("safety", .2) if 14 <= a < 16 else ("graphite", 2))
    lo, hi = (a0 + 17, a0 + 22) if nose > 0 else (a0 + 4, a0 + 9)
    shoulder(b, axis, c, lo, hi)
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
    hcyl(t, "x", (AX, TZ), 7, b0, b1, lambda k: ("char", .7), n=8)
    x = b1 - 1 if e else b0
    t.box((x, AX - 7, TZ - 7), (x + 1, AX + 7, TZ + 7), None, solid=False, **{out: round_cap(cap, 7.2, 8)}).facet = "lrtb"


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
    vcyl(t, C, 20, 39 - LIFT, FL, Paint(race), n=8, rim=False)
    under = fill("char", -.8)
    t.box((34, FL - 1, 14), (62, FL + 1, 89), None, up=fill("char", .5) + chequer(), down=under)
    girder(t, 27, "west"), girder(t, 62, "east")
    t.box((34, FL, 14), (62, 39, 19), D + frame("drab", .3, 1) + bolts(y=2, pitch=5), only=("north", "south", "up"))
    t.box((34, FL, 83), (62, 39, 89), D, up=fill("drab", .5) + bolts(y=1, pitch=6), only=("north", "south", "up"), south=D + bolts(y=1, pitch=5) + hazard(0, -1, 28, 6))
    vcyl(t, (48, 24), 5, FL, 50, D + hseam(3, 18) + bolts(y=1, pitch=3), fill("char", .6), n=8, rim=False)      # the elevating ram
    t.box((46, 50, 22), (50, 66, 26), fill("stainless", .8), only=FLAT)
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
        n0 = len(g.boxes)
        hcyl(g, "z", (81, x), 4, 8, 58, lambda k: ("char", .9) if k in (2, 3, 46, 47) else ("drab", .3), n=8)
        new = g.boxes[n0:]
        for q in new:                                         # out go its dark core, for it closes without one, and the flat turned to its twin
            if getattr(q, "raw", False):
                g.boxes.remove(q)
            elif q.rot and q.rot[1] == 45:
                q.paint.pop("down" if x == 42 else "west", None)
        for z, d, k in ((8, "north", .5), (57, "south", .3)):
            g.box((x - 4, 77, z), (x + 4, 85, z + 1), None, solid=False, **{d: round_cap(fill("char", k) + box(None, None, 2, 2, "steel", 1), 4.3, 8)}).facet = "lrtb"
    for z in (13, 50):
        g.box((36, 66, z), (60, 79, z + 5), D + bolts(y=1, pitch=4), only=FACES)
    r = Moved(m.part("barrel", parent="cradle", anim=anim("slide", (0, 0, 0), (0, 0, 1), "work", scale=9, rate=4, wave="tri")))
    c = (AX, 48)
    hcyl(r, "z", c, 10, -2, 62, lambda k: ("char", 1 if k < 2 else -1 if k == 2 else .5) if k < 5 else ("steel", 1.1 if k < 14 else -.4), n=16)
    for a in (0, 22.5, 45, -22.5, 90, 112.5, 135, 67.5):      # the slide's front rim, flat and exact
        r.box((46, AX - 10, -2), (50, AX + 10, -1), None, north=fill("char", .4), solid=False, rot=("z", a, (48, AX, -2))).raw = True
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
NAME = "artillery-wagon"
ZA, ZB = -5, 187                              # the beams' ends
TOP_ARTILLERY = ((ZA, 46), (39, 46), (51, 34), (137, 34), (149, 46), (ZB, 46))                # (z, y): the beam's outline, above
BOT = ((ZA, 25), (41, 25), (53, 13), (135, 13), (147, 25), (ZB, 25))                # and below
BEAM = {"west": (8, 16, 10), "east": (48, 56, 53)}                                  # flange from, to; the web's place
AXLES = (8, 32), (155, 179)
RAIL_ARTILLERY, HEAD_ARTILLERY, R_ARTILLERY = (18, 43), 11, 8                                                     # as Field Plant's track
OTHER = {"west": "east", "east": "west"}


def along(pts, z):
    """The outline's height at z."""
    for (a, p), (b, q) in zip(pts, pts[1:]):
        if a <= z <= b:
            return p + (q - p) * (z - a) / (b - a)
    return pts[0][1] if z < pts[0][0] else pts[-1][1]


# ---- the two beams -------------------------------------------------------------------
STIFF = (6, 22, 36, 57, 92, 107, 122, 134, 152, 168, 182)                           # upright stiffeners, z


def big_artillery(s, x, y, d=0):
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


def beam_web(d, marks=None):
    """A beam's plate: flange angles with their rivets, stiffeners, stencils, cut to the outline."""
    def fn(f):
        at = lambda i: ZA + i + .5 if d == "west" else ZB - i - .5                  # noqa: E731
        fill("drab", -.1)(f)
        for i in range(f.w):
            z = at(i)
            hi, lo = along(TOP_ARTILLERY, z), along(BOT, z)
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
        mk = lambda S: big_artillery("R-12", S(59, 31), 18) + text("98T", S(110, 11), 21)       # noqa: E731
        w = b.box((xw, 13, ZA), (xw + 1, 46, ZB), None, solid=False, **{d: beam_web(d, mk), inn: beam_web(inn)})
        w.facet, w.clean = "lrtb", True
        for pts, over in ((TOP_ARTILLERY, False), (BOT, True)):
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
def disc_artillery(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            f.set(x, y, None if r > c + .1 else T("steel", .6) if r > c - 1.4 else T("char", -.8 if r > c - 3 else .3 if r > 2.5 else 1.2))


def bogie_artillery(m, b, zs, name):
    for i, q in enumerate(zs):
        a = m.part("%s%d" % (name, i), anim=anim("spin", (32, HEAD_ARTILLERY + R_ARTILLERY, q), (1, 0, 0), "travel", scale=-360))
        for x in RAIL_ARTILLERY:
            a.box((x, HEAD_ARTILLERY, q - R_ARTILLERY), (x + 3, HEAD_ARTILLERY + 2 * R_ARTILLERY, q + R_ARTILLERY), None, east=Paint(disc_artillery), west=Paint(disc_artillery), solid=False).facet = "lrtb"
        a.box((21, HEAD_ARTILLERY + R_ARTILLERY - 2, q - 2), (43, HEAD_ARTILLERY + R_ARTILLERY + 2, q + 2), fill("steel", -1.6), only=("up", "down", "north", "south"))
    lo, hi = zs[0] - 8, zs[-1] + 8
    for x0, x1, o in ((11, 15, "west"), (49, 53, "east")):
        beam = fill("iron", .4) + shade(0, 0, 200, 1, .9) + shade(0, 5, 200, 1, -.9) + bolts(y=2, pitch=6, start=2)
        b.box((x0, 18, lo), (x1, 25, hi), fill("iron", -.4), only=(o, "north", "south"), **{o: beam})
        for q in zs:
            ab = fill("iron", .6) + frame("iron", .4, 1) + box(3, 3, 4, 4, "char", -.4) + box(4, 4, 2, 2, "steel", 0)
            b.box((x0 - 1, 13, q - 5), (x1 + 1, 22, q + 5), fill("iron", -.3), only=(o, "north", "south"), **{o: ab})
        c = sum(zs) // 2
        b.box((x0 + (o == "west"), 13, c - 4), (x1 - (o == "east"), 18, c + 4), None, only=(o,), **{o: fill("steel", -1) + slots((.9, -1.5))})


def coupler_artillery(b, z, d, reach):
    """The train's coupler on a drawbar as long as this wagon's square end needs."""
    k = lambda a, c: (min(z + d * a, z + d * c), max(z + d * a, z + d * c))                    # noqa: E731
    a, c = k(-9, reach - 6)
    b.box((29, 19, a), (35, 24, c), fill("char", .1), only=("up", "east", "west"))
    a, c = k(reach - 6, reach)
    e = "north" if d < 0 else "south"
    b.box((28, 17, a), (36, 25, c), fill("char", .6), only=("up", *FLAT), **{e: fill("char", .6) + frame("char", .9, 1) + box(2, 0, 4, 8, "ink", 0) + box(2, 2, 2, 4, "steel", .2)})


# ---- what plants it ------------------------------------------------------------------
REACH, OUT_ARTILLERY, DROP = 27, 60, 18                 # hinge to jack; degrees out; the jack's run


def outrigger(m, s, z, d):
    """One leg: a box arm hinged on the beam, a screw jack in a sleeve at its tip. s: -1 west,
    1 east; d: -1 folds forward, 1 back."""
    side = "west" if s < 0 else "east"
    n = "outrigger_" + ("front" if d < 0 else "rear") + ("_l" if s < 0 else "_r")
    X = lambda a, c: (32 + a, 32 + c) if s > 0 else (32 - c, 32 - a)                 # noqa: E731
    Z = lambda a, c: (z + a, z + c) if d > 0 else (z - c, z - a)                     # noqa: E731
    p = m.part(n, anim=anim("swing", (32 + 27 * s, 0, z), (0, 1, 0), "progress", scale=OUT_ARTILLERY * s * d))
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


def ready_shell(b, c, z0, skip):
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
        ready_shell(b, c, z, skip)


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


def wagon_artillery():
    m = Model(NAME, (2, 6), "none", res=32, contact=0, overhang=True, pose={"aim": 0, "progress": 0, "work": 0})
    b = m.part("body")
    bogie_artillery(m, b, AXLES[0], "axle_a"), bogie_artillery(m, b, AXLES[1], "axle_b")
    beams(b)
    vcyl(b, (32, RING), 25, 33, 39, Paint(girdle), Paint(bed), rim=False)
    platform(b)
    coupler_artillery(b, ZA - 3, -1, 25), coupler_artillery(b, ZB + 3, 1, 9)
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


MODELS = {
    "locomotive": loco,
    "cargo-wagon": wagon,
    "fluid-wagon": wagon_fluid,
    "artillery-wagon": wagon_artillery,
}

"""The train as one extrusion: a hexagonal steel bar, sawn into lengths on one slant.

Section (half width at a height): 20 at the underside (26), 28 at the crease (41),
18 at the roof (65). Both sloping sides are whole-number triangles, 17 and 26 long.
Every cut runs back 3 for every 4 it climbs. The engine is authored facing north."""
import math
from kit import Model, anim
from kit.paint import Paint
import painters
from painters import (T, _G, add, bolts, box, door, fan, fill, frame, h01, hseam, ladder,
                      light, louvre, noise, ribs, run, shade, slots, smudge, text)
from shapes import _cross, _dot, bar, hcyl

painters.PAINT.add("railred")                                    # it wears as the other paints do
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


def models():
    return [loco(), wagon()]

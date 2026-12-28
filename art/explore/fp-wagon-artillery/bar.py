"""The approved train's bar, copied from fp-loco-b/train.py: section, plates on a
slope, straps on a cut, running gear and paint. The artillery wagon is cut from it."""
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


def edge(d=0):
    """The sawn edge: steel plate worn bare and gone dull, bolted on."""
    return fill("alu", d - .25) + Paint(lambda f: [add(f, i, j, .6 * (noise(i, j, 11, 21 + f.h) - .5)) for j in range(f.h) for i in range(f.w)] and None) + (bolts(x=1, pitch=8, start=4, d=.8))


def hoops(b, z, back, paint, top=TOP, w=4, d=4, proud=1.0, **kw):
    for s in (-1, 1):
        for p, q in ((LOW, MIDL), (MIDL, top)):
            band(b, s, p, q, z, back, w, d, proud, paint, **kw).clean = True

W0, WT = -16, (28 - 20 * 10 / 26, 41 + 20 * 24 / 26)               # the cargo wagon: its leading cut, and where it stops short of the roof


def models():
    return []

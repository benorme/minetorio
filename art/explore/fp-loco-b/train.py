"""The train as one extrusion: a hexagonal steel bar, sawn into lengths on one slant.

Section (half width at a height): 20 at the underside (22), 28 at the crease (37),
18 at the roof (61). Both sloping sides are whole-number triangles, 17 and 26 long.
Every cut runs back 3 for every 4 it climbs. The engine is authored facing north."""
import math
from kit import Model, anim
from kit.paint import Paint
import painters
from painters import T, bolts, fill, shade
from shapes import _cross, _dot

painters.PAINT.add("railred")                                    # it wears as the other paints do
RED, K = "railred", .75
LOW, MIDL, TOP = (20, 22), (28, 37), (18, 61)                    # the section: (half width, height)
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


def unit(v):
    l = math.sqrt(_dot(v, v))
    return tuple(k / l for k in v)


def corner(side, p, z):
    return (32 + side * p[0], p[1], cut(z, p[1]))


def flank(b, side, p, q, z0, z1, paint, ends=(1, 1)):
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

    def fn(f):
        paint(S)(f)
        for j in range(f.h):
            y = q[1] - (j + .5) / f.h * dy
            for i in range(f.w):
                z = a0 + i + .5 if side < 0 else a1 - i - .5
                if ends[0] and z < cut(z0, y) + 1 or ends[1] and z > cut(z1, y) - 1:
                    f.set(i, j, None)
    return obox(b, C, t, u, W, H, 1, None, south=Paint(fn))


def band(b, side, p, q, z, back, w, d, proud, paint, grow=1, **kw):
    """The bar's sawn edge on one side: a strap w wide along the cut, d deep.
    back: 1 at a leading cut, -1 at a trailing one."""
    A, B = corner(side, p, z), corner(side, q, z)
    e = tuple(j - i for i, j in zip(A, B))
    L = math.sqrt(_dot(e, e))
    u = unit(e)
    n = unit((q[1] - p[1], -side * side * side * 0 - (q[0] - p[0]), 0))
    n = (side * n[0], n[1], 0)
    t = _cross(u, n)
    s = t if t[2] * back > 0 else tuple(-k for k in t)
    C = [(A[k] + B[k]) / 2 + s[k] * w / 2 + n[k] * (proud - d / 2) for k in range(3)]
    return obox(b, C, t, u, w, round(L) + grow, d, paint, **kw)


def face(b, z, y0, y1, x0, x1, out, paint, lead=True, d=1, only=("south",), **kw):
    """A plate lying in a cut, from y0 to y1; `out` is how far it stands off it."""
    s = 1 if lead else -1
    t, n = (-s, 0, 0), tuple(s * k for k in OUT)
    ym = (y0 + y1) / 2
    C = ((x0 + x1) / 2, ym + n[1] * (out - d / 2), cut(z, ym) + n[2] * (out - d / 2))
    return obox(b, C, t, UP, x1 - x0, round((y1 - y0) * 1.25), d, paint, only=only, **kw)


def section(paint, top=TOP, y0=22):
    """Trim a plate lying in a cut to the bar's section, a hair inside it."""
    def fn(f):
        paint(f)
        for j in range(f.h):
            y = top[1] - (j + .5) / f.h * (top[1] - y0)
            h = LOW[0] + (y - 22) * 8 / 15 if y < 37 else MIDL[0] - (y - 37) * 10 / 24
            for i in range(f.w):
                if abs(i + .5 - f.w / 2) > h - 1.5:
                    f.set(i, j, None)
    return Paint(fn)


# ---- running gear -------------------------------------------------------------------
def disc(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            f.set(x, y, None if r > c + .1 else T("steel", .8) if r > c - 1.5 else T("char", -.8 if r > c - 3 else .3 if r > 2.5 else 1.2))


def bogie(m, b, zs, name):
    for i, q in enumerate(zs):
        a = m.part("%s%d" % (name, i), anim=anim("spin", (32, HEAD + R, q), (1, 0, 0), "travel", scale=-360))
        for x in RAIL:
            a.box((x, HEAD, q - R), (x + 3, HEAD + 2 * R, q + R), None, east=Paint(disc), west=Paint(disc), solid=False).facet = "lrtb"
    lo, hi = zs[0] - 9, zs[-1] + 9
    for x0, x1 in ((12, 16), (48, 52)):
        b.box((x0, 17, lo), (x1, 23, hi), dark(.2))
        for q in zs:
            b.box((x0 - 1, 14, q - 4), (x1 + 1, 22, q + 4), fill("iron", .6))


# ---- the engine ---------------------------------------------------------------------
Z0, Z1 = 2, 178                                                  # the two cuts, at the underside


def loco():
    m = Model("locomotive", (2, 6), "none", res=32, contact=0, overhang=True, pose={"work": .3})
    b = m.part("body")
    rim = fill("alu", .3)
    bogie(m, b, (26, 44, 62), "axle_a"), bogie(m, b, (128, 146, 164), "axle_b")
    b.box((12, 22, 6), (52, 23, 180), None, down=dark(-1))
    b.box((16, 12, 80), (48, 22, 112), dark(0))
    for s in (-1, 1):
        flank(b, s, LOW, MIDL, Z0, Z1, lambda S: red(-.5))
        flank(b, s, MIDL, TOP, Z0, Z1, lambda S: red(0))
        for z, back in ((Z0, 1), (Z1, -1)):
            band(b, s, LOW, MIDL, z, back, 4, 4, 1, rim), band(b, s, MIDL, TOP, z, back, 4, 4, 1, rim)
    a, c = round(cut(Z0, 61)), round(cut(Z1, 61))
    b.box((14, 57, a), (50, 62, a + 4), rim)                     # brow
    b.box((14, 60, a + 4), (50, 61, 56), red(.1))                # cab roof
    for x0, x1 in ((14, 22), (42, 50)):
        b.box((x0, 54, 56), (x1, 61, c), red(.1))
    b.box((22, 54, 56), (42, 55, c - 6), dark(-.6))
    face(b, Z0, 22, 61, 4, 60, -3, section(fill("ink", 0)))
    face(b, Z1, 22, 61, 4, 60, -3, section(dark(-.4)), lead=False)
    face(b, Z0, 14, 23, 14, 50, 0, dark(.2), d=3, only=None)     # rail guard
    b.box((28, 22, -5), (36, 29, 12), fill("iron", .4))
    b.box((28, 22, 176), (36, 29, 200), fill("iron", .4))
    return m


W0, W1, WTOP = -16, 150, (28 - 20 * 10 / 26, 37 + 20 * 24 / 26)


def wagon(top=WTOP):
    m = Model("cargo-wagon", (2, 5), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    rim = fill("alu", .3)
    bogie(m, b, (18, 42), "axle_a"), bogie(m, b, (112, 136), "axle_b")
    b.box((12, 22, -10), (52, 23, 150), None, up=fill("rust", -.8), down=dark(-1))
    y = round(top[1])
    for s in (-1, 1):
        flank(b, s, LOW, MIDL, W0, W1, lambda S: red(-.5))
        flank(b, s, MIDL, top, W0, W1, lambda S: red(0))
        for z, back in ((W0, 1), (W1, -1)):
            band(b, s, LOW, MIDL, z, back, 4, 4, 1, rim), band(b, s, MIDL, top, z, back, 4, 4, 1, rim)
        x = 32 + s * round(top[0])
        b.box((min(x, x - s * 5), y - 2, round(cut(W0, y))), (max(x, x - s * 5), y + 1, round(cut(W1, y))), red(.4))
    b.box((16, 38, 0), (48, 39, 160), None, up=fill("rust", -.4))
    h = round(top[0])
    b.box((32 - h, y - 3, round(cut(W0, y))), (32 + h, y + 1, round(cut(W0, y)) + 4), rim)
    b.box((32 - h, y - 3, round(cut(W1, y)) - 4), (32 + h, y + 1, round(cut(W1, y))), rim)
    face(b, W0, 22, top[1], 4, 60, -3, section(red(-.2), top))
    face(b, W1, 22, top[1], 4, 60, -3, section(red(-.4), top), lead=False)
    b.box((28, 22, -30), (36, 29, -4), fill("iron", .4))
    b.box((28, 22, 146), (36, 29, 164), fill("iron", .4))
    return m


def models():
    return [loco(), wagon()]

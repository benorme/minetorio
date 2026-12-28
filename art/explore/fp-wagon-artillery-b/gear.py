"""What the armoured car is put together with: whole flat plates between any four
corners, the angle irons that close their joints, and the approved train's running
gear and coupler (copied from fp-loco-b/train.py: same rail, wheels and heights)."""
import math
from kit import anim
from kit.paint import Paint
from painters import T, bolts, box, fill, frame, shade, slots
from shapes import _cross, _dot

RAIL, HEAD, R = (18, 43), 11, 8


def unit(v):
    l = math.sqrt(_dot(v, v))
    return tuple(k / l for k in v)


def sub(a, b):
    return tuple(p - q for p, q in zip(a, b))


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


class Lay:
    """Where a plate's texels are in the world: (x, y) of a mark w by h centred on a point."""

    def __init__(self, o, t, u, a0, w, h):
        self.o, self.t, self.u, self.a0, self.w, self.h = o, t, u, a0, w, h

    def __call__(self, p, w=0, h=0):
        d = sub(p, self.o)
        return round(_dot(d, self.t) - self.a0 - w / 2), round(self.h - _dot(d, self.u) - h / 2)


def plate(b, pts, paint, d=1, **kw):
    """One flat armour plate. `pts` are its corners seen from outside: bottom left,
    bottom right, top right, top left. `paint` is a Paint, or gets the plate's Lay."""
    o = pts[0]
    t = unit(sub(pts[1], pts[0]))
    n = unit(_cross(t, sub(pts[3], pts[0])))
    u = _cross(n, t)
    P = [(_dot(sub(p, o), t), _dot(sub(p, o), u)) for p in pts]
    a0, a1 = math.floor(min(p[0] for p in P) + .01), math.ceil(max(p[0] for p in P) - .01)
    W, H = a1 - a0, math.ceil(max(p[1] for p in P) - .01)
    C = tuple(o[k] + t[k] * (a0 + a1) / 2 + u[k] * H / 2 - n[k] * d / 2 for k in range(3))
    L = Lay(o, t, u, a0, W, H)
    draw = paint if isinstance(paint, Paint) else paint(L)

    def trim(f):
        draw(f)
        for j in range(f.h):
            y = H - j - .5
            for i in range(f.w):
                x = a0 + i + .5
                if any((q[0] - p[0]) * (y - p[1]) - (q[1] - p[1]) * (x - p[0]) < -.45 * math.dist(p, q) for p, q in zip(P, P[1:] + P[:1])):
                    f.set(i, j, None)
    return obox(b, C, t, u, W, H, d, None, south=Paint(trim), **kw)


def angle(b, A, B, n, paint, w=3, d=2, proud=.7, grow=0, only=("south", "east", "west")):
    """An angle iron along the joint from A to B, facing n: it covers where two plates meet."""
    e = sub(B, A)
    L = math.sqrt(_dot(e, e))
    u = unit(e)
    n = unit(tuple(n[k] - _dot(n, u) * u[k] for k in range(3)))
    C = tuple((A[k] + B[k]) / 2 + n[k] * (proud - d / 2) for k in range(3))
    return obox(b, C, _cross(u, n), u, w, round(L) + grow, d, paint, only=only)


# ---- running gear, as the train's ----------------------------------------------------
def disc(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            f.set(x, y, None if r > c + .1 else T("steel", .6) if r > c - 1.4 else T("char", -.8 if r > c - 3 else .3 if r > 2.5 else 1.2))


def bogie(m, b, zs, name):
    for i, q in enumerate(zs):
        a = m.part("%s%d" % (name, i), anim=anim("spin", (32, HEAD + R, q), (1, 0, 0), "travel", scale=-360))
        for x in RAIL:
            a.box((x, HEAD, q - R), (x + 3, HEAD + 2 * R, q + R), None, east=Paint(disc), west=Paint(disc), solid=False).facet = "lrtb"
        a.box((21, HEAD + R - 2, q - 2), (43, HEAD + R + 2, q + 2), fill("steel", -1.6), only=("up", "down", "north", "south"))
    lo, hi = zs[0] - 8, zs[-1] + 8
    for x0, x1, o in ((11, 15, "west"), (49, 53, "east")):
        b.box((x0, 18, lo), (x1, 24, hi), fill("iron", -.4), only=(o, "north", "south", "down"), **{o: fill("iron", .4) + shade(0, 0, 200, 1, .9) + shade(0, 5, 200, 1, -.9)})
        for q in zs:
            ab = fill("iron", .6) + frame("iron", .4, 1) + box(3, 3, 4, 4, "char", -.4) + box(4, 4, 2, 2, "steel", 0)
            b.box((x0 - 1, 13, q - 5), (x1 + 1, 22, q + 5), fill("iron", -.3), only=(o, "north", "south", "down"), **{o: ab})
        for q, r in zip(zs, zs[1:]):
            c, w = (q + r) // 2, min(4, (r - q - 10) // 2)
            b.box((x0, 13, c - w), (x1, 19, c + w), fill("char", -.6), only=(o,), **{o: fill("steel", -1) + slots((.9, -1.5))})


def coupler(b, z, d, reach=16):
    k = lambda a, c: (min(z + d * a, z + d * c), max(z + d * a, z + d * c))                    # noqa: E731
    a, c = k(-6, reach - 6)
    b.box((29, 19, a), (35, 24, c), fill("char", .1), only=("up", "down", "east", "west"))
    a, c = k(reach - 6, reach)
    e = "north" if d < 0 else "south"
    b.box((28, 17, a), (36, 25, c), fill("char", .6), **{e: fill("char", .6) + frame("char", .9, 1) + box(2, 0, 4, 8, "ink", 0) + box(2, 2, 2, 4, "steel", .2)})


def models():
    return []

"""block-out"""
import math
import os
from kit import Model, anim
from kit.paint import Paint, at
from painters import T, add, fill
from shapes import _cross, _dot

E = lambda k, v: float(os.environ.get(k, v))                     # noqa: E731


# ---- planes at any angle -------------------------------------------------------------
def sub(p, q):
    return tuple(a - b for a, b in zip(p, q))


def mad(p, v, k):
    return tuple(a + b * k for a, b in zip(p, v))


def unit(v):
    l = math.sqrt(_dot(v, v))
    return tuple(a / l for a in v)


def block(b, C, t, u, dims, solid=False, **paints):
    """A box of whole-pixel size centred on C, its own x along t, y along u and
    south along t x u. Placed on the grid so that one turn brings it home."""
    n = _cross(t, u)
    R = [[t[k], u[k], n[k]] for k in range(3)]
    ang = math.acos(max(-1, min(1, (R[0][0] + R[1][1] + R[2][2] - 1) / 2)))
    if ang < 1e-3:
        ax = (0, 1, 0)
    elif ang > math.pi - 1e-3:
        d = [math.sqrt(max(0, (R[k][k] + 1) / 2)) for k in range(3)]
        m = d.index(max(d))
        ax = tuple(d[k] if k == m else (R[m][k] + R[k][m]) / 4 / d[m] for k in range(3))
    else:
        s = 2 * math.sin(ang)
        ax = (R[2][1] - R[1][2]) / s, (R[0][2] - R[2][0]) / s, (R[1][0] - R[0][1]) / s
    best = None
    for dx in range(-3, 4):
        for dy in range(-3, 4):
            for dz in range(-3, 4):
                lo = tuple(round(C[k] - dims[k] / 2) + v for k, v in enumerate((dx, dy, dz)))
                e = tuple(C[k] - lo[k] - dims[k] / 2 for k in range(3))
                q = _dot(e, e) if ang < 1e-3 else abs(_dot(e, ax)) + .002 * math.sqrt(_dot(e, e))
                if best is None or q < best[0]:
                    best = q, lo, e
    _, lo, e = best
    rot = None
    if ang >= 1e-3:
        al = _dot(e, ax)
        e = [e[k] - al * ax[k] for k in range(3)]
        q, f = _cross(ax, e), 1 / (2 * math.tan(ang / 2)) if ang < math.pi - 1e-3 else 0
        rot = ax, round(math.degrees(ang), 5), tuple(round(lo[k] + dims[k] / 2 + e[k] / 2 + q[k] * f, 4) for k in range(3))
    x = b.box(lo, tuple(lo[k] + dims[k] for k in range(3)), None, solid=solid, rot=rot, **paints)
    x.facet, x.plain = "lrtb", True
    return x


def plate(b, pts, paint, up=(0, 1, 0), grow=.5, heart=(32, 36, 96)):
    """A flat panel with corners pts, seen anticlockwise from outside. `up` is the
    way its texture stands. Slanting edges are cut in the texture, so lay an `edge` over them."""
    pts = list(pts)
    n = unit(_cross(sub(pts[1], pts[0]), sub(pts[2], pts[1])))
    if _dot(n, sub(pts[0], heart)) < 0:                              # always face away from the middle
        pts, n = pts[::-1], tuple(-c for c in n)
    u = unit(sub(up, tuple(c * _dot(up, n) for c in n)))
    t = _cross(u, n)
    P = [(_dot(p, t), _dot(p, u)) for p in pts]
    x0, x1, y0, y1 = min(p[0] for p in P), max(p[0] for p in P), min(p[1] for p in P), max(p[1] for p in P)
    w, h = max(1, round(x1 - x0)), max(1, round(y1 - y0))
    cx, cy, d = (x0 + x1) / 2, (y0 + y1) / 2, _dot(pts[0], n)
    C = tuple(t[k] * cx + u[k] * cy + n[k] * (d - .5) for k in range(3))
    loop = list(zip(P, P[1:] + P[:1]))

    def cut(f):
        paint(f)
        for j in range(f.h):
            for i in range(f.w):
                x, y = cx + i + .5 - f.w / 2, cy + f.h / 2 - j - .5
                for (ax, ay), (bx, by) in loop:
                    ex, ey = bx - ax, by - ay
                    if (ex * (y - ay) - ey * (x - ax)) / math.hypot(ex, ey) < -grow:
                        f.set(i, j, None)
                        break
    return block(b, C, t, u, (w, h, 1), south=Paint(cut))


def edge(b, p, q, n, paint, w=3, d=3, proud=1, ends=1, side=None):
    """A square bar laid along a crease from p to q; n is the way it faces."""
    v = unit(sub(q, p))
    n = unit(sub(n, tuple(c * _dot(n, v) for c in v)))
    t = _cross(v, n)
    L = round(math.dist(p, q) + 2 * ends)
    C = mad(tuple((a + c) / 2 for a, c in zip(p, q)), n, proud - d / 2)
    return block(b, C, t, v, (w, L, d), south=paint, east=side or paint, west=side or paint, up=paint, down=paint)


def rot180(paint):
    def fn(f):
        paint(f)
        f.px = [r[::-1] for r in f.px[::-1]]
    return Paint(fn)


class End:
    """One end of a vehicle, drawn as the front; the back is the same turned half round."""
    SWAP = {"north": "south", "south": "north", "east": "west", "west": "east"}

    def __init__(self, b, back, mid):
        self.b, self.back, self.mid = b, back, mid

    def at(self, p):
        return (64 - p[0], p[1], 2 * self.mid - p[2]) if self.back else tuple(p)

    def box(self, lo, hi, paint, **kw):
        if self.back:
            a, c = self.at(lo), self.at(hi)
            lo, hi = (c[0], a[1], c[2]), (a[0], c[1], a[2])
            kw = {self.SWAP.get(k, k): (rot180(v) if k == "up" and v else v) for k, v in kw.items()}
            if "only" in kw:
                kw["only"] = [self.SWAP.get(k, k) for k in kw["only"]]
        return self.b.box(lo, hi, paint, **kw)

    def vec(self, v):
        return (-v[0], v[1], -v[2]) if self.back else tuple(v)

    def plate(self, pts, paint, up=(0, 1, 0), **kw):
        return plate(self.b, [self.at(p) for p in pts], paint, self.vec(up), heart=(32, 36, self.mid), **kw)

    def edge(self, p, q, n, paint, **kw):
        return edge(self.b, self.at(p), self.at(q), self.vec(n), paint, **kw)


# ---- the hill ----------------------------------------------------------------------------
DECK, BASE, ROOF = 32, 23, 86
RAKE = 1 / E("RAKE", 3)                                          # nose face, cab ends, wagon ends: one angle
ZR = E("ZR", 79)                                                 # top of the windscreen
LEAN = 1 / 13
NY, CY = E("NY", 43), E("CY", 57)                                # snout height at nose and cab
A0, A1, CH = E("A0", 9), E("A1", 13), 7                          # half width of its top, and of the shoulder
ZN = 0.


def cabz(y):
    return ZR - (ROOF - y) * RAKE


def cabx(y):
    return 28 - (y - DECK) * LEAN


def wheel(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            f.set(x, y, None if r > c + .1 else T("steel", 1) if r > c - 1.6 else T("char", -.6) if r > 2.5 else T("steel", .6))


def loco():
    m = Model("locomotive", (2, 6), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    red, dk, gl = fill("railred", 0), fill("char", 0), fill("glass", 0)
    b.box((4, BASE, -8), (60, DECK, 200), dk, up=fill("char", .5))
    b.box((10, 13, 68), (54, BASE, 124), dk)
    for z in (12, 33, 54, 138, 159, 180):
        for x in (18, 43):
            b.box((x, 11, z - 8), (x + 3, 27, z + 8), None, east=Paint(wheel), west=Paint(wheel), solid=False)
        for x in (10, 50):
            b.box((x, 14, z - 4), (x + 4, 23, z + 4), fill("iron", .5))
    for z in (4, 130):
        for x in (11, 50):
            b.box((x, 19, z), (x + 3, 24, z + 58), fill("char", .3))
    for k in (0, 1):
        e = End(b, k, 96)
        e.box((28, 23, -16), (36, 30, -8), dk)
        # snout
        zc = 78
        rise = (CY - NY) / (cabz(CY) - ZN)
        g = ((A1 - A0) / (cabz(CY) - ZN), rise, 1)               # the way every long line of the snout runs
        nose = lambda p: _nose(p, g)                             # noqa: E731
        T0 = (A0, NY, ZN)
        S0 = nose((A0 + CH, NY - CH, ZN))
        L = zc - ZN
        T1, S1 = mad(T0, g, L), mad(S0, g, zc - S0[2])
        D0 = nose((S0[0] + (S0[1] - 31) / 8, 31, S0[2] - 2))
        D1 = (S1[0] + (S1[1] - 31) / 8, 31, zc)
        # flank foot on the plane
        for s in (1, -1):
            X = lambda p: (32 + s * p[0], p[1], p[2])            # noqa: E731, B023
            nf = _cross(sub(S1, S0), (1 / 8, -1, 0))
            nf = nf if nf[0] > 0 else tuple(-c for c in nf)
            foot = lambda z: (S0[0] + (nf[1] * (S0[1] - 31) + nf[2] * (S0[2] - z)) / nf[0], 31, z)      # noqa: E731, B023
            zf = ZN - (NY - 31) * RAKE
            e.plate([X(p) for p in (S0, S1, foot(zc), foot(zf))], red, up=(0, 1, .0))
            e.plate([X(p) for p in (T0, T1, S1, S0)], fill("railred", .4), up=(s, 0, 0) if 0 else (-s, 1, 0))
            D0 = foot(zf)
            e.edge(X(S0), X(T0), (s, 1, -1), red, w=2, d=2), e.edge(X(D0), X(S0), (s, 0, -1), red, w=2, d=2)
        W = lambda p, s: (32 + s * p[0], p[1], p[2])             # noqa: E731
        e.plate([W(p, 1) for p in (T0, S0, D0)] + [W(p, -1) for p in (D0, S0, T0)], red)
        e.plate([W(T0, 1), W(T1, 1), W(T1, -1), W(T0, -1)], fill("char", 0), up=(0, 0, -1))
        # cab end, with its screens
        y0, y1 = DECK, ROOF
        c = lambda y, s: (32 + s * cabx(y), y, cabz(y))          # noqa: E731
        scr = red + Paint(lambda f: [f.rect(x, 9, 17, 13, T("glass", 1)) for x in (f.w // 2 - 19, f.w // 2 + 2)] and None)
        e.plate([c(y1, 1), c(y1, -1), c(y0, -1), c(y0, 1)], scr)
        for s in (1, -1):
            e.edge(c(y0, s), c(y1, s), (s, 0, -1), fill("railred", .6), w=3, d=3)
        z0, z1 = cabz(DECK), cabz(ROOF)
        sd = red + Paint(lambda f: [f.rect(f.w // 2 + x, 9, 13, 13, T("glass", 1)) for x in (-17, 4)] and None)
        e.plate([(32 + cabx(DECK), DECK, z0), (32 + cabx(DECK), DECK, 192 - z0), (32 + cabx(ROOF), ROOF, 192 - z1), (32 + cabx(ROOF), ROOF, z1)], sd)
    b.box((7, ROOF, int(ZR) - 3), (57, ROOF + 3, 195 - int(ZR)), fill("cream", .5))
    return m


def _nose(p, g):
    """Slide a point along g until it lies on the raked nose face."""
    # plane: z - ZN = -(NY - y) * RAKE
    f = lambda q: q[2] - ZN + (NY - q[1]) * RAKE                     # noqa: E731
    k = -f(p) / (g[2] - g[1] * RAKE)
    return mad(p, g, k)


def models():
    return [loco()]

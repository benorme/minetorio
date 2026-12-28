"""block-out"""
import math
import os
from kit import Model, anim
from kit.paint import Paint, at
from painters import T, add, fill
from shapes import _cross, _dot

NOSE, CAB = float(os.environ.get("A0", 15)), float(os.environ.get("A1", 15))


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


def turned(p, m):
    """The same place on the other half of the engine."""
    return (64 - p[0], p[1], 192 - p[2]) if m else p


# ---- the hill ----------------------------------------------------------------------------
DECK, BASE = 32, 22
A = (3.5, 45)          # nose: top of its face          (z, y)
B = (67.5, 61)         # where the snout meets the screen
R_ = (77.5, 81)        # top of the screen
N = (-3, 32)           # foot of the nose face
F = (53, 32)           # foot of the cab pillar
LEAN = 7 / 49          # the cab's sides lean in this much


def cabw(y):
    return 28 - (y - 32) * LEAN


def loco():
    m = Model("locomotive", (2, 6), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    red, dk, gl = fill("railred", 0), fill("char", 0), fill("glass", 0)
    b.box((4, BASE, -8), (60, DECK, 200), dk, up=fill("char", .5))
    b.box((10, 13, 72), (54, BASE, 120), dk)
    from shapes import _facets                                     # noqa: F401
    for z in (10, 32, 54, 138, 160, 182):
        for x in (18, 43):
            b.box((x, 11, z - 8), (x + 3, 27, z + 8), fill("steel", -.6))
    for z in (-16, 200):
        b.box((28, 23, z), (36, 30, z + 8), dk)
    # flank: the plane through the shoulder and the foot of the cab
    top0, top1 = (32 + NOSE, A[1], A[0]), (32 + CAB, B[1], B[0])
    foot = (60, 32, 67.5 if CAB < 20 else 53)
    nrm = _cross(sub(top1, top0), sub(foot, top1))
    d = _dot(nrm, top0)
    xat = lambda y, z: (d - nrm[1] * y - nrm[2] * z) / nrm[0]        # noqa: E731
    for k in (0, 1):
        t = lambda p: turned(p, k)                                 # noqa: E731, B023
        lr = lambda p: (64 - p[0], p[1], p[2])                     # noqa: E731
        a, c = top0, top1
        n0 = (xat(32, N[0]), 32, N[0])
        plate(b, [t(p) for p in (a, lr(a), lr(n0), n0)][::1], red)
        plate(b, [t(p) for p in (lr(a), a, c, lr(c))], fill("railred", 0), up=(0, 1, .01 if k == 0 else -.01) if 0 else (0, 0, -1 if k == 0 else 1))
        plate(b, [t(p) for p in (n0, foot, c, a)][::-1] if 0 else [t(p) for p in (a, n0, foot, c)][::-1], red)
        plate(b, [t(p) for p in map(lr, (a, n0, foot, c))], red)
        # screen
        s0, s1, w0, w1 = B, R_, cabw(B[1]), cabw(R_[1])
        plate(b, [t(p) for p in ((32 + w1, s1[1], s1[0]), (32 - w1, s1[1], s1[0]), (32 - w0, s0[1], s0[0]), (32 + w0, s0[1], s0[0]))], gl)
        if CAB < 20:                                               # cab front shows beside the snout
            plate(b, [t(p) for p in ((32 + w0, s0[1], s0[0]), (32 - w0, s0[1], s0[0]), (4, 32, F[0]), (60, 32, F[0]))], red)
    # cab sides
    z0, z1 = F[0], 192 - F[0]
    y = 61
    for s in (0, 1):
        g = (lambda p: (64 - p[0], p[1], 192 - p[2])) if s else (lambda p: p)
        plate(b, [g(p) for p in ((60, 32, z1), (60, 32, z0), (32 + cabw(y), y, B[0]), (32 + cabw(y), y, 192 - B[0]))], red)
        plate(b, [g(p) for p in ((32 + cabw(y), y, 192 - B[0]), (32 + cabw(y), y, B[0]), (32 + cabw(81), 81, R_[0]), (32 + cabw(81), 81, 192 - R_[0]))], gl)
    b.box((9, 81, 75), (55, 84, 117), fill("cream", .5))
    return m


def models():
    return [loco()]

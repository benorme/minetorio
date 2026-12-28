"""Flat plates and square bars at any angle, for shapes made of planes and creases.

A plate is a polygon cut from a rectangle of texels, so a slanted end shows single texels. Every
such end is meant to lie under a `bar`: a real turned box, whose edges the game draws straight."""
import math
from kit.paint import Paint
from shapes import _cross, _dot


def unit(v):
    n = math.sqrt(_dot(v, v))
    return tuple(c / n for c in v)


def sub(p, q):
    return tuple(a - b for a, b in zip(p, q))


def block(b, C, t, u, w, h, d, solid=False, raw=False, glow=False, **faces):
    """A box w along t, h along u, d along t x u, its middle at C. Faces are named as seen from the
    side t x u points to: south is that side, north the back, east and west the ends of t, up and
    down the ends of u. It sits on the grid and one turn about one axis brings it home."""
    n = _cross(t, u)
    R = [[t[k], u[k], n[k]] for k in range(3)]
    ang = math.acos(max(-1, min(1, (R[0][0] + R[1][1] + R[2][2] - 1) / 2)))
    if ang < 1e-3:
        ax = (0, 1, 0)
    elif ang > math.pi - 1e-3:
        q = [math.sqrt(max(0, (R[k][k] + 1) / 2)) for k in range(3)]
        m = q.index(max(q))
        ax = tuple(q[k] if k == m else (R[m][k] + R[k][m]) / 4 / q[m] for k in range(3))
    else:
        s = 2 * math.sin(ang)
        ax = (R[2][1] - R[1][2]) / s, (R[0][2] - R[2][0]) / s, (R[1][0] - R[0][1]) / s
    half, best = (w / 2, h / 2, d / 2), None
    near = [round(C[k] - half[k]) for k in range(3)]
    for dx in range(-3, 4):
        for dy in range(-3, 4):
            for dz in range(-3, 4):
                lo = near[0] + dx, near[1] + dy, near[2] + dz
                e = [C[k] - lo[k] - half[k] for k in range(3)]
                far = math.sqrt(_dot(e, e))
                k = far if ang < 1e-3 else abs(_dot(e, ax)) + .002 * far
                if best is None or k < best[0]:
                    best = k, lo, e
    _, lo, e = best
    rot = None
    if ang >= 1e-3:
        al = _dot(e, ax)
        e = [e[k] - al * ax[k] for k in range(3)]
        q, f = _cross(ax, e), 1 / (2 * math.tan(ang / 2)) if ang < math.pi - 1e-3 else 0
        mid = [lo[k] + half[k] for k in range(3)]
        rot = ax, round(math.degrees(ang), 5), tuple(round(mid[k] + e[k] / 2 + q[k] * f, 4) for k in range(3))
    x = b.box(lo, (lo[0] + w, lo[1] + h, lo[2] + d), None, solid=solid, glow=glow, rot=rot, **faces)
    x.facet, x.plain, x.raw = "lrtb", True, raw
    return x


def plate(b, pts, paint, back=None, out=0, grow=.35, raw=False):
    """A flat polygon. `pts` go round it as seen from outside, from the bottom left along the bottom
    edge, which stays level in the texture. `out` lifts it off its plane; `back` paints the inside."""
    p0 = pts[0]
    t = unit(sub(pts[1], p0))
    n = unit(_cross(t, sub(pts[-1], p0)))
    u = _cross(n, t)
    uv = [(_dot(sub(p, p0), t), _dot(sub(p, p0), u)) for p in pts]
    x0, x1 = min(a for a, _ in uv), max(a for a, _ in uv)
    y0, y1 = min(c for _, c in uv), max(c for _, c in uv)
    w, h = max(1, math.ceil(x1 - x0 - .15)), max(1, math.ceil(y1 - y0 - .15))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    C = [p0[k] + t[k] * cx + u[k] * cy + n[k] * (out - .5) for k in range(3)]
    edges = []
    for (a, c), (e, f) in zip(uv, uv[1:] + uv[:1]):
        L = math.hypot(e - a, f - c)
        edges.append((a, c, (e - a) / L, (f - c) / L))

    def cut(paint, mirror=False):
        def fn(f):
            paint(f)
            for j in range(f.h):
                for i in range(f.w):
                    a, c = (i + .5 - w / 2) * (-1 if mirror else 1) + cx, h / 2 - j - .5 + cy
                    if any(dx * (c - q) - dy * (a - p) < -grow for p, q, dx, dy in edges):
                        f.set(i, j, None)
        return Paint(fn)
    return block(b, C, t, u, w, h, 1, raw=raw, south=cut(paint) if paint else None, north=cut(back, True) if back else None)


def bar(b, p, q, w, d, n, paint, faces="nlr", ends=0, raw=False, glow=False):
    """A square bar from p to q, w across and d deep, one side facing n. `faces`: n that side, b its
    back, l and r the flanks seen from n looking up the bar, s and e the two ends. `ends` lengthens it."""
    u = unit(sub(q, p))
    n = unit(tuple(n[k] - u[k] * _dot(n, u) for k in range(3)))
    t = _cross(u, n)
    L = math.sqrt(_dot(sub(q, p), sub(q, p))) + 2 * ends
    C = [(a + c) / 2 for a, c in zip(p, q)]
    f = {k: paint for c, k in (("n", "south"), ("b", "north"), ("l", "west"), ("r", "east"), ("s", "down"), ("e", "up")) if c in faces}
    return block(b, C, t, u, w, round(L), d, raw=raw, glow=glow, **f)


def models():
    return []

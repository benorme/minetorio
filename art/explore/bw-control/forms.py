"""Forms the new machines need beyond shapes.py: tapered shells, rings, open
throats, wheels. Each sloping plate is one sheet turned once about one axis."""
import math
from kit.model import circle
from kit.paint import Face, Paint
from painters import T, fill
from shapes import _facets


def _dot(a, b):
    return sum(p * q for p, q in zip(a, b))


def _cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def sheet(p, C, t, u, w, h, out=None, inn=None):
    """A sheet w wide, h high, 1 thick, its middle at C, width along t, height
    along u. Boxes sit on the pixel grid, so find a nearby grid place from which
    one turn brings it home."""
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
                lo = round(C[0] - w / 2) + dx, round(C[1] - h / 2) + dy, round(C[2] - .5) + dz
                e = C[0] - lo[0] - w / 2, C[1] - lo[1] - h / 2, C[2] - lo[2] - .5
                k = _dot(e, e) if ang < 1e-3 else abs(_dot(e, ax)) + .002 * math.sqrt(_dot(e, e))
                if best is None or k < best[0]:
                    best = k, lo, e
    _, lo, e = best
    mid = [lo[0] + w / 2, lo[1] + h / 2, lo[2] + .5]
    rot = None
    if ang >= 1e-3:
        al = _dot(e, ax)
        e = [e[k] - al * ax[k] for k in range(3)]
        q, f = _cross(ax, e), 1 / (2 * math.tan(ang / 2)) if ang < math.pi - 1e-3 else 0
        rot = ax, round(math.degrees(ang), 5), tuple(round(mid[k] + e[k] / 2 + q[k] * f, 4) for k in range(3))
    b = p.box(lo, (lo[0] + w, lo[1] + h, lo[2] + 1), None, south=out, north=inn, solid=False, rot=rot)
    b.facet, b.plain = "lr", True
    return b


def cone(p, c, r0, r1, y0, y1, side, n=16, inside=False, core=True, mask=None):
    """A tapered ring of n plates between radius r0 at y0 and r1 at y1. `side` is
    painted once, unrolled at the wider end, south in the middle (as vcyl)."""
    x, z = c
    L = math.hypot(r1 - r0, y1 - y0)
    h = max(1, round(L))
    k = math.tan(math.pi / n)
    w = 2 * math.ceil(max(r0, r1) * k)
    memo = {}

    def gore(i):
        def fn(f):
            if "f" not in memo:
                memo["f"] = side(Face(n * w, h, pal=f.pal))
            f.px = [r[:] for r in memo["f"].crop((i + n // 2) % n * w, 0, w, h).px]
            for j in range(h):
                q = (h - j - .5) / h
                half = (r0 + (r1 - r0) * q) * k + .55
                for a in range(w):
                    if abs(a + .5 - w / 2) > half:
                        f.set(a, j, None)
        return Paint(fn)
    for i in range(n):
        if mask and not mask(i):
            continue
        a = math.tau * i / n
        e = math.sin(a), 0, math.cos(a)
        t = math.cos(a), 0, -math.sin(a)
        u = e[0] * (r1 - r0) / L, (y1 - y0) / L, e[2] * (r1 - r0) / L
        m = _cross(t, u)
        s = .5 if inside else -.5
        C = [(x, 0, z)[j] + e[j] * (r0 + r1) / 2 + (0, (y0 + y1) / 2, 0)[j] + s * m[j] for j in range(3)]
        sheet(p, C, t, u, w, h, None if inside else gore(i), gore(i) if inside else None)
    if core and not inside:                             # unseen solid, so neighbours are shaded by it
        for y in range(y0, y1, 3):
            r = round(min(r0 + (r1 - r0) * (y - y0) / (y1 - y0), r0 + (r1 - r0) * (min(y + 3, y1) - y0) / (y1 - y0))) - 2
            solid_disc(p, c, r, y, min(y + 3, y1))


def solid_disc(p, c, r, y0, y1):
    for ins, d in circle(r) if r > 2 else ():
        if r - ins > 0 and r - d > 0:
            p.box((c[0] - r + ins, y0, c[1] - r + d), (c[0] + r - ins, y1, c[1] + r - d), None)


def _poly(r, n):
    ang = [(math.sin(2 * math.pi * k / n), math.cos(2 * math.pi * k / n)) for k in range(n)]
    return lambda a, b: max(a * c + b * s for c, s in ang) <= r


def flat_ring(p, c, R, r, y, up=None, down=None, n=16):
    """A flat annulus: `up` on its top at height y, or `down` on its underside."""
    outer, inner = _poly(R + .3, n), _poly(r - .3, n)

    def cut(paint):
        def fn(f):
            paint(f)
            for j in range(f.h):
                for i in range(f.w):
                    a, b = i + .5 - f.w / 2, j + .5 - f.h / 2
                    if not outer(a, b) or r and inner(a, b):
                        f.set(i, j, None)
        return Paint(fn)
    q = math.ceil(R)
    for paint, d in ((up, "up"), (down, "down")):
        if paint:
            y0 = y - 1 if d == "up" else y
            p.box((c[0] - q, y0, c[1] - q), (c[0] + q, y0 + 1, c[1] + q), None, solid=False, **{d: cut(paint)}).facet = "lrtb"


def torus(p, c, y, R, w, h, side, top, under, bev=2, n=16, inner=None):
    """A ring of box section with bevelled outer edges: outside radius R, w wide, h high, y its underside."""
    cone(p, c, R, R, y + bev, y + h - bev, side, n, core=False)
    cone(p, c, R, R - bev, y + h - bev, y + h, top, n, core=False)
    cone(p, c, R - bev, R, y, y + bev, under, n, core=False)
    cone(p, c, R - w, R - w, y, y + h, inner or side, n, inside=True)
    flat_ring(p, c, R - bev + .5, R - w, y + h, up=top, n=n)
    flat_ring(p, c, R - bev + .5, R - w, y, down=under, n=n)


def throat(p, c, r, y0, y1, side, rim, glow, wall=2, deep=5, n=8):
    """An open-topped collar with something burning down inside it."""
    cone(p, c, r, r, y0, y1, side, n, core=False)
    solid_disc(p, c, r - 1, y0, y1 - deep - 1)
    flat_ring(p, c, r, r - wall, y1, up=rim, n=n)
    cone(p, c, r - wall, r - wall, y1 - deep, y1, fill("oil", .5), n, inside=True)
    flat_ring(p, c, r - wall, 0, y1 - deep, up=glow, n=n)


def wheel_at(p, axis, c, r, a0, a1, face, tread):
    """A wheel on an axle: a tread of eight flats and a round face each side."""
    y, q = c
    h, turns = _facets(r, 8)
    f1, f2 = (("south", "north"), ("west", "east")) if axis == "x" else (("east", "west"), ("north", "south"))
    for a in turns:
        rot = (axis, a, (a0, y, q) if axis == "x" else (q, y, a0))
        for dy, dq, fs in ((r, h, ("up", "down")), (h, r, f1)):
            lo, hi = ((a0, y - dy, q - dq), (a1, y + dy, q + dq)) if axis == "x" else ((q - dq, y - dy, a0), (q + dq, y + dy, a1))
            p.box(lo, hi, tread, only=fs, solid=False, rot=rot).facet = "lrtb"
    ok = _poly(r + .3, 8)

    def cut(f):
        face(f)
        for j in range(f.h):
            for i in range(f.w):
                if not ok(i + .5 - r, j + .5 - r):
                    f.set(i, j, None)
    lo, hi = ((a0, y - r, q - r), (a1, y + r, q + r)) if axis == "x" else ((q - r, y - r, a0), (q + r, y + r, a1))
    p.box(lo, hi, Paint(cut), only=f2, solid=False).facet = "lrtb"


def tyre(m="steel", hub="char"):
    """A railway wheel: bright tread edge, dished web, boss."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot(x + .5 - c, y + .5 - c) / c
                f.set(x, y, T(m, .4) if r > .82 else T(hub, -1) if r > .7 else T(hub, .2) if r > .3 else T(hub, 1.2))
    return Paint(fn)


def embers(seed=3, lo=.6, hi=3.2):
    """Looking down on a bed of coals: hottest in the middle."""
    from painters import noise

    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) / (f.w / 2)
                k = hi - (hi - lo) * r + 2.4 * (noise(x, y, 3.2, seed) - .5)
                f.set(x, y, ("fire", max(0, min(4, int(k))), 1))
    return Paint(fn)


def ore(seed=0):
    """Broken rock on a belt."""
    from painters import h01, noise

    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = noise(x, y, 2.6, seed) + .5 * (h01(x, y, seed) - .5)
                m = "rust" if noise(x, y, 5, seed + 5) > .55 else "stone"
                f.set(x, y, T(m, 2.6 if k > .72 else 1.5 if k > .5 else .3 if k > .33 else -1.2))
    return Paint(fn)

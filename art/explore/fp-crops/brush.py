"""Helpers for things that grow: finer tones, cut-out drawing, leaves as folded strips."""
import math
from kit.paint import Paint, hash_
from painters import h01, noise
from shapes import sheet

ALLSIDES = ("north", "south", "east", "west")


def t(m, d=0.0):
    """A texel of a nine-tone ramp, `d` steps from its middle."""
    return m, max(0, min(8, round(4 + d)))


def draw(fn):
    """`fn(x, y, f)` gives (material, step) or None for clear."""
    def paint(f):
        for y in range(f.h):
            for x in range(f.w):
                c = fn(x, y, f)
                f.set(x, y, c and (c if len(c) == 2 and isinstance(c[1], int) and c[0] in ("ink",) else t(*c)))
    return Paint(paint)


def jit(x, y, s, a=1.0):
    return (h01(x, y, s) - .5) * a


def bx(p, lo, hi, paint, yaw=0, pivot=(32, 0, 32), **kw):
    kw.setdefault("solid", False)
    b = p.box(lo, hi, paint, rot=("y", yaw, pivot) if yaw else None, **kw)
    b.raw = True
    return b


def out(az):
    """Unit vector on the ground; 0 is north, 90 east."""
    a = math.radians(az)
    return math.sin(a), 0, -math.cos(a)


def strip(p, start, az, folds, wide, top, under=None, twist=0):
    """A leaf as a folded strip. `folds` lists (length, pitch in degrees above
    level) from the stem outward. `top(x, s)` and `under(x, s)` colour the
    texel x across and s along; under=None leaves the lower side undrawn."""
    d, P, s0 = out(az), list(start), 0
    total = sum(L for L, _ in folds)
    for L, pitch in folds:
        a = math.radians(pitch)
        u = (d[0] * math.cos(a), math.sin(a), d[2] * math.cos(a))
        n = (-d[0] * math.sin(a), math.cos(a), -d[2] * math.sin(a))
        c = (u[1] * n[2] - u[2] * n[1], u[2] * n[0] - u[0] * n[2], u[0] * n[1] - u[1] * n[0])
        if twist:
            k, s = math.cos(math.radians(twist)), math.sin(math.radians(twist))
            c, n = tuple(c[i] * k + n[i] * s for i in range(3)), tuple(n[i] * k - c[i] * s for i in range(3))
        C = [P[i] + u[i] * L / 2 for i in range(3)]
        up = draw(lambda x, y, f, s0=s0, L=L: top(x, s0 + L - 1 - y))
        dn = under and draw(lambda x, y, f, s0=s0, L=L: under(wide - 1 - x, s0 + L - 1 - y))
        sheet(p, C, c, u, wide, L, up, dn).raw = True
        P = [P[i] + u[i] * L for i in range(3)]
        s0 += L
    return P, total


def dome(p, c, y0, y1, base, crown, yaw, side, top=None, down=None, drop=0, sunk=0):
    """A square cap: four sloping sides cut to meet at the corners, base and
    crown widths given as (x, z), and a flat top. `side(x, y, f)`, `top`, `down`
    are drawing functions; `drop` lets the sides hang below y0,
    `sunk` sets the top that far down inside them."""
    a = math.radians(yaw)
    ex, ez = (math.cos(a), 0, -math.sin(a)), (math.sin(a), 0, math.cos(a))       # the model's x and z after the turn
    for k, (w0, w1, r0, r1, t_, o) in enumerate((
            (base[0], crown[0], base[1] / 2, crown[1] / 2, ex, ez), (base[0], crown[0], base[1] / 2, crown[1] / 2, tuple(-v for v in ex), tuple(-v for v in ez)),
            (base[1], crown[1], base[0] / 2, crown[0] / 2, tuple(-v for v in ez), ex), (base[1], crown[1], base[0] / 2, crown[0] / 2, ez, tuple(-v for v in ex)))):
        H, run = y1 - y0, r0 - r1
        L = math.hypot(H, run)
        u = tuple(-o[i] * run / L + (H / L if i == 1 else 0) for i in range(3))
        full = round(L) + drop
        W = max(1, round(max(w0, w1)))
        mid = [c[0] + o[0] * r0, y0, c[1] + o[2] * r0]
        C = [mid[i] + u[i] * (L - full / 2) - (o[i] * H / L + (run / L if i == 1 else 0)) * .5 for i in range(3)]

        def cut(x, y, f, w0=w0, w1=w1, L=L, k=k):
            half = (w1 + (w0 - w1) * min(1.0, (y + .5) / L)) / 2
            e = half - abs(x + .5 - f.w / 2)
            return None if e < -.3 else side(x, y, f, e, k)
        sheet(p, C, t_, u, W, full, draw(cut)).raw = True
    v = (c[0], 0, c[1])
    for fn, w, y, d in ((top, crown, y1, "up"), (down, base, y0, "down")):
        if fn:
            if d == "up":                                             # a hair wide and low, so no light shows at the seam
                w = (w[0] + 1, w[1] + 1)
            lo = (round(c[0] - w[0] / 2), y - 2 - sunk if d == "up" else y, round(c[1] - w[1] / 2))
            bx(p, lo, (lo[0] + round(w[0]), lo[1] + 1, lo[2] + round(w[1])), draw(fn), yaw, v, only=(d,))

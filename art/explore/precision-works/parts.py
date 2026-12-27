"""Geometry helpers shared by the Precision Works models."""
import math
from kit.model import _share

SIDES = ("north", "south", "east", "west")


def beam(part, p0, p1, w, d, paint, **kw):
    """A w by d bar from p0 to p1: a box built upright at p0, then turned."""
    v = [b - a for a, b in zip(p0, p1)]
    L = math.sqrt(sum(c * c for c in v))
    n = [c / L for c in v]
    lo = (round(p0[0] - w / 2), round(p0[1]), round(p0[2] - d / 2))
    hi = (lo[0] + w, lo[1] + max(1, round(L)), lo[2] + d)
    axis = (n[2], 0, -n[0])
    if abs(axis[0]) + abs(axis[2]) < 1e-6:
        return part.box(lo, hi, paint, **kw)
    ang = math.degrees(math.acos(max(-1, min(1, n[1]))))
    return part.box(lo, hi, paint, rot=(axis, round(ang, 3), (lo[0] + w / 2, lo[1], lo[2] + d / 2)), **kw)


def slope(part, x0, x1, a, b, t, paint, **kw):
    """A slab t thick spanning x0..x1, from point a=(y, z) to b=(y, z): the
    slab's top surface runs through both. Turned about x."""
    (ya, za), (yb, zb) = a, b
    L = math.hypot(yb - ya, zb - za)
    cy, cz = (ya + yb) / 2, (za + zb) / 2
    n = max(1, round(L))
    z0 = round(cz - n / 2)
    y1 = round(cy)
    ang = math.degrees(math.atan2(-(yb - ya), zb - za))     # +x turn: south end dips
    return part.box((x0, y1 - t, z0), (x1, y1, z0 + n), paint, rot=("x", round(ang, 3), (0, cy, cz)), **kw)


def fine(r, n):
    """Corner steps for a rounder prism than the kit's `circle`: about n steps,
    each (inset, depth), chosen so the corners sit on the circle."""
    true = [round(r - math.sqrt(max(0, r * r - (r - d - .5) ** 2))) for d in range(r)]
    out = []
    for k in range(n):
        d = round(r * (1 - math.cos(math.pi / 2 * k / n)))
        d = min(d, r - 1)
        ins = true[d] if k else true[0]
        if not out or (ins != out[-1][0] and d != out[-1][1]):
            out.append((ins, d))
    out[-1] = (0, out[-1][1])
    return out


def drum(part, c, r, length, paint, n=7, axis="y", **kw):
    """A round bar like `part.cyl`, with finer corners for the big vessels."""
    a = "xyz".index(axis)
    lo = [c[k] if k == a else c[k] - r for k in range(3)]
    hi = [c[k] + length if k == a else c[k] + r for k in range(3)]
    part.round(lo, hi, fine(r, n), paint, axis=axis, **kw)


def octagon(part, c, across, y0, y1, side, top, corner=None):
    """An eight-sided upright prism: two crossed boxes plus the same box turned
    45 degrees each way. The turned pair stops one pixel short, so no two tops
    share a plane. `top` is painted once across the whole and shared out; the
    four corner triangles take `corner`."""
    cx, cz = c
    h = across // 2
    s = round(across * math.tan(math.radians(22.5)) / 2)
    lo, hi = (cx - h, y0, cz - h), (cx + h, y1, cz + h)
    for l, u in (((cx - h, y0, cz - s), (cx + h, y1, cz + s)), ((cx - s, y0, cz - h), (cx + s, y1, cz + h))):
        part.box(l, u, top, side=side, up=_share(top, lo, hi, l, u, "up"), only=("up", *SIDES))
    for a in (45, -45):
        part.box((cx - h, y0, cz - s), (cx + h, y1 - 1, cz + s), corner or top, side=side, only=("up", "east", "west"), rot=("y", a, (cx, 0, cz)))

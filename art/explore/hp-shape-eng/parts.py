"""Named plant components. Every function adds one thing an engineer would name.
Axes: x east, y up, z south; lengths in 1/32 tile (6 cm)."""
import math
from kit.paint import Paint, at, rect
from painters import (T, bare, chequer, concrete, flat, galv, grating, hazard, ladder, lamp, louvre, nameplate, on, plate, px, railing, rows, seam, NOTHING)

ALL5 = ("north", "south", "east", "west", "up")


def drum(p, c, r, length, paint, axis="y", cap=None, under=False, **kw):
    """A round body whose faces are shaded as round."""
    k = len(p.boxes)
    if axis == "y" and not under:
        kw.setdefault("only", ALL5)                 # it stands on something
    p.cyl(c, r, length, paint, axis=axis, cap=cap, **kw)
    for b in p.boxes[k:]:
        b.cylinder = ("xyz".index(axis), c, r)


def slab(p, x0, z0, x1, z1, h=3, joint=True, stain=NOTHING):
    """Foundation: a pour with a chamfered top edge and a broom finish."""
    def top(f):
        if joint and f.w > 60:
            seam(f, f.w // 2, 0, 1, f.h)
    p.box((x0, 0, z0), (x1, h - 1, z1), concrete(-1), up=concrete(0))
    p.box((x0 + 1, h - 1, z0 + 1), (x1 - 1, h, z1 - 1), concrete(0), up=concrete(0) + on(top) + stain)


def bolts(pts):
    """Anchor nuts on a base plate, seen from above: washer shade and a bright nut."""
    def fn(f):
        for x, y in pts:
            x, y = x if x >= 0 else f.w + x, y if y >= 0 else f.h + y
            for a, b in ((1, 0), (0, 1), (1, 1)):
                f.step(x + a, y + b, -2)
            f.set(x, y, T("steel", 1))
    return Paint(fn)


def edgebolts(pitch=12, inset=2):
    def fn(f):
        pts = [(x, y) for x in range(inset, f.w - 1, pitch) for y in (inset, f.h - inset - 1)]
        pts += [(x, y) for y in range(inset + pitch, f.h - inset - 2, pitch) for x in (inset, f.w - inset - 1)]
        bolts(pts)(f)
    return Paint(fn)


def strut(p, plane, at_, a, b, w, t, paint, **kw):
    """A straight member from a to b. `plane` "yz" or "xy": a and b are (y, z)
    or (x, y); `at_` is its lower x (or z); w its size along that axis, t its depth."""
    L = round(math.hypot(a[0] - b[0], a[1] - b[1]))
    if plane == "yz":
        (y0, z0), (y1, z1) = a, b
        ang = math.degrees(math.atan2(z1 - z0, y1 - y0))
        lo = (at_, round(y0), round(z0 - t / 2))
        with p.rotated("x", ang, (at_, y0, z0)):
            return p.box(lo, (at_ + w, lo[1] + L, lo[2] + t), paint, **kw)
    (x0, y0), (x1, y1) = a, b
    ang = -math.degrees(math.atan2(x1 - x0, y1 - y0))
    lo = (round(x0 - t / 2), round(y0), at_)
    with p.rotated("z", ang, (x0, y0, at_)):
        return p.box(lo, (lo[0] + t, lo[1] + L, at_ + w), paint, **kw)


def rung(p, face, u, v, y0, y1, w=9, m="safety"):
    """A ladder of width w. face "south"/"north": u is x, v is z; else u is z, v is x."""
    lo, hi = ((u, y0, v), (u + w, y1, v + 1)) if face in ("south", "north") else ((v, y0, u), (v + 1, y1, u + w))
    p.box(lo, hi, ladder(m), solid=False, only=("north", "south") if face in ("south", "north") else ("east", "west"))


def rail(p, a, b, y, m="safety", h=17):
    """A handrail between plan points a and b (axis-aligned), standing at height y."""
    (x0, z0), (x1, z1) = a, b
    x0, x1, z0, z1 = min(x0, x1), max(x0, x1), min(z0, z1), max(z0, z1)
    if x0 == x1:
        p.box((x0, y, z0), (x0 + 1, y + h, z1), railing(m), solid=False, up=flat(m, 1), only=("east", "west", "up"))
    else:
        p.box((x0, y, z0), (x1, y + h, z0 + 1), railing(m), solid=False, up=flat(m, 1), only=("north", "south", "up"))


def deck(p, lo, hi, m="charcoal", floor=None):
    """A walkway: bar grating in a channel edge."""
    p.box(lo, hi, flat(m) + on(lambda f: f.rect(0, f.h - 1, f.w, 1, T(m, -2))), up=(floor or grating()) + on(lambda f: [f.rect(*r, T(m, 1)) for r in ((0, 0, f.w, 1), (0, f.h - 1, f.w, 1), (0, 0, 1, f.h), (f.w - 1, 0, 1, f.h))]), down=grating("charcoal", -1))


def beam(m, d=0, vertical=True):
    """A rolled section seen from the side: lit flanges, shaded web."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k, L = (x, f.w) if vertical else (y, f.h)
                f.set(x, y, T(m, d + (1 if k == 0 else 0 if k == L - 1 else -1)) if L > 2 else T(m, d))
    return Paint(fn)


def post(p, x, z, y0, y1, m="charcoal", s=3, foot=True):
    p.box((x, y0, z), (x + s, y1, z + s), beam(m), only=("north", "south", "east", "west"))
    if foot:
        p.box((x - 1, y0, z - 1), (x + s + 1, y0 + 1, z + s + 1), flat(m, 0), only=ALL5)


def pipe(p, pts, r=1, m="galv", d=0, ends=(False, False), flange="charcoal"):
    """A run of pipe through axis-aligned points, `2r` square, flanged where asked."""
    for k, (a, b) in enumerate(zip(pts, pts[1:])):
        ax = [i for i in range(3) if a[i] != b[i]][0]
        lo, hi = [min(a[i], b[i]) - r for i in range(3)], [max(a[i], b[i]) + r for i in range(3)]
        s = 1 if b[ax] > a[ax] else -1
        if k == 0:
            if s > 0: lo[ax] = a[ax]
            else: hi[ax] = a[ax]
        if k == len(pts) - 2:
            if s > 0: hi[ax] = b[ax]
            else: lo[ax] = b[ax]
        if k:                                       # butt against the elbow already drawn
            if s > 0: lo[ax] = a[ax] + r
            else: hi[ax] = a[ax] - r
        if lo[ax] >= hi[ax]:
            continue
        q = p.box(lo, hi, flat(m, d))
        q.cylinder = (ax, [(lo[i] + hi[i]) / 2 for i in range(3)], r + .01) if r > 1 else None
    for on_, pt, nb in ((ends[0], pts[0], pts[1]), (ends[1], pts[-1], pts[-2])):
        if on_:
            ax = [i for i in range(3) if pt[i] != nb[i]][0]
            lo, hi = [v - r - 1 for v in pt], [v + r + 1 for v in pt]
            lo[ax], hi[ax] = (pt[ax], pt[ax] + 2) if nb[ax] > pt[ax] else (pt[ax] - 2, pt[ax])
            p.box(lo, hi, flat(flange, 1))


def motor(p, c, length, axis="x", r=5, m="charcoal", box="up"):
    """TEFC motor: finned barrel, fan cowl, end shield, terminal box, feet."""
    a = "xyz".index(axis)
    fins = rows(m, (1, -1), 0) if axis != "y" else rows(m, (1, -1), 0)
    fins_v = Paint(lambda f: [f.set(x, y, T(m, (1, -1)[(x if a == 1 else y) % 2])) for y in range(f.h) for x in range(f.w)])
    drum(p, c, r, length, fins_v if a == 1 else fins, axis=axis, cap=flat(m, 0) + rect(None, None, 4, 4, m, 1))
    e = list(c)
    e[a] += length
    cowl = max(2, length // 5)
    drum(p, e, r, cowl, flat(m, 1), axis=axis, cap=grating(m, 0))
    if a != 1:
        lo, hi = [c[0] - r + 1, c[1] - r - 1, c[2] - r + 1], [c[0] + r - 1, c[1] - r, c[2] + r - 1]
        lo[a], hi[a] = c[a] + 2, c[a] + length - 1
        p.box(lo, hi, flat(m, -1), only=ALL5)
        lo, hi = [c[0] - 2, c[1] + r, c[2] - 2], [c[0] + 2, c[1] + r + 2, c[2] + 2]
        lo[a], hi[a] = c[a] + length // 2 - 2, c[a] + length // 2 + 3
        p.box(lo, hi, flat(m, 1))


def cabinet(p, lo, hi, m="charcoal", face="south", doors=1, d=0, signs=True, plinth=True):
    """Control cabinet: plinth, doors with handles, vent, lamps, rain lip."""
    def front(f):
        w = f.w // doors
        for k in range(doors):
            x = k * w
            for y in range(1, f.h - 1):
                f.step(x + w - 1, y, -2), f.step(x, y, 1)
            f.rect(x + w - 3, f.h // 2 - 2, 1, 5, T("steel", 1))
            if w >= 8:
                for j in range(6):
                    for i in range(x + 2, x + w - 4):
                        f.step(i, f.h - 9 + j, (1, -1, -3)[j % 3])
    body = flat(m, d)
    s = body + on(front)
    if signs:
        s = s + nameplate(2, 3, 5, 3) + lamp(3, 8, "go") + lamp(5, 8, "amber")
    y = lo[1] + (2 if plinth else 0)
    if plinth:
        l, h = [lo[0] + 1, lo[1], lo[2] + 1], [hi[0] - 1, y, hi[2] - 1]
        p.box(l, h, flat("cast", -2), only=ALL5)
    p.box((lo[0], y, lo[2]), hi, body, up=flat(m, d + 1), **{face: s})


def handwheel(p, c, axis="y", r=3):
    """A valve wheel, one of the few pure signals on site."""
    a = "xyz".index(axis)
    lo, hi = [v - r for v in c], [v + r + 1 for v in c]
    lo[a], hi[a] = c[a], c[a] + 1

    def fn(f):
        q = (f.w - 1) / 2
        for y in range(f.h):
            for x in range(f.w):
                e = ((x - q) ** 2 + (y - q) ** 2) ** .5
                f.set(x, y, T("valve", 0) if q - 1 < e <= q + .5 or x == q or y == q else None)
    only = {0: ("east", "west"), 1: ("up", "down"), 2: ("north", "south")}[a]
    p.box(lo, hi, Paint(fn), only=only, solid=False)

"""Real fittings, built once and used everywhere: turned drums, handrails,
ladders, pipe runs, motors, cabinets, foundations."""
import math
from kit import Model, anim                                      # noqa: F401
from kit.model import DIRS                                       # noqa: F401
from kit.paint import Face, Paint, at                            # noqa: F401
from painters import *                                           # noqa: F401,F403
from painters import T, flat, galv, ladder, louvre, lit, machined, panel, px, railing, ribbed, round_cut, sides, NOTHING


class Plant(Model):
    def __init__(self, name, footprint, era="middle", key="none", **kw):
        super().__init__(name, footprint, key, res=32, contact=0, **kw)
        self.era = era


def turned(paint):
    """Rotate a paint a quarter turn, for drums lying along x."""
    def fn(f):
        g = Face(f.h, f.w, pal=f.pal)
        paint(g)
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, g.px[x][f.h - 1 - y])
    return Paint(fn)


def drum(p, c, r, length, paint, axis="y", n=None, on=None, cap=None, cap_t=1, over=0, arc=None):
    """A true round: flat facets turned about the axis (n sides). `paint` is
    drawn on each facet, round the drum across, along the drum down; `on` maps
    facet numbers to other paints. `cap` closes the ends with stepped discs
    `cap_t` thick standing `over` proud. Facet 0 faces east (or up when lying),
    counting towards north (or onward about the axis)."""
    n = n or sides(r)
    a = "xyz".index(axis)
    w = max(2, math.ceil(r * math.tan(math.pi / n)) * 2)
    h = w // 2
    lo, hi = list(c), list(c)
    hi[a] = c[a] + length
    pro = [0, 0, 0]
    if axis == "y":
        lo[0], hi[0], lo[2], hi[2] = c[0] - r, c[0] + r, c[2] - h, c[2] + h
        faces = ("east", "west")
    else:
        s = 2 if axis == "x" else 0
        lo[1], hi[1], lo[s], hi[s] = c[1] - r, c[1] + r, c[s] - h, c[s] + h
        faces = ("up", "down")
    wrap = turned if axis == "x" else (lambda q: q)
    for k in range(n // 2):
        q = [(on or {}).get(k, paint), (on or {}).get(k + n // 2, paint)]
        only = [f for f, i in zip(faces, (k, k + n // 2)) if arc is None or i in arc]
        if only:
            p.box(lo, hi, wrap(paint), only=tuple(only), solid=False, rot=(axis, 360 / n * k, tuple(c)) if k else None,
                  **{f: wrap(x) for f, x in zip(faces, q)})
    if not hasattr(p, "rounds"):
        p.rounds = []
    rl, rh = [v - r for v in c], [v + r for v in c]
    rl[a], rh[a] = c[a], c[a] + length
    p.rounds.append((rl, rh, a, r))
    if cap:
        R = r + over
        e = list(c)
        if axis != "y" or over:
            e[a] = c[a] - (cap_t if not over else 0)
            disc(p, e, R, cap_t, cap, axis, n=n)
        e = list(c)
        e[a] = c[a] + length - (cap_t if over else 0)
        disc(p, e, R, cap_t, cap, axis, n=n)


def disc(p, c, r, t, paint, axis="y", side=None, n=None, under=True):
    """A flat round plate `t` thick: turned edge, and faces cut to a circle."""
    a = "xyz".index(axis)
    drum(p, c, r, t, side or paint, axis, n=n)
    lo, hi = [v - r for v in c], [v + r for v in c]
    lo[a], hi[a] = c[a], c[a] + t
    ends = {0: ("east", "west"), 1: ("up", "down"), 2: ("south", "north")}[a]
    p.box(lo, hi, round_cut(paint, 0, n), only=ends if under else ends[:1], solid=False)


def dome(p, c, r, paint, steps=((0, 2), (3, 2), (7, 2)), up=None):
    """A dished head from stacked plates."""
    y = c[1]
    for ins, t in steps:
        if r - ins > 1:
            disc(p, (c[0], y, c[2]), r - ins, t, up or paint, side=paint)
            y += t
    return y


def rail(p, x0, z0, x1, z1, y, h=17, m="safety"):
    """One straight run of handrail, 1 px thick."""
    if x0 == x1:
        x1 += 1
    else:
        z1 = z0 + 1
    long = ("east", "west") if x1 - x0 == 1 else ("north", "south")
    p.box((x0, y, z0), (x1, y + h, z1), railing(m), up=flat(m, 0), only=long + ("up",), solid=False)


def rungs(p, x, z, y0, y1, face="south", w=8, m="safety"):
    """A ladder 1 px thick, `w` wide, facing one way, standing 2 px off."""
    a, b = ((x, z), (x + w, z + 1)) if face in ("north", "south") else ((x, z), (x + 1, z + w))
    only = ("north", "south") if face in ("north", "south") else ("east", "west")
    p.box((a[0], y0, a[1]), (b[0], y1, b[1]), ladder(m), only=only, solid=False)


def pipe(p, pts, t=3, paint=None, flange=None):
    """A run of pipe through corner points, square-cut, `t` across. `flange`
    puts a collar at both ends."""
    paint = paint or galv()
    for a, b in zip(pts, pts[1:]):
        k = [i for i in range(3) if a[i] != b[i]][0]
        lo, hi = list(a), [v + t for v in a]
        lo[k], hi[k] = min(a[k], b[k]), max(a[k], b[k]) + t
        p.box(lo, hi, paint)
    if flange:
        for a, b in ((pts[0], pts[1]), (pts[-1], pts[-2])):
            k = [i for i in range(3) if a[i] != b[i]][0]
            lo, hi = [v - 1 for v in a], [v + t + 1 for v in a]
            s = b[k] > a[k]
            lo[k], hi[k] = (a[k], a[k] + 1) if s else (a[k] + t - 1, a[k] + t)
            p.box(lo, hi, flange)


def motor(p, c, r, length, axis="x", m="charcoal", box=True, feet=True):
    """A finned induction motor: ribbed frame, end bells, terminal box, feet."""
    a = "xyz".index(axis)
    drum(p, c, r, length, ribbed(m, (1, -1, -3)), axis, cap=flat(m, 1), cap_t=2)
    lo, hi = [v - r + 1 for v in c], [v + r - 1 for v in c]
    if axis == "y":
        return
    lo[a], hi[a] = c[a] + 2, c[a] + length - 2
    if feet:
        p.box((lo[0], c[1] - r - 1, lo[2]), (hi[0], c[1] - r + 1, hi[2]), flat(m, -1))
    if box:
        q = [lo[0], c[1] + r - 1, lo[2]], [hi[0], c[1] + r + 2, hi[2]]
        s = 2 if axis == "x" else 0
        q[0][s], q[1][s] = c[s] - 2, c[s] + 3
        q[0][a], q[1][a] = c[a] + length // 3, c[a] + length // 3 + 5
        p.box(*q, flat(m, 1))


def cabinet(p, lo, hi, m="charcoal", face="south", d=1, lamp="go", vents=True):
    """A control cabinet with a door, handle, vents and one pilot lamp."""
    q = flat(m, d)
    w = (hi[0] - lo[0]) if face in ("north", "south") else (hi[2] - lo[2])
    h = hi[1] - lo[1]
    front = q + panel(1, 1, w - 2, h - 2, False) + px(-4, None, "steel", 0, 1, 3)
    if vents and h > 14:
        front = front + louvre(3, -4, w - 6, 6)
    if lamp:
        front = front + lit(3, 4, lamp) + px(5, 4, "stencil", -1, 3, 1)
    p.box(lo, hi, q, **{face: front})


def slab(p, x0, z0, x1, z1, h=4, bolts_at=(), joint=0, d=0):
    """A foundation: chamfered pour, grouted, with anchor bolts."""
    p.box((x0, 0, z0), (x1, h - 1, z1), concrete(d - 1))
    p.box((x0 + 1, h - 1, z0 + 1), (x1 - 1, h, z1 - 1), concrete(d + 1), up=concrete(d, joint))
    for x, z in bolts_at:
        p.box((x, h, z), (x + 2, h + 1, z + 2), flat("steel", -1), only=("up", "north", "south", "east", "west"))


def beam(p, lo, hi, m="charcoal", d=0):
    """An I-beam lying along its longer side: flanges and a shadowed web."""
    def web(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T(m, d + 1 if y == 0 else d if y in (1, f.h - 1) else d - 2))
        for x in range(7, f.w, 16):
            if f.w > 14:
                f.rect(x, 2, 1, f.h - 3, T(m, d))
    lng = hi[0] - lo[0] > hi[2] - lo[2]
    s = Paint(web)
    p.box(lo, hi, flat(m, d), **(dict(north=s, south=s) if lng else dict(east=s, west=s)))


def handwheel(p, c, axis="z", r=3, m="signal"):
    """A valve wheel: a small painted ring on a stem."""
    a = "xyz".index(axis)
    lo, hi = [v - r for v in c], [v + r for v in c]
    lo[a], hi[a] = c[a], c[a] + 1
    only = {0: ("east", "west"), 1: ("up", "down"), 2: ("north", "south")}[a]
    ring = Paint(lambda f: [f.set(x, y, T(m) if 1.8 <= math.hypot(x - (f.w - 1) / 2, y - (f.h - 1) / 2) <= f.w / 2 else T("steel", -1) if x == f.w // 2 or y == f.h // 2 else None) for y in range(f.h) for x in range(f.w)])
    p.box(lo, hi, ring, only=only, solid=False)


def stroke(depth, rate=1, offset=0):
    return anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=depth, rate=rate, offset=offset, wave="tri")


def facet(p, at_, nrm, w, h, paint, both=False):
    """One flat sheet `w` by `h`, centred on a point, facing any way, its top
    edge as near upright as it can be. Cones, domes and dishes are made of these."""
    L = math.sqrt(sum(a * a for a in nrm))
    n = [a / L for a in nrm]
    r = [n[2], 0, -n[0]]
    q = math.hypot(r[0], r[2])
    r = [1, 0, 0] if q < 1e-6 else [a / q for a in r]
    u = [n[1] * r[2] - n[2] * r[1], n[2] * r[0] - n[0] * r[2], n[0] * r[1] - n[1] * r[0]]
    tr = r[0] + u[1] + n[2]
    ang = math.acos(max(-1, min(1, (tr - 1) / 2)))
    ax = [u[2] - n[1], n[0] - r[2], r[1] - u[0]]
    s = math.sqrt(sum(a * a for a in ax))
    if ang > math.pi - 1e-4:
        d = [r[0] + 1, u[1] + 1, n[2] + 1]                          # half a turn: the axis is a column of R + 1
        ax = max(([d[0], r[1], r[2]], [u[0], d[1], u[2]], [n[0], n[1], d[2]]), key=lambda v: sum(a * a for a in v))
        s = 1
    c = [round(a) for a in at_]
    w, h = max(2, 2 * math.ceil(w / 2)), max(2, 2 * math.ceil(h / 2))
    rot = (tuple(ax), math.degrees(ang), tuple(c)) if s > 1e-6 else None
    p.box((c[0] - w // 2, c[1] - h // 2, c[2] - 1), (c[0] + w // 2, c[1] + h // 2, c[2]), paint, only=("south", "north") if both else ("south",), solid=False, rot=rot)


def tapered(paint, wt, wb):
    """Trim a panel to a trapezium, `wt` across the top and `wb` across the foot."""
    def fn(f):
        paint.fn(f)
        for y in range(f.h):
            half = (wt + (wb - wt) * (y + .5) / f.h) / 2 + .55
            for x in range(f.w):
                if abs(x + .5 - f.w / 2) > half:
                    f.set(x, y, None)
    return Paint(fn)


def cone(p, c, r0, r1, h, paint, n=12, cap=None):
    """A tapered round: `r0` at the foot, `r1` at the top."""
    s = math.hypot(h, r0 - r1)
    for k in range(n):
        a = 2 * math.pi * k / n
        d = (math.sin(a), math.cos(a))
        rm = (r0 + r1) / 2 * math.cos(math.pi / n * .5)
        facet(p, (c[0] + rm * d[0], c[1] + h / 2, c[2] + rm * d[1]), (d[0] * h, r0 - r1, d[1] * h), 2 * max(r0, r1) * math.tan(math.pi / n) + 1, s, tapered(paint, 2 * r1 * math.tan(math.pi / n), 2 * r0 * math.tan(math.pi / n)))
    if not hasattr(p, "rounds"):
        p.rounds = []
    R = min(r0, r1)
    p.rounds.append(([c[0] - R, c[1], c[2] - R], [c[0] + R, c[1] + h, c[2] + R], 1, R))
    if cap:
        p.box((c[0] - r1, c[1] + h - 1, c[2] - r1), (c[0] + r1, c[1] + h, c[2] + r1), round_cut(cap, 0, n), only=("up",), solid=False)


def sphere(p, c, r, paint, bands=((0, 30), (30, 60)), n=12, pole=True):
    """Part of a ball, as rings of flat panels between two elevations."""
    for k, (a0, a1) in enumerate(bands):
        e = math.radians((a0 + a1) / 2)
        h = 2 * r * math.tan(math.radians(a1 - a0) / 2) + 1
        w = 2 * r * math.cos(math.radians(min(abs(a0), abs(a1)) if a0 * a1 >= 0 else 0)) * math.tan(math.pi / n) + 1
        t0, t1 = (2 * r * math.cos(math.radians(q)) * math.tan(math.pi / n) for q in (a0, a1))
        for i in range(n):
            a = 2 * math.pi * i / n
            d = (math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e))
            facet(p, [c[j] + r * d[j] for j in range(3)], d, w, h, tapered(paint, t1, t0))
    if pole:
        q = round(r * math.cos(math.radians(bands[-1][1]))) + 1
        y = c[1] + round(r * math.sin(math.radians((bands[-1][1] + 90) / 2)))
        p.box((c[0] - q, y - 1, c[2] - q), (c[0] + q, y, c[2] + q), round_cut(paint), only=("up",), solid=False)

"""Recurring pieces of plant. A `drum` is a true many-sided vessel: slabs
turned about the axis, a stepped core inside them so that neighbours are shaded
and hidden correctly, and round lids cut from one square face."""
import math
from kit import Model
from kit.model import circle
from kit.paint import Paint
from painters import T, disc, flat, ladder, railing

EVERY = ("north", "south", "east", "west", "up", "down")
WALLS = ("north", "south", "east", "west")
STEP = math.log(1.12)


def machine(name, size=(3, 3), key="none", **kw):
    return Model(name, size, key, res=32, contact=0, **kw)


def _engine(n):
    x, y, z = map(abs, n)
    if y >= max(x, z) - 1e-6:
        return 1.0 if n[1] > 0 else .5
    return .8 if z >= x - 1e-6 else .6


def _round_light(n):
    """Tones to add to a facet so a cylinder turns smoothly, though the game
    lights it in three flat levels."""
    want = n[0] ** 2 * .6 + n[2] ** 2 * .8 + n[1] ** 2 * (1 if n[1] > 0 else .5)
    want *= 1 + .10 * (n[0] * .5 + n[2] * .6 + n[1] * .4)               # a little more sky to the south-east
    return max(-2.2, min(2.2, math.log(want / _engine(n)) / STEP))


def drum(p, c, r, length, paint, axis="y", sides=16, cap=None, ends=(1, 1), proxy=True, gloss=0, facets=None, belly=False):
    """`c` is the middle of the low end; `paint` covers one facet (or a function
    of the facet's number); `cap` paints the square its lid is cut from."""
    a = "xyz".index(axis)
    s = math.ceil(2 * r * math.tan(math.pi / sides) - .2)
    s += s % 2
    h = s / 2
    c = list(c)
    mid = list(c)
    mid[a] += length / 2
    ua, va = [k for k in range(3) if k != a]
    for k in range(sides // 2):
        deg = 360 / sides * k
        if axis == "y" and deg % 90 == 45:                               # between two light levels: lean to the darker, whose steps up are finer
            deg += .06 if deg == 45 else -.06
        lo, hi = [0] * 3, [0] * 3
        lo[a], hi[a] = c[a], c[a] + length
        lo[ua], hi[ua] = int(c[ua] - h), int(c[ua] + h)
        lo[va], hi[va] = c[va] - r, c[va] + r
        d0, d1 = {("y"): ("north", "south"), "x": ("north", "south"), "z": ("down", "up")}[axis] if va != 1 else ("down", "up")
        over = {}
        for f, sg in ((d0, -1), (d1, 1)):
            n = [0, 0, 0]
            n[va] = sg
            th = math.radians(deg)
            cs, sn = math.cos(th), math.sin(th)
            x, y, z = n
            n = {"x": (x, y * cs - z * sn, y * sn + z * cs), "y": (x * cs + z * sn, y, z * cs - x * sn), "z": (x * cs - y * sn, x * sn + y * cs, z)}[axis]
            if n[1] < -.8 and not belly and not p.moves or facets and not facets(n):
                continue
            q = _round_light(n)
            if gloss:
                g = max(0, n[0] * .62 + n[2] * .62 + n[1] * .48) ** 8
                q += gloss * g
            over[f] = _shift(paint, q)
        if over:
            b = p.box(lo, hi, None, only=tuple(over), solid=False, rot=(axis, deg, c) if k else None, **over)
            b.nochip = b.lit = True
    if proxy and r > 3:
        rr = r - max(1, round(r * .1))
        lo = [v - rr for v in c]
        hi = [v + rr for v in c]
        lo[a], hi[a] = c[a], c[a] + length
        p.round(lo, hi, circle(rr), flat("charcoal"), axis=axis, only=("none",))
    if sides == 8 and r in (5, 10) and a != 1:                           # facets fall a hair short at these sizes: line the joint
        k = round(r * .6)
        lo, hi = [v - k for v in c], [v + k for v in c]
        lo[a], hi[a] = c[a], c[a] + length
        p.box(lo, hi, _shift(paint, -1), only=("up",), solid=False).nochip = True
    if cap is not None:
        lo, hi = [v - r for v in c], [v + r for v in c]
        lo[a], hi[a] = c[a], c[a] + length
        f = {0: ("west", "east"), 1: ("down", "up"), 2: ("north", "south")}[a]
        only = tuple(e for e, on in zip(f, ends) if on)
        if a == 1:
            only = tuple(e for e in only if e == "up" or ends[0] == 2)
        if only:
            p.box(lo, hi, _shaped(cap, r, sides), only=only, solid=False).nochip = True


def _shift(paint, q):
    def fn(f):
        paint(f)
        for y in range(f.h):
            for x in range(f.w):
                f.step(x, y, q)
    return Paint(fn)


def _shaped(cap, r, sides):
    """Cut any paint to the drum's own many-sided outline."""
    ns = [(math.cos(2 * math.pi * k / sides), math.sin(2 * math.pi * k / sides)) for k in range(sides)]

    def fn(f):
        cap(f)
        c = (f.w - 1) / 2
        for y in range(f.h):
            for x in range(f.w):
                if max((x - c) * a + (y - c) * b for a, b in ns) > (r - .35 if r >= 20 else r):
                    f.set(x, y, None)
    return Paint(fn)


def dome(p, c, r, paint, steps=((1, .0, 2), (.86, 0, 2), (.6, 0, 1)), cap=None, sides=16):
    """A dished vessel end as shallow drums."""
    y = c[1]
    for i, (k, _, h) in enumerate(steps):
        rr = max(2, round(r * k))
        drum(p, (c[0], y, c[2]), rr, h, paint, sides=sides if rr > 6 else 8, cap=cap or paint)
        y += h
    return y


def rail(p, lo, hi, m="galv", d=0, post=16, ends=(), **kw):
    """A handrail one texel thick between two corners; 17 high unless told."""
    faces = ("north", "south") if hi[2] - lo[2] == 1 else ("east", "west")
    p.box(lo, hi, railing(m, d, post, **kw), up=flat(m, d + .5), only=(*faces, "up"), solid=False).nochip = True


def climb(p, x0, y0, z0, x1, y1, z1, m="galv", d=0):
    """A ladder one texel thick."""
    faces = ("north", "south") if z1 - z0 == 1 else ("east", "west")
    p.box((x0, y0, z0), (x1, y1, z1), ladder(m, d), only=faces, solid=False).nochip = True


def pipe(p, pts, m="galv", r=1, d=0):
    """Square-drawn small bore pipe or conduit, 2r across, through the points
    (each run along one axis). Lit along its top edge."""
    skin = flat(m, d) + Paint(lambda f: [f.step(x, 0, .8) for x in range(f.w)] and [f.step(x, f.h - 1, -.8) for x in range(f.w) if f.h > 1] and None)
    for n, (a, b) in enumerate(zip(pts, pts[1:])):
        lo = [min(u, v) - r for u, v in zip(a, b)]
        hi = [max(u, v) + r for u, v in zip(a, b)]
        k = next(i for i in range(3) if a[i] != b[i])
        if n:                                                   # the elbow belongs to the run before
            if b[k] > a[k]:
                lo[k] += 2 * r
            else:
                hi[k] -= 2 * r
            if lo[k] >= hi[k]:
                continue
        up = k == 1
        p.box(lo, hi, flat(m, d) + Paint(lambda f: [f.step(0, y, .5) or f.step(f.w - 1, y, -.6) for y in range(f.h)] and None) if up else skin).nochip = True


def conduit(p, lo, hi, m="rubber", d=1):
    p.box(lo, hi, flat(m, d)).nochip = True


def motor(p, c, r, length, axis, paint_m="charcoal", d=0, sides=8, fan=1):
    """A finned electric motor on its feet, terminal box on top; `fan` is the cowl end."""
    from painters import fins
    along = {"x": True, "z": False, "y": True}[axis]
    a = "xyz".index(axis)
    body = fins(paint_m, d, vertical=False, period=3) if axis == "y" else Paint(lambda f: [f.set(x, y, T(paint_m, d + (.5 if (x if axis == "z" else y) % 2 else -1.5))) for y in range(f.h) for x in range(f.w)] and None)
    drum(p, c, r, length, body, axis=axis, sides=sides, cap=flat(paint_m, d - .4) + Paint(lambda f: f.rect(f.w // 2 - 1, f.h // 2 - 1, 2, 2, T("steel", -.5))))
    e = list(c)
    e[a] += length - 3 if fan else 0
    drum(p, e, r + 1, 3, flat(paint_m, d + .6), axis=axis, sides=sides, cap=disc(paint_m, d - .5, ring=lambda q, x, y: -1.6 if int(q) % 2 else 0), proxy=False)
    if axis != "y":
        lo, hi = [int(v - r + 1) for v in c], [int(v + r - 1) for v in c]
        lo[a], hi[a] = c[a] + 2, c[a] + length - 4
        lo[1], hi[1] = c[1] - r - 1, c[1] - r + 1
        p.box(lo, hi, flat(paint_m, d - 1))
        t0, t1 = [int(v - 2) for v in c], [int(v + 2) for v in c]
        t0[a], t1[a] = c[a] + 2, c[a] + 6
        t0[1], t1[1] = c[1] + r - 1, c[1] + r + 2
        p.box(t0, t1, flat(paint_m, d + .3))

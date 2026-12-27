"""Real fittings at real size, as few boxes as each can be drawn with.
Thin open things are single one-texel boxes with cut-out faces."""
import math
from kit.paint import Paint, rect, emit
from painters import (T, NOTHING, bars, boltrow, cage, chequer, concrete, disc, finned, flat, grating, ladder, lamp, louvre,
                      mesh, px, railing, rows, shift)

NS, EW = ("north", "south"), ("east", "west")
ALL5 = ("north", "south", "east", "west", "up")
RAIL = 17


def _phantom(p, lo, hi):
    p.box(lo, hi, None)


def drum(p, c, r, length, side, axis="y", cap=None, cap2=None, n=16, core=True, over=0, under=True, rim=None):
    """A true round bar or vessel: n facets from n/2 crossed slabs, and a cut-out
    disc for each end. Costs n + 1 or 2 quads. An invisible core gives the
    rest of the model something to be shaded and hidden by."""
    a = "xyz".index(axis)
    rim = r >= 8 if rim is None else rim
    from kit.paint import Face
    end = {}                                                # true polygon ends: each slab's own end face, all one flat tone
    for paint, nm in ((cap, ("east", "up", "south")[a]), (cap2, ("west", "down", "north")[a])):
        if paint and rim:
            t = paint(Face(2 * r, 2 * r)).get(r, 0)
            end[nm] = Paint(lambda f, t=t: f.rect(0, 0, f.w, f.h, t))
    s = max(1, math.ceil(2 * r * math.tan(math.pi / n) - .02))
    u, v = [(1, 2), (2, 0), (0, 1)][a]
    odd = s % 2
    for k in range(n // 2):
        lo, hi = [0] * 3, [0] * 3
        lo[a], hi[a] = c[a], c[a] + length
        lo[u], hi[u] = c[u] - r, c[u] + r
        lo[v], hi[v] = c[v] - s // 2, c[v] - s // 2 + s
        piv = [float(q) for q in c]
        piv[v] += odd / 2
        ang = k * 360 / n
        only = _ends(u)
        if not under:                                       # drop the facets nobody sees, on low horizontal pipes
            t = math.radians(ang)
            ny = math.cos(t) if a == 0 else math.sin(t)
            hi_f, lo_f = {0: ("east", "west"), 1: ("up", "down"), 2: ("south", "north")}[u]
            only = (() if ny < -.1 else (hi_f,)) + (() if ny > .1 else (lo_f,))
        q = p.box(lo, hi, side, only=tuple(only) + tuple(end), **end, rot=(axis, ang, piv) if k else None, solid=False)
        q.ends = tuple(end)
    if core:
        w = int(r * .7)
        lo, hi = [0] * 3, [0] * 3
        lo[a], hi[a] = c[a], c[a] + length
        for f, g in ((r - 1, int(r * .38)), (int(r * .38), r - 1), (w, w)):
            lo[u], hi[u], lo[v], hi[v] = c[u] - f, c[u] + f, c[v] - g, c[v] + g
            _phantom(p, list(lo), list(hi))
    R = r - 1 if rim else r
    for paint, at, d in ((cap, c[a] + length, 1), (cap2, c[a], 0)):
        if paint:
            lo, hi = [0] * 3, [0] * 3
            lo[a], hi[a] = ((at, at + 1) if d else (at - 1, at)) if rim else ((at - 1, at) if d else (at, at + 1))
            lo[u], hi[u], lo[v], hi[v] = c[u] - R, c[u] + R, c[v] - R, c[v] + R
            name = {(0, 1): "east", (0, 0): "west", (1, 1): "up", (1, 0): "down", (2, 1): "south", (2, 0): "north"}[a, d]
            p.box(lo, hi, paint, only=(name,), solid=False)


def _ends(u):
    return {0: EW, 1: ("up", "down"), 2: NS}[u]


def slab(p, x0, z0, x1, z1, h=3, bolts=()):
    """Foundation: a pour with a chamfered edge, standing in its own stain."""
    p.box((x0, 0, z0), (x1, h - 1, z1), concrete(-2))
    top = concrete(-1) + Paint(lambda f: [f.rect(x - x0 - 1, z - z0 - 1, 1, 1, T("steel", 0)) for x, z in bolts])
    p.box((x0 + 1, h - 1, z0 + 1), (x1 - 1, h, z1 - 1), concrete(0), up=top)


def rail(p, lo, hi, y, m="safety", post=16, kick="charcoal", h=RAIL, d=0):
    """A straight guardrail between two floor points, one texel thick."""
    (x0, z0), (x1, z1) = lo, hi
    if z0 == z1:
        p.box((x0, y, z0), (x1, y + h, z0 + 1), railing(m, d, post, kick), up=flat(m, d + 1), only=NS + ("up",), solid=False)
    else:
        p.box((x0, y, z0), (x0 + 1, y + h, z1), railing(m, d, post, kick), up=flat(m, d + 1), only=EW + ("up",), solid=False)


def climb(p, x, z, y0, y1, face, m="safety", caged=False, w=8):
    """A ladder standing one texel deep at (x, z), its rungs facing `face`. Runs
    past the landing by a handhold. A cage starts at 2.2 m."""
    top = y1 + 14
    if face in NS:
        p.box((x, y0, z), (x + w, top, z + 1), ladder(m), only=NS, solid=False)
    else:
        p.box((x, y0, z), (x + 1, top, z + w), ladder(m), only=EW, solid=False)
    if caged and y1 - y0 > 44:
        b, D = y0 + 36, 10
        if face == "south":
            fr, sd = ((x - 1, b, z + D), (x + w + 1, top, z + D + 1)), [((q, b, z), (q + 1, top, z + D)) for q in (x - 1, x + w)]
        elif face == "north":
            fr, sd = ((x - 1, b, z - D), (x + w + 1, top, z - D + 1)), [((q, b, z - D + 1), (q + 1, top, z + 1)) for q in (x - 1, x + w)]
        elif face == "east":
            fr, sd = ((x + D, b, z - 1), (x + D + 1, top, z + w + 1)), [((x, b, q), (x + D, top, q + 1)) for q in (z - 1, z + w)]
        else:
            fr, sd = ((x - D, b, z - 1), (x - D + 1, top, z + w + 1)), [((x - D + 1, b, q), (x + 1, top, q + 1)) for q in (z - 1, z + w)]
        p.box(*fr, cage(m), only=NS if face in NS else EW, solid=False)
        for s in sd:
            p.box(*s, cage(m), only=EW if face in NS else NS, solid=False)


def deckplate(p, lo, hi, m="galv", edge="charcoal"):
    """A grating walkway in a channel frame, two thick."""
    p.box(lo, hi, flat(edge, 0), up=grating(m), down=flat(edge, -2))


def bracket(p, lo, hi, axis, angle, pivot, m="charcoal", d=0):
    p.box(lo, hi, flat(m, d), rot=(axis, angle, pivot))


def handwheel(p, c, face="up", r=3, m="signal", d=0):
    """A valve handwheel, cut out: rim, spokes, open between."""
    k = "xyz".index({"up": "y", "south": "z", "north": "z", "east": "x", "west": "x"}[face])
    lo, hi = [q - r for q in c], [q + r for q in c]
    lo[k], hi[k] = c[k], c[k] + 1
    faces = {0: EW, 1: ("up",), 2: NS}[k]
    p.box(lo, hi, disc(m, d, rim=1, spokes=4, hub=1), only=faces, solid=False)


def valve(p, c, m="signal"):
    """Gate valve on a vertical stem over a pipe whose top is at c: bonnet, stem, wheel."""
    x, y, z = c
    p.box((x - 2, y, z - 2), (x + 2, y + 3, z + 2), flat("cast", 1))
    p.box((x, y + 3, z), (x + 1, y + 6, z + 1), flat("steel", 1), only=("south", "east"))
    handwheel(p, (x, y + 6, z), "up", 3, m)


def motor(p, lo, hi, axis="x", m="charcoal", d=0, box="up"):
    """Totally enclosed motor: finned frame, fan cowl at one end, terminal box."""
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    fin = finned(m, d, "h")
    end = flat(m, d) + rect(None, None, 3, 3, "steel", 2)
    kw = dict(east=end, west=flat(m, d - 1) + louvre(2, 2, 99, 99)) if axis == "x" else dict(south=end, north=flat(m, d - 1))
    if axis == "y":
        fin, kw = finned(m, d, "v"), dict(up=flat(m, d) + louvre(1, 1, 99, 99))
    p.box(lo, hi, fin, **{"up": finned(m, d, "h" if axis == "x" else "v"), **kw})
    if box == "up" and axis != "y":
        cx, cz = (x0 + x1) // 2, (z0 + z1) // 2
        p.box((cx - 2, y1, cz - 2), (cx + 2, y1 + 2, cz + 2), flat(m, d + 1))


def jbox(p, lo, hi, m="galv", d=0, lampm=None, **kw):
    """Junction box or isolator on a wall: lid screws, a gland, maybe a lamp."""
    face = flat(m, d) + px(1, 1, "steel", 2) + px(-2, 1, "steel", 2) + (lamp(None, 2, lampm) if lampm else NOTHING)
    p.box(lo, hi, flat(m, d), side=face, **kw)


def floodlight(p, x, y, z, face="south"):
    """A 40 cm flood on a stub bracket, looking down and out."""
    lit = flat("charcoal", 0) + emit(rect(1, 1, 5, 2, "lamp", 0))
    if face in NS:
        p.box((x, y, z), (x + 7, y + 4, z + 3), flat("charcoal", 0), **{face: lit})
    else:
        p.box((x, y, z), (x + 3, y + 4, z + 7), flat("charcoal", 0), **{face: lit})


def lug(p, x, y, z, along="x"):
    """Lifting eye: a cut plate, four texels long."""
    eye = flat("steel", -1) + Paint(lambda f: (f.set(0, 0, None), f.set(f.w - 1, 0, None), f.set(f.w // 2, 1, None), f.set(f.w // 2 - 1, 1, None)))
    if along == "x":
        p.box((x, y, z), (x + 4, y + 4, z + 1), eye, only=NS, solid=False)
    else:
        p.box((x, y, z), (x + 1, y + 4, z + 4), eye, only=EW, solid=False)


def tray(p, lo, hi, axis):
    """Cable tray seen from above: rungs under black cables."""
    def fn(f):
        W = f.h if axis == "x" else f.w
        for y in range(f.h):
            for x in range(f.w):
                a, b = (x, y) if axis == "x" else (y, x)
                f.set(x, y, T("galv", 0) if b in (0, W - 1) else T("rubber", 1 if b % 2 else -1) if b < W - 2 else T("galv", -2 if a % 6 else 0))
    p.box(lo, hi, flat("galv", -1), up=Paint(fn))

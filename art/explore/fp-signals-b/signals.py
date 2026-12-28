"""Two ground signals: cast wedges bolted to a steel sleeper end, no higher than
a block and a half. The plain one has a single wide lens and one round caged cap;
the chain signal is a longer, lower casting with three small lenses and a bar of
glass split by a rib.

The track is on the west and the train runs north, so its driver sees the south
face. Only the lit glass differs by shape code: 0 green, 1 amber, 2 red."""
import math
import painters
import shapes
from kit import Model
from kit.paint import Paint
from painters import NOTHING, T, add, bolts, box, door, fill, h01, shade, smudge, text

from shapes import sheet, vcyl

painters.PAINT.add("railred")                                    # it weathers like the other paints
ASPECTS = ("go", "amber", "red")
SEAT = 7                                                         # top of the flange
IRON = lambda d=.4: fill("char", d)                              # noqa: E731


def _norm(v):
    n = math.sqrt(sum(c * c for c in v))
    return tuple(c / n for c in v)


def facet(b, pts, paint, grow=.5, arris=.8):
    """One flat plate of a casting: any convex outline, its first edge along the
    bottom from left to right as seen from outside. Every arris but the bottom
    one is rubbed bright."""
    sub = lambda p, q: tuple(a - c for a, c in zip(p, q))        # noqa: E731
    dot = lambda p, q: sum(a * c for a, c in zip(p, q))          # noqa: E731
    crs = lambda a, c: (a[1] * c[2] - a[2] * c[1], a[2] * c[0] - a[0] * c[2], a[0] * c[1] - a[1] * c[0])     # noqa: E731
    t = _norm(sub(pts[1], pts[0]))
    n = _norm(crs(t, sub(pts[2], pts[1])))
    u = crs(n, t)
    loc = [(dot(sub(p, pts[0]), t), dot(sub(p, pts[0]), u)) for p in pts]
    a0, a1 = min(p[0] for p in loc), max(p[0] for p in loc)
    c0, c1 = min(p[1] for p in loc), max(p[1] for p in loc)
    w, h = max(1, math.ceil(a1 - a0 - .05)), max(1, math.ceil(c1 - c0 - .05))
    ma, mc = (a0 + a1) / 2, (c0 + c1) / 2
    C = tuple(pts[0][k] + t[k] * ma + u[k] * mc - n[k] * .5 for k in range(3))

    def cut(f):
        paint(f)
        for j in range(f.h):
            for i in range(f.w):
                p, near = (ma + i + .5 - f.w / 2, mc - (j + .5 - f.h / 2)), 9
                for k, (q, r) in enumerate(zip(loc, loc[1:] + loc[:1])):
                    e = r[0] - q[0], r[1] - q[1]
                    d = (e[0] * (p[1] - q[1]) - e[1] * (p[0] - q[0])) / math.hypot(*e)
                    if d < -grow:
                        f.set(i, j, None)
                        break
                    near = min(near, d if k else 9)
                else:
                    if near < .6:
                        add(f, i, j, arris * (.6 + .6 * h01(i, j, w)))
    return sheet(b, C, t, u, w, h, Paint(cut))


def base(b, x0, x1, z0, z1):
    """A pressed-steel sleeper end with its splayed skirts, the red flange
    bolted down on it, the cable to the track."""
    s = fill("char", -.1) + shade(0, 0, 64, 1, .5) + shade(0, -1, 64, 2, -.7)
    end = fill("char", -.5) + shade(0, 0, 64, 1, .5)
    top = fill("char", 0) + smudge(1, 7, 9, 6, -1, "rust") + shade(0, 0, 32, 1, .6) + shade(0, -1, 32, 1, .6)
    b.box((0, 4, 9), (32, 5, 23), None, up=top, solid=False).clean = True
    b.box((0, 0, 9), (32, 5, 23), None)                          # unseen solid
    for pts, q in (([(0, 0, 27), (32, 0, 27), (32, 5, 23), (0, 5, 23)], s), ([(32, 0, 5), (0, 0, 5), (0, 5, 9), (32, 5, 9)], s),
                   ([(32, 0, 27), (32, 0, 5), (32, 5, 9), (32, 5, 23)], end), ([(0, 0, 5), (0, 0, 27), (0, 5, 23), (0, 5, 9)], end)):
        facet(b, pts, q, .4, 0).clean = True
    red = fill("railred", .3) + shade(0, 1, 64, 1, -1)

    def studs(f):
        fill("railred", .3)(f)
        for i in (0, f.w // 2 - 1, f.w - 2):
            for j in (0, f.h - 1):
                f.set(i, j, T("steel", .4)), f.set(i + 1, j, T("railred", -1.4))
        for j in (f.h // 3, 2 * f.h // 3):
            for i in (0, f.w - 1):
                f.set(i, j, T("steel", .4)), f.set(i, j + 1, T("railred", -1.4))
    b.box((x0, 5, z0), (x1, SEAT, z1), red, up=Paint(studs)).clean = True
    b.box((0, 5, 15), (x0, 7, 17), fill("galv", -.8), up=fill("galv", -.4) + Paint(lambda f: [add(f, i, j, -1.2) for i in range(1, f.w, 3) for j in range(f.h)] and None), only=("up", "north", "south")).clean = True


def casting(b, x0, x1, top, z, zt, tag, draft=1, chamfer=2, drop=3, back=None):
    """A wedge as it left the mould: flanks with a little draft, a shoulder
    all round, a leaning front. Returns the front's lean and its hinge."""
    y0, y1 = SEAT, top - drop
    g = lambda y: z[1] - (z[1] - zt[1]) * (y - y0) / (top - y0)  # the front's z at a height      # noqa: E731
    a, c, d, e = x0 + draft, x1 - draft, x0 + draft + chamfer, x1 - draft - chamfer
    zb = z[0]
    dirt = shade(0, -1, 64, 1, -.9) + shade(0, -2, 64, 1, -.5)
    facet(b, [(x0, y0, z[1]), (x1, y0, z[1]), (c, y1, g(y1)), (e, top, zt[1]), (d, top, zt[1]), (a, y1, g(y1))], IRON(-.1), .8)
    facet(b, [(x1, y0, zb), (x0, y0, zb), (a, y1, zb), (c, y1, zb)], IRON() + (back or NOTHING) + dirt)
    facet(b, [(x1, y0, z[1]), (x1, y0, zb), (c, y1, zb), (c, y1, g(y1))], IRON(.5) + text(tag, -9, 1, d=-.9) + dirt, .3)
    facet(b, [(x0, y0, zb), (x0, y0, z[1]), (a, y1, g(y1)), (a, y1, zb)], IRON(.5) + text(tag, 2, 1, d=-.9) + dirt, .3)
    facet(b, [(c, y1, g(y1)), (c, y1, zb), (e, top, zt[0]), (e, top, zt[1])], IRON(.7))
    facet(b, [(a, y1, zb), (a, y1, g(y1)), (d, top, zt[1]), (d, top, zt[0])], IRON(.7))
    facet(b, [(c, y1, zb), (a, y1, zb), (d, top, zt[0]), (e, top, zt[0])], IRON(.7))
    b.box((d, top - 1, zt[0]), (e, top, zt[1]), None, up=IRON(.5), solid=False).facet = "lrtb"
    for y in range(y0, top - 1, 2):                              # unseen solid, so that neighbours are shaded by it
        b.box((x0 + 2, y, zb + 1), (x1 - 2, min(top - 1, y + 2), int(g(y + 2)) - 1), None)
    return math.degrees(math.atan2(z[1] - zt[1], top - y0)), (0, y0, z[1])


def handle(b, x0, x1, y, z):
    """A bent grab bar on the back."""
    def bow(f):
        for i in range(f.w):
            for j in range(f.h):
                f.set(i, j, T("steel", .2 if j == 0 else -.5) if j == 0 or i in (0, f.w - 1) else None)
    b.box((x0, y - 3, z), (x1, y, z + 1), Paint(bow), only=("north", "south"), solid=False).clean = True
    b.box((x0, y - 1, z), (x1, y, z + 2), None, up=fill("steel", .4), solid=False).clean = True


# ---- glass -------------------------------------------------------------------------
WIDE = (".333444444333.", "34454455445443", "34556666665543", "35566666666553", "34556666665543", "34454455445443", ".233333333332.")
SMALL = (".3443.", "345543", "456654", "456654", "345543", ".2332.")


def panes(a, xs, lens, y=1):
    """The back of the frame's recess, lit dimly by the lens it holds. A lens is
    drawn tone by tone: fluted glass, white-hot in the middle, deep at the rim."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("lamp" + a, 0, 1))
        for x in xs:
            for j, row in enumerate(lens):
                for i, c in enumerate(row):
                    if c != ".":
                        f.set(x + i, y + j, ("lamp" + a, int(c), 1))
    return Paint(fn)


def frame_box(b, x0, x1, y0, y1, z, wins, m="graphite", d=1.2):
    """A cast lens frame bolted on proud: wins are (x, y, w, h) openings."""
    def ring(f):
        fill(m, d)(f)
        for i, j in ((0, 0), (f.w - 1, 0), (0, f.h - 1), (f.w - 1, f.h - 1)):
            f.set(i, j, T("steel", 0))
        for i in range(1, f.w - 1):
            add(f, i, 0, .8)
        for x, y, w, h in wins:
            f.rect(x, y, w, h, None)
            for i in range(x, x + w):
                add(f, i, y + h, .9)
    b.box((x0, y0, z), (x1, y1, z + 2), fill(m, .6), south=Paint(ring), up=fill("char", 1), only=("south", "up", "east", "west"), solid=False).facet = "lrtb"
    for x, face in ((x0, "east"), (x1 - 1, "west")):              # the recess's own cheeks, seen from the side
        b.box((x, y0, z + 1), (x + 1, y1, z + 2), fill(m, 0), only=(face,), solid=False).raw = True


def prism(p, c, r, y0, y1, side, crown):
    """An eight-sided drum whose top has true edges, not stepped ones: four
    strips of one tone, turned to meet its sides."""
    h = shapes._facets(r, 8)[0]
    if side:
        vcyl(p, c, r, y0, y1, side, n=8)
    for a in (0, 45):
        for u, v in ((h, r), (r, h)):
            p.box((c[0] - u, y1 - 1, c[1] - v), (c[0] + u, y1, c[1] + v), None, up=crown, solid=False, rot=("y", a, (c[0], y0, c[1]))).raw = True


def signal():
    m = Model("rail-signal", (1, 1), "aspect", res=32, contact=0)
    b, cx, cz, top = m.part("body"), 20, 13, 17
    base(b, 8, 32, 4, 28)
    lean, piv = casting(b, 10, 30, top, (5, 27), (7, 20), "S7", back=door(3, 0, 14, 7, d=.2))
    with b.rotated("x", -lean, piv):
        frame_box(b, cx - 8, cx + 8, SEAT + 1, SEAT + 12, 27, [(1, 2, 14, 7)])
    # the guard: four cast posts and a ring round the glass, so the light is whole from above
    cage = Paint(lambda f: [f.set(i, j, T("char", 1 if j == 0 else .2) if j < 2 or i % 12 in (0, 11) else None) for j in range(f.h) for i in range(f.w)] and None)
    prism(b, (cx, cz), 7, top - 1, top + 5, cage, fill("char", 1.1))
    for k, a in enumerate(ASPECTS):
        p = m.part("lamp@%d" % k, shapes=[k])
        with p.rotated("x", -lean, piv):
            p.box((cx - 8, SEAT + 2, 27), (cx + 8, SEAT + 11, 28), None, south=panes(a, [1], WIDE), solid=False)
        drum = Paint(lambda f, a=a: [f.set(i, j, ("lamp" + a, (4, 3, 4, 5, 4, 3)[min(j, 5)] - (i % 4 == 0), 1)) for j in range(f.h) for i in range(f.w)] and None)
        prism(p, (cx, cz), 5, top, top + 6, drum, Paint(lambda f, a=a: f.rect(0, 0, f.w, f.h, ("lamp" + a, 4, 1))))

        def crown(f, a=a):
            for j in range(f.h):
                for i in range(f.w):
                    d = math.hypot(i + .5 - f.w / 2, j + .5 - f.h / 2)
                    f.set(i, j, ("lamp" + a, 6 if d < 1.9 else 5 if d < 2.9 else 4) + (1,) if d < 4.2 else None)
        p.box((cx - 4, top + 6, cz - 4), (cx + 4, top + 7, cz + 4), None, up=Paint(crown), solid=False).facet = "lrtb"
    handle(b, cx - 5, cx + 5, 13, 3)
    return m


def chain():
    m = Model("rail-chain-signal", (1, 1), "aspect", res=32, contact=0)
    b, cx, top = m.part("body"), 17, 15
    base(b, 2, 32, 4, 28)
    lean, piv = casting(b, 4, 30, top, (6, 27), (8, 19), "C7", chamfer=1, drop=2, back=door(2, 0, 7, 5, d=.2, handle=False) + door(-2, 0, 7, 5, d=.2, handle=False))
    with b.rotated("x", -lean, piv):
        frame_box(b, cx - 12, cx + 12, SEAT + 1, SEAT + 10, 27, [(1 + 8 * i, 1, 6, 6) for i in range(3)])
    # the guard: a waist rail on four posts, and a rib that parts the glass in two
    x0, x1, z0, z1, hi = 6, 28, 8, 18, top + 3
    posts = Paint(lambda f: [f.set(i, j, T("char", 1 if j == 0 else .2) if j == 0 or min(i, f.w - 1 - i) == 0 else None) for j in range(f.h) for i in range(f.w)] and None)
    rim = Paint(lambda f: [f.set(i, j, T("char", 1.1) if min(i, j, f.w - 1 - i, f.h - 1 - j) == 0 else None) for j in range(f.h) for i in range(f.w)] and None)
    b.box((x0, top, z0), (x1, hi, z1), posts, up=rim, only=("up", "north", "south", "east", "west"), solid=False).facet = "lrtb"
    b.box((cx - 1, top, z0 - 1), (cx + 1, hi + 2, z1 + 1), IRON(.7), solid=False, only=("up", "north", "south", "east", "west"))
    for k, a in enumerate(ASPECTS):
        p = m.part("lamp@%d" % k, shapes=[k])
        with p.rotated("x", -lean, piv):
            p.box((cx - 12, SEAT + 2, 27), (cx + 12, SEAT + 10, 28), None, south=panes(a, [1, 9, 17], SMALL), solid=False)
        side = Paint(lambda f, a=a: [f.set(i, j, ("lamp" + a, (4, 3, 5, 4)[min(j, 3)] - (i % 3 == 0), 1)) for j in range(f.h) for i in range(f.w)] and None)

        def crown(f, a=a):
            bar_ = ("444444444", "454454454", "455555554", "456666654", "456666654", "455555554", "454454454", "434434434")
            for j in range(f.h):
                for i in range(f.w):
                    x = i if i < 9 else f.w - 1 - i
                    f.set(i, j, ("lamp" + a, int(bar_[j][x]) if x < 9 else 3, 1))
        p.box((x0 + 1, top, z0 + 1), (x1 - 1, hi + 1, z1 - 1), side, up=Paint(crown), only=("up", "north", "south", "east", "west"), solid=False)
    handle(b, cx - 5, cx + 5, 12, 4)
    return m


def models():
    return [signal(), chain()]

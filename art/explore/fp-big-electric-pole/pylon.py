"""Big electric pole: a four-way bolted lattice pylon on ballast weights.

Every lattice face is one cut-out sheet. Two sheets meet at each corner, so the
drawn leg on their edges makes the real thing: an angle iron."""
import math
from kit import Model
from kit.paint import Paint
from painters import T, bolts, box, fill, pocket, porcelain, shade, text
from shapes import sheet

C = 32                                                            # the tower's centre, both ways


def line(f, x0, y0, x1, y1, m, d, w=2):
    """A flat bar drawn with an even width across its run."""
    n = max(1, round(max(abs(x1 - x0), abs(y1 - y0)) * 2))
    flat = abs(x1 - x0) > abs(y1 - y0)
    for k in range(n + 1):
        x, y = x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n
        for i in range(w):
            X, Y = (round(x), round(y - w / 2) + i) if flat else (round(x - w / 2) + i, round(y))
            if 0 <= X < f.w and 0 <= Y < f.h:
                f.set(X, Y, T(m, d + (.5 if i == 0 else -.3)))


def lattice(half, nodes, m="kiosk", leg=3, d=.8, inner=False, marks=None, splice=(True, True)):
    """One tower face. `half(y)` is the half width at row y; X bracing between `nodes`."""
    def fn(f):
        c, g = f.w / 2, -.9 if inner else 0
        edge = lambda y: (c - half(y), c + half(y) - 1)           # noqa: E731
        for a, b in zip(nodes, nodes[1:]):
            (l0, r0), (l1, r1) = edge(a), edge(b)
            line(f, l0 + 2, a, r1 - 2, b, "galv", -1.1 + g), line(f, r0 - 2, a, l1 + 2, b, "galv", -.4 + g)
        for y in nodes[1:-1]:
            l, r = edge(y)
            line(f, l, y, r, y, m, d - .3 + g)
        for y in range(f.h):
            l, r = edge(y)
            for i in range(leg):
                for x in (round(l) + i, round(r) - i):
                    if 0 <= x < f.w:
                        f.set(x, y, T(m, d + g + (.7 if i == 0 else 0 if i < leg - 1 else -.8)))
        for y in nodes[1:-1]:                                     # gussets, two bolts each
            l, r = edge(y)
            for x, s in ((round(l), 1), (round(r), -1)):
                for j in range(-3, 4):
                    for i in range(6 - abs(j)):
                        f.set(x + s * i, min(f.h - 1, max(0, y + j)), T(m, d + g - .1))
                f.set(x + s * 2, y - 1, T("steel", .8 + g)), f.set(x + s * 2, y + 1, T("steel", .8 + g))
        for on, ys in zip(splice, (range(0, 5), range(f.h - 5, f.h))):     # splice plates where sections bolt together
            for y in ys if on else ():
                l, r = edge(y)
                for x in range(max(0, round(l)), min(f.w, round(r) + 1)):
                    if min(x - l, r - x) < 6 or ys[1] <= y <= ys[3]:
                        f.set(x, y, T("char", .5 + g + (.8 if y == ys[1] else 0)))
                        if y == ys[2] and round(min(x - l, r - x)) % 3 == 1:
                            f.set(x, y, T("steel", 1 + g))
        if marks and not inner:
            marks(f)
        elif marks:
            (f.rect(round(c) - 8, MARK, 16, 8, T("galv", -1.8)), f.rect(round(c) - 4, MARK + 9, 8, 9, T("galv", -1.8)))
    return Paint(fn)


MARK = 35


def marks(f):
    """Number plate over a danger plate, bolted across the bracing at reading height."""
    x, y = round(f.w / 2) - 8, MARK
    f.rect(x, y, 16, 8, T("stencil", .2)), f.rect(x, y + 7, 16, 1, T("stencil", -1))
    text("P27", x + 3, y + 1, "ink", .3)(f)
    x, y = x + 4, y + 9
    f.rect(x, y, 8, 9, T("safety", .3)), f.rect(x, y + 8, 8, 1, T("safety", -1))
    for i, j in ((5, 1), (4, 2), (3, 3), (2, 4), (3, 4), (4, 4), (5, 4), (4, 5), (3, 6), (2, 7)):         # a flash
        f.set(x + i, y + j, T("ink", 0))


def section(b, y0, y1, h0, h1, n, **kw):
    """Four leaning faces from half width h0 to h1, with n panels getting shorter upward."""
    lean = h0 - h1
    L = math.hypot(y1 - y0, lean)
    H = round(L)
    half = lambda y: h1 + (h0 - h1) * (y + .5) / H               # noqa: E731
    q = [(1.18 ** k if lean else 1) for k in range(n)]
    nodes, s = [0], 0
    for v in q:
        s += v
        nodes.append(round((H - 1) * s / sum(q)))
    for k in range(4):
        a = math.pi / 2 * k
        e, t = (round(math.sin(a)), 0, round(math.cos(a))), (round(math.cos(a)), 0, -round(math.sin(a)))
        u = tuple((-e[j] * lean + (y1 - y0 if j == 1 else 0)) / L for j in range(3))
        r = (h0 + h1) / 2 - .5
        mid = [(C, (y0 + y1) / 2, C)[j] + e[j] * r for j in range(3)]
        sheet(b, mid, t, u, 2 * h0, H, lattice(half, nodes, **kw), lattice(half, nodes, inner=True, **kw))


def arm(b, k, y, reach, root, w, rise):
    """A tapered cantilever: two webs closing to a tip, and a braced floor. A string hangs from it."""
    a = math.pi / 2 * k
    e, s = (round(math.sin(a)), 0, round(math.cos(a))), (round(math.cos(a)), 0, -round(math.sin(a)))
    L = reach - root

    def web(flip, dim=0):
        def fn(f):
            pts = [(x if not flip else f.w - 1 - x) for x in range(f.w)]
            top = lambda i: (f.h - 4) * i / (f.w - 1)            # noqa: E731
            n = 3
            for j in range(n):
                i0, i1 = j * (f.w - 1) / n, (j + 1) * (f.w - 1) / n
                p, q = (i0, f.h - 1), (i1, top(i1))
                line(f, pts[int(p[0])], p[1], pts[int(q[0])], q[1], "galv", -1 + dim, 2)
            for i in range(f.w):
                Y = round(top(i))
                f.set(pts[i], Y, T("galv", .7 + dim)), f.set(pts[i], Y + 1, T("galv", -.4 + dim))
                f.set(pts[i], f.h - 2, T("galv", .3 + dim)), f.set(pts[i], f.h - 1, T("galv", -.8 + dim))
        return Paint(fn)
    ww = round(math.hypot(L, w - 2))
    for sg in (1, -1):
        d = [e[j] * L - s[j] * sg * (w - 2) for j in range(3)]
        n = math.hypot(*d)
        t = tuple(v / n for v in d)
        mid = [(C, y + rise / 2, C)[j] + e[j] * (root + reach) / 2 + s[j] * sg * (w + 2) / 2 for j in range(3)]
        sheet(b, mid, t, (0, 1, 0), ww, rise, web(False, 0 if sg > 0 else -.6), web(True, -.6 if sg > 0 else 0))

    def floor(dim):
        def fn(f):
            hw = lambda j: 2 + (w - 2) * (j + .5) / f.h          # noqa: E731  tip at the top row
            c, n = f.w / 2, 3
            for i in range(n):
                y0, y1 = i * (f.h - 1) / n, (i + 1) * (f.h - 1) / n
                g = 1 if i % 2 else -1
                line(f, c + g * (hw(y0) - 1), y0, c - g * (hw(y1) - 1), y1, "galv", -1.2 + dim, 2)
            for j in range(f.h):
                l, r = round(c - hw(j)), round(c + hw(j)) - 1
                for x, v in ((l, .4), (l + 1, -.2), (r - 1, -.2), (r, .4)):
                    f.set(x, j, T("galv", v + dim))
            f.rect(round(c) - 2, 0, 4, 5, T("char", .5 + dim))
        return Paint(fn)
    mid = [(C, y + .5, C)[j] + e[j] * (root + reach) / 2 for j in range(3)]
    sheet(b, mid, s, tuple(e), 2 * w, L, floor(-.8), floor(.2))   # t x u faces down


def tip(b, k, y, reach):
    """End plate that closes an arm; only its outer side is ever seen."""
    e = round(math.sin(math.pi / 2 * k)), round(math.cos(math.pi / 2 * k))
    x, z = C + e[0] * reach, C + e[1] * reach
    b.box((x - 2, y, z - 2), (x + 2, y + 4, z + 2), fill("galv", .2) + box(1, 1, 2, 2, "char", -.6), solid=False,
          only=({(0, 1): "south", (1, 0): "east", (0, -1): "north", (-1, 0): "west"}[e],))


def string(b, x, z, y, n):
    """Suspension string: porcelain discs, a copper clamp below. Same ware as the small pole's."""
    def discs(f):
        for j in range(f.h):
            for i in range(f.w):
                k = (j - 2) % 3
                f.set(i, j, T("porcelain", (1.2, .2, -1.9)[k] + (.7 if i == 1 and k < 2 else 0)))
            if j < 2 or (j - 2) % 3 == 2:
                f.set(0, j, None), f.set(f.w - 1, j, None)
    p = Paint(discs) + box(1, 0, 2, 2, "steel", .2) + box(0, -3, 4, 3, "copper", .2)
    b.box((x - 2, y - n, z - 2), (x + 2, y, z + 2), p, up=None, down=fill("copper", -.6), only=("north", "south", "east", "west", "down"))


def guard(b, y, r, half):
    """Anti-climb guard: strands of barbed wire on brackets, flat round the tower."""
    def fn(f):
        c = f.w / 2 - .5
        for j in range(f.h):
            for i in range(f.w):
                e = max(abs(i - c), abs(j - c))
                q = round(c - e)
                if e < half:
                    continue
                if abs(abs(i - c) - abs(j - c)) < 1:
                    f.set(i, j, T("char", .8))
                elif q in (1, 4) or q in (0, 2, 3, 5) and (i + j * 3) % 7 == q % 2 * 3:
                    f.set(i, j, T("steel", -.2 if q in (1, 4) else .6))
    b.box((C - r, y, C - r), (C + r, y + 1, C + r), None, up=Paint(fn), down=Paint(fn), solid=False).facet = "lrtb"


def pole():
    m = Model("big-electric-pole", (2, 2), "none", overhang=True, res=32, contact=0)
    m.attach = {"wire": [32, 233, 32]}
    b = m.part("body")
    # ballast frame: a pad and an iron weight under each leg, channels between
    w = fill("char", .2) + bolts(y=1, pitch=4) + pocket(10, y=2, w=12, h=3, c="kiosk")
    for x in (0, 48):
        for z in (0, 48):
            b.box((x, 0, z), (x + 16, 3, z + 16), fill("char", -.3), up=fill("char", .3))
            b.box((x + 1, 3, z + 1), (x + 15, 12, z + 15), fill("iron", .2) + text("2T", 4, 3) + shade(0, 0, 14, 1, .8),
                  up=fill("iron", .5) + box(4, 4, 6, 6, "char", .6) + bolts(y=2, pitch=8, start=2) + bolts(y=-3, pitch=8, start=2))
    for q in (4, 54):
        b.box((16, 3, q), (48, 9, q + 6), w, up=fill("char", .5) + bolts(y=2, pitch=6), only=("up", "north", "south"))
        b.box((q, 3, 16), (q + 6, 9, 48), w, up=fill("char", .5) + bolts(x=2, pitch=6), only=("up", "east", "west"))
    section(b, 11, 88, 27, 15, 3, marks=marks, splice=(True, False))
    section(b, 88, 152, 15, 7, 3, splice=(True, True))
    section(b, 152, 210, 7, 7, 3, splice=(True, False))
    section(b, 210, 220, 7, 3, 1, splice=(False, False))
    guard(b, 74, 24, 18)
    for k in range(4):
        e = round(math.sin(math.pi / 2 * k)), round(math.cos(math.pi / 2 * k))
        for y, reach, rise in ((146, 46, 16), (196, 32, 13)):
            arm(b, k, y, reach, 7, 8, rise), tip(b, k, y, reach - 1), string(b, C + e[0] * (reach - 3), C + e[1] * (reach - 3), y, 22)
    b.box((28, 218, 28), (36, 221, 36), fill("char", .6) + bolts(y=1, pitch=3), only=("up", "north", "south", "east", "west"))
    b.box((30, 221, 30), (34, 235, 34), porcelain() + box(0, 0, 4, 3, "copper", .3), up=fill("copper", .4))
    return m


def models():
    return [pole()]

"""Poles, the substation, and the masts that catch lightning."""
import math
from kit import anim, Model
from kit.paint import Paint
from painters import (
    add, bars, bolts, box, brushed, chequer, door, fill, frame, grate, h01, hseam, light, planks, plate, pocket, porcelain, run, shade, T, text,
    timber, vseam)
from shapes import annulus, bar, cone, hcyl, lamp, lug, sheet, skid, vcyl


# ==== small-electric-pole ==== from fp-small-electric-pole/pole.py
# Small electric pole: Field Plant's own, with its crossarm braces made to meet the pole and the arm.


def brace(b, s):
    """A one-pixel flat bar, s = -1 west, 1 east. The arm is bolted to the pole's south
    face, so the bar leans south as it rises: its foot is sunk in the pole and its head
    in the arm, and neither end needs a cap."""
    x = 16 + s
    foot = x + s / 2, 71, 16.5
    dx, dy, dz = 8.4 * s, 14.4, 4                   # to the middle of the arm's underside, and in
    n = math.sqrt(dx * dx + dy * dy + dz * dz)
    b.box((min(x, x + s), 71, 16), (max(x, x + s), 71 + round(n), 17), fill("galv", -.8), only=("north", "south", "east", "west"),
          rot=((dz, 0, -dx), math.degrees(math.acos(dy / n)), foot))


def pole():
    m = Model("small-electric-pole", (1, 1), "none", res=32, contact=0)
    m.attach = {"wire": [16, 102, 16]}
    b = m.part("body")
    b.box((2, 0, 13), (30, 3, 19), planks(-.8)), b.box((13, 0, 2), (19, 3, 30), planks(-.8))      # two sleepers crossed: it stands on them
    vcyl(b, (16, 16), 3, 3, 98, timber() + box(0, 82, 16, 13, "char", .3) + bolts(y=84, pitch=3) + bolts(y=92, pitch=3) + box(0, 30, 16, 2, "galv", -.5) + shade(0, 84, 16, 11, -1) + box(6, 50, 4, 5, "steel", -.4) + bars(1, 7, 57, 2, 4), fill("timber", -.5), n=8)
    b.box((3, 84, 19), (29, 88, 22), timber("h") + bolts(y=1, pitch=22, start=2), up=fill("timber", .6))
    for s in (-1, 1):
        brace(b, s)
    for x in (4, 25):
        b.box((x, 88, 19), (x + 3, 96, 22), porcelain(), up=fill("copper", 0))
    b.box((14, 98, 14), (18, 105, 18), porcelain(), up=fill("copper", 0))
    return m


# ==== medium-electric-pole ==== from fp-medium-electric-pole/steelpole.py
# Medium electric pole: a rolled-steel-joist pole with two crossed steel arms
# (line arm over buck arm), gusseted to a base plate on one iron ballast block.

SIDES = ("north", "south", "east", "west")
FOOT, TOP = 11, 142                                               # where the joist starts and stops
LOW, HIGH = 118, 134                                              # undersides of the buck arm and the line arm


def splice(f):
    """Fishplate where the two lengths of joist bolt together."""
    f.rect(0, 57, 6, 13, T("galv", -.2)), f.rect(0, 57, 6, 1, T("galv", .7)), f.rect(0, 69, 6, 1, T("galv", -1.4))
    for y in (59, 62, 65, 67):
        for x in (1, 4):
            f.set(x, y, T("steel", 1.6)), f.set(x, y + 1, T("char", .2))


def flash(y):
    """Danger plate, the joist's full width."""
    def fn(f):
        f.rect(0, y, 6, 10, T("safety", .4)), f.rect(0, y + 9, 6, 1, T("safety", -1))
        for j, r in enumerate(("....#.", "...#..", "..#...", ".####.", "...#..", "..#...", ".#....")):
            for i, c in enumerate(r):
                if c == "#":
                    f.set(i, y + 1 + j, T("ink", 0))
    return Paint(fn)


def gusset(left):
    """A plate standing on the foot, cut to an even slope of two in one."""
    def fn(f):
        for y in range(f.h):
            n = min(f.w, 1 + y // 2)
            for i in range(n):
                f.set(f.w - 1 - i if left else i, y, T("kiosk", 2.4 if i == n - 1 else 1.1))
    return Paint(fn)


def brace_medium(b, axis, s, y):
    """A flat steel strap from the joist's side out to the arm above it."""
    r0, r1, h = (2, 11, 12) if axis == "x" else (3, 11, 12)
    L = math.hypot(r1 - r0, h)
    u, t = (s * (r1 - r0) / L, h / L), (h / L, -s * (r1 - r0) / L)
    put = (lambda a, v: (a, v, 0)) if axis == "x" else (lambda a, v: (0, v, a))
    c = put(s * (r0 + r1) / 2, y - h / 2 + .5)
    p = fill("galv", -.3)
    sheet(b, (16 + c[0], c[1], 16 + c[2]), put(*t), put(*u), 2, round(L) + 1, p, p)


def steps(f):
    """Step bolts, out to alternate sides; the lowest above a man's reach."""
    for k, y in enumerate(range(3, f.h - 1, 7)):
        for x in range(5) if k % 2 else range(f.w - 5, f.w):
            f.set(x, y, T("steel", .4))
        f.set(0 if k % 2 else f.w - 1, y - 1, T("steel", .9))


def eye(f):
    """Lifting eye: a bent bar."""
    for y in range(f.h):
        for x in range(f.w):
            if (y == 0 and 0 < x < f.w - 1) or (y and x in (0, f.w - 1)):
                f.set(x, y, T("galv", .5))


def pole_medium():
    m = Model("medium-electric-pole", (1, 1), "none", res=32, contact=0)
    m.attach = {"wire": [16, 151, 16]}
    b = m.part("body")
    # one ballast block, with the base plate bolted on it
    iron = fill("iron", .3) + shade(0, 0, 22, 1, .8)
    mark = iron + text("1T", 8, 1, "stencil", .9)
    b.box((5, 0, 5), (27, FOOT, 27), iron, north=mark, south=mark,
          up=fill("iron", .5) + box(3, 3, 16, 16, "char", .9) + shade(3, 19, 16, 1, -1.2) + bolts(y=4, pitch=11, start=5) + bolts(y=16, pitch=11, start=5))
    for z in (6, 25):
        b.box((13, FOOT, z), (19, FOOT + 4, z + 1), None, north=Paint(eye), south=Paint(eye), solid=False)
    for s in (0, 1):                                              # s = 1: east and south of the joist
        x, z = (19, 20) if s else (6, 7)
        b.box((x, FOOT, 15), (x + 7, FOOT + 14, 16), None, south=gusset(not s), north=gusset(s), solid=False)
        b.box((15, FOOT, z), (16, FOOT + 14, z + 5), None, west=gusset(not s), east=gusset(s), solid=False)
    # the joist: two flanges and a web
    paint = fill("kiosk", .5)
    flange = paint + Paint(splice) + flash(74) + bars(2, 1, 88, 1, 6, 2) + run(2, 70, 4)
    for z, out, inn in ((12, "north", "south"), (18, "south", "north")):
        b.box((13, FOOT, z), (19, TOP, z + 2), paint, only=SIDES, **{out: flange, inn: fill("kiosk", -.6)})
    b.box((15, FOOT, 14), (17, TOP, 18), fill("kiosk", -.9), only=("east", "west"))
    b.box((10, 46, 15), (22, 116, 16), None, north=Paint(steps), south=Paint(steps), solid=False)
    # arms, each braced both ways
    arm, up = fill("galv", .2) + shade(0, 1, 28, 2, -.8), fill("galv", .7)
    b.box((2, HIGH, 14), (30, HIGH + 4, 18), arm, up=up)
    b.box((14, LOW, 2), (18, LOW + 4, 30), arm, up=up)
    for s in (-1, 1):
        brace_medium(b, "x", s, HIGH), brace_medium(b, "z", s, LOW)
    # insulators: four pins and the head
    cap = fill("copper", 0)
    for x, y, z in ((2, HIGH + 4, 14), (26, HIGH + 4, 14), (14, LOW + 4, 2), (14, LOW + 4, 26)):
        b.box((x, y, z), (x + 4, y + 9, z + 4), porcelain(), up=cap, only=("up", *SIDES))
    b.box((12, TOP, 11), (20, TOP + 2, 21), fill("char", .6), up=fill("char", .9))
    b.box((14, TOP + 2, 14), (18, TOP + 12, 18), porcelain(), up=cap, only=("up", *SIDES))
    return m


# ==== big-electric-pole ==== from fp-big-electric-pole/pylon.py
# Big electric pole: a four-way bolted lattice pylon on ballast weights.
#
# Every lattice face is one cut-out sheet. Two sheets meet at each corner, so the
# drawn leg on their edges makes the real thing: an angle iron.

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


def pole_big():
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


# ==== substation ==== from bw-field/utility.py
# Substation: one square transformer, every wire over its middle.


def substation():
    m = Model("substation", (2, 2), "none", res=32, contact=0)
    m.attach = {"wire": [32, 100, 28]}
    b = m.part("body")
    skid(b, (1, 3), (63, 61), 0, 4, "char", up=fill("char", .2) + chequer() + frame("kiosk", .2, 3), ns=pocket(10, -21, y=1, h=2, c="kiosk"), ew=pocket(10, -21, y=1, h=2, c="kiosk"))
    for x in (15, 47):
        lug(b, x, 46, 18, "x", "kiosk", 1.6), lug(b, x, 46, 45, "x", "kiosk", 1.6)
    k = fill("kiosk", .1)
    s = k + hseam(4) + vseam(18) + run(9, 5, 18) + run(27, 5, 14)
    b.box((14, 6, 18), (50, 44, 46), s, north=s + text("40 MVA", 7, 16), south=s + plate(5, 9) + box(24, 9, 5, 5, "safety", 1) + box(26, 10, 1, 3, "ink") + bars(1, -5, 20, 3, 8)), b.box((12, 4, 16), (52, 7, 48), fill("char", 0))
    b.box((12, 43, 16), (52, 46, 48), k + bolts(y=1, pitch=4), up=fill("kiosk", .3) + bolts(y=1, pitch=4))
    for z in range(19, 46, 5):                                   # radiator panels
        for x0, x1 in ((3, 14), (50, 61)):
            b.box((x0, 9, z), (x1, 40, z + 2), fill("kiosk", -.1) + shade(0, 0, 12, 2, .6))
    for x in (4, 50):
        b.box((x, 36, 18), (x + 10, 39, 47), fill("kiosk", .2))
    hcyl(b, "x", (57, 20), 5, 14, 46, lambda a: ("kiosk", -1.2 if a in (6, 25) else .2), (k, k + box(3, 3, 4, 4, "glass", 1)), n=8)
    b.box((20, 46, 17), (23, 53, 23), fill("char", 0)), b.box((38, 46, 17), (41, 53, 23), fill("char", 0))
    for x in (19, 32, 45):
        b.box((x - 2, 46, 36), (x + 2, 62, 40), porcelain(), up=fill("copper", .2))
        b.box((x - 2, 91, 26), (x + 2, 99, 30), porcelain(), up=fill("copper", .2))
        b.box((x, 62, 37), (x + 1, 87, 38), fill("copper", -.8))
    b.box((30, 46, 26), (34, 87, 30), fill("galv", -.6) + bolts(x=1, pitch=8))
    b.box((14, 87, 26), (50, 91, 30), fill("galv", -.4) + bolts(y=1, pitch=6))
    cab = fill("kiosk", .4)
    b.box((24, 4, 48), (40, 28, 56), cab, south=cab + door(1, 2, 14, 20) + light(4, 5, 2, 1, "go", 0), up=fill("kiosk", .4))
    lamp(b, (30, 85, 30), (34, 87, 33))
    return m


# ==== lightning-rod, lightning-collector ==== from fp-lightning/storm.py
# Lightning rod and lightning collector: one idea in two eras. A steel needle that
# stands on porcelain, not on the ground, so a strike has one way down: through the
# machine that keeps it.
#
# Rod: a tubular lightning mast on a station surge arrester, the arrester's grading
# ring hung round its head. Collector: an insulated mast on four raking porcelain
# posts, with a braced crown of needles, and under its deck the sphere gap of a
# high-voltage test hall: a strike jumps from ball to ball into four impulse capacitors.

T8 = math.tan(math.pi / 8)


# ---- porcelain and rings -----------------------------------------------------------
def stem(pitch, first, foot=0):
    """The post between its sheds: a shadow under each, a lit glaze above the next.
    `foot` rows at the bottom are its cast fitting."""
    def fn(f):
        for y in range(f.h):
            k = (y - first) % pitch
            for x in range(f.w):
                f.set(x, y, T("porcelain", (-1.9 if k == 0 else -1.2 if k == 1 else .5 if k == pitch - 1 else 0) + (.7 if x == f.w // 3 else 0)))
        if foot:
            f.rect(0, f.h - foot, f.w, foot, T("galv", 0)), f.rect(0, f.h - foot, f.w, 1, T("galv", 1))
    return Paint(fn)


def shed(up, cut=1):
    """A porcelain skirt from above, wet and rounded; from below, dark. A square with its corners off."""
    def fn(f):
        n = f.w - 1
        for y in range(f.h):
            for x in range(f.w):
                a, b = min(x, n - x), min(y, n - y)
                e = min(a, b, (a + b - cut) / 1.4)
                f.set(x, y, None if a + b < cut else T("porcelain", (1.4 if e < 1 else .5 if e < 2 else -.5) if up else (-1.0 if e < 1 else -2)))
    return Paint(fn)


def sheds(b, c, r, ys, low=0):
    """Skirts at heights `ys`; nobody sees under those below `low`."""
    for y in ys:
        b.box((c[0] - r, y, c[1] - r), (c[0] + r, y + 1, c[1] + r), None, up=shed(True), down=shed(False) if y >= low else None, solid=False).facet = "lrtb"


def ring(b, c, r, wide, y, h, m="galv", d=.4, inside=True):
    """A tubular grading ring: eight straight lengths, mitred and welded, rounded by their paint."""
    n = round(r * T8 + .3)

    def top(flip, along):
        def fn(f):
            for j in range(f.h):
                for i in range(f.w):
                    s, e = (i, j) if along == "x" else (j, i)
                    e = e if flip else wide - 1 - e
                    f.set(i, j, None if abs(s + .5 - n) > (r - e - .5) * T8 + .6 else T(m, d + (.3 if e == 0 else 1 if e < wide - 1 else -.5)))
        return Paint(fn)
    out = Paint(lambda f: [f.set(i, j, T(m, d + (.6, 0, -.7, -1.3)[min(3, j * 4 // f.h)])) for j in range(f.h) for i in range(f.w)] and None)
    inn = fill(m, d - 1.2)
    x, z = c
    for a in (0, 45):
        rot = ("y", a, (x, y, z))
        for s, lo, hi in (("south", (x - n, y, z + r - wide), (x + n, y + h, z + r)), ("north", (x - n, y, z - r), (x + n, y + h, z - r + wide)),
                          ("east", (x + r - wide, y, z - n), (x + r, y + h, z + n)), ("west", (x - r, y, z - n), (x - r + wide, y + h, z + n))):
            back = {"south": "north", "north": "south", "east": "west", "west": "east"}[s]
            q = b.box(lo, hi, None, solid=False, rot=rot, up=top(s in ("north", "west"), "x" if s in ("north", "south") else "z"), **{s: out, back: inn if inside else None})
            q.facet = "lrtb"
    annulus(b, c, r, r - wide, y + 1, down=fill(m, d - 1.7), n=8)              # up inside the walls, which hide its stepped edge


def flash_lightning(x, y):
    """Danger plate, 7 by 8."""
    def fn(f):
        X, Y = x if x >= 0 else f.w + x, y
        f.rect(X, Y, 7, 8, T("safety", -.2)), f.rect(X, Y + 7, 7, 1, T("safety", -1.6))
        for j, r in enumerate(("...#.", "..#..", ".###.", "...#.", "..#..", ".#...")):
            for i, c in enumerate(r):
                if c == "#":
                    f.set(X + 1 + i, Y + 1 + j, T("ink"))
    return Paint(fn)


def needle(m, tip, tip_d=.4):
    """A drawn rod with a copper point let into its end."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("copper", tip_d + (.6 if x == 0 else -.6)) if y < tip else T("steel", -1.6) if y < tip + 1 else T(m, .5 if x == 0 else -.6))
    return Paint(fn)


# ---- the rod -----------------------------------------------------------------------
def rod():
    m = Model("lightning-rod", (1, 1), "none", res=32, contact=0, pose={"progress": .8})
    b, c = m.part("body"), (16, 16)
    # a ballast frame with fork slots, and the box that takes the charge
    foot = fill("char", .3) + shade(0, 0, 28, 1, .8) + pocket(4, 17, y=1, w=7, h=2)
    b.box((2, 0, 2), (30, 5, 30), foot, up=fill("char", .5) + chequer() + frame("kiosk", .4, 2) + bolts(y=4, pitch=20, start=4) + bolts(y=-6, pitch=20, start=4))
    s = fill("kiosk", .4) + door(1, 3, 16, 14, handle=False) + flash_lightning(3, 6) + bars(1, 12, 6, 2, 4) + light(11, 13, 4, 1, "cold", 4)
    b.box((7, 5, 7), (25, 23, 25), s, up=fill("kiosk", .7) + box(None, None, 14, 14, "galv", .3) + bolts(y=3, pitch=10, start=3) + bolts(y=-4, pitch=10, start=3))
    # surge arrester, its grading ring hung from the live end
    cone(b, c, 5, 5, 23, 76, stem(8, 7, 4), n=8)
    sheds(b, c, 9, range(28, 74, 8))
    b.box((10, 76, 10), (22, 79, 22), fill("galv", .3) + bolts(y=1, pitch=3), up=fill("galv", .7) + bolts(y=1, pitch=9, start=1) + bolts(y=-3, pitch=9, start=1))
    ring(b, c, 14, 3, 63, 3, inside=False)

    def hanger(f):
        for x in range(f.w):
            e = min(x, f.w - 1 - x)
            if e < 10:
                f.rect(x, 9 - e, 1, 2, T("galv", -.2))
    b.box((3, 65, 15), (29, 76, 16), None, north=Paint(hanger), south=Paint(hanger), solid=False)
    b.box((15, 65, 3), (16, 76, 29), None, east=Paint(hanger), west=Paint(hanger), solid=False)
    # mast tube, swaged down to the needle
    skin = fill("galv", .2) + hseam(31) + bolts(y=34, pitch=2, start=1) + bolts(y=38, pitch=2, start=1)
    cone(b, c, 3, 3, 79, 122, skin, n=8)
    b.box((13, 121, 13), (19, 124, 19), fill("kiosk", .6) + shade(0, 0, 8, 1, .8), up=fill("kiosk", 1), only=("up", *SIDES))
    b.box((15, 124, 15), (17, 178, 17), needle("stainless", 9), only=("up", *SIDES))
    # charge indicator: an yellow sleeve that rises round the foot of the porcelain while a strike is held
    t = m.part("sleeve", anim=anim("slide", (0, 0, 0), (0, 1, 0), "progress", scale=5))
    t.box((10, 18, 10), (22, 22, 22), fill("safety", .6) + box(0, 2, 12, 1, "ink"), up=fill("safety", .9), only=("up", *SIDES))
    return m


# ---- the collector -----------------------------------------------------------------
def leg(b, sx, sz):
    """One raking post: two porcelain units bolted end to end, leaning in to the deck."""
    x, z, a = 32 + sx * 23, 32 + sz * 23, 14.5
    with b.rotated((-sz, 0, sx), a, (x, 6, z)):
        cap = fill("galv", .1) + shade(0, 0, 12, 1, .7)
        b.box((x - 5, 6, z - 5), (x + 5, 10, z + 5), cap + bolts(y=1, pitch=3), up=fill("galv", .6))
        b.box((x - 3, 10, z - 3), (x + 3, 82, z + 3), stem(7, 2), only=SIDES)
        sheds(b, (x, z), 6, [*range(14, 42, 7), *range(52, 80, 7)], 30)
        b.box((x - 4, 43, z - 4), (x + 4, 48, z + 4), cap + hseam(2), up=fill("galv", .6), down=fill("galv", -1.5))


def ball(p, c, r, y, top, m="copper", d=.3):
    """A sphere-gap electrode, polished; only the half that shows is rounded."""
    q = round(r * .45)

    def lay(t0, t1):
        return Paint(lambda f: [f.set(i, j, T(m, t0 + (t1 - t0) * j / max(1, f.h - 1))) for j in range(f.h) for i in range(f.w)] and None)
    if top:
        cone(p, c, r, r, y - r + 2, y + q, lay(d + .6, d - 1.4), n=8)
        cone(p, c, r, r - 4, y + q, y + r, lay(d + 1.4, d + .7), n=8)
        annulus(p, c, r - 3, 0, y + r - 1, up=fill(m, d + 1.6), n=8)
    else:
        cone(p, c, r, r, y - q, y + r - 2, lay(d + .6, d - .6), n=8)
        cone(p, c, r - 4, r, y - r, y - q, lay(d - .7, d - 1.5), n=8)
        annulus(p, c, r - 3, 0, y - r, down=fill(m, d - 1.2), n=8)


def swage(f):
    """Capacitor can: two pressed panels either side of a plain strap."""
    for x0 in (2, f.w // 2 + 1):
        for x in range(x0, x0 + f.w // 2 - 3):
            for y in range(3, f.h - 2):
                e = min(x - x0, x0 + f.w // 2 - 4 - x)
                add(f, x, y, -.9 if y == 3 or e == 0 and x == x0 else .7 if y == f.h - 3 else -.25)


def collector():
    m = Model("lightning-collector", (2, 2), "lit", res=32, contact=0, pose={"progress": .5})
    b, c = m.part("body"), (32, 32)
    pk = pocket(12, -23, y=1, w=11, h=3, c="kiosk")
    skid(b, (1, 1), (63, 63), 0, 6, "graphite", up=fill("graphite", .8) + grate() + frame("kiosk", .4, 3), ns=pk, ew=pk, d=.6)
    for sx in (-1, 1):
        for sz in (-1, 1):
            leg(b, sx, sz)
    # four impulse capacitors, a side each: the strike is kept here
    can = fill("kiosk", .4) + Paint(swage) + shade(0, 0, 40, 1, .8)
    face = (fill("kiosk", .4) + hseam(3) + shade(0, 0, 40, 1, .8) + text("90KA", 2, 6) + bars(2, 2, 14, 2, 6)
            + flash_lightning(10, 14) + box(18, 5, 3, 16, "ink") + light(19, 11, 1, 9, "cold", 4))
    for d in SIDES:
        ns, far = d in ("north", "south"), d in ("south", "east")
        lo, hi = ((21, 46), (43, 59)) if far else ((21, 5), (43, 18))
        if not ns:
            lo, hi = lo[::-1], hi[::-1]
        b.box((lo[0], 6, lo[1]), (hi[0], 30, hi[1]), can, **{d: face}, up=fill("kiosk", .7) + frame("kiosk", 1.1, 1))
        x, z = (lo[0] + hi[0]) // 2, (lo[1] + hi[1]) // 2
        b.box((x - 3, 30, z - 3), (x + 3, 39, z + 3), stem(3, 1), only=("up", *SIDES), up=box(None, None, 9, 9, "porcelain", .6) + box(None, None, 4, 4, "copper", .8))
    # discharge pot, and the sphere gap over it
    vcyl(b, c, 12, 6, 24, fill("stainless", -.9) + hseam(4, 13), fill("stainless", -.4) + bolts(y=4, pitch=4), n=8, rim=False)
    low = m.part("low_ball", anim=anim("slide", (0, 0, 0), (0, 1, 0), "progress", scale=8))
    low.box((30, 14, 30), (34, 45, 34), fill("stainless", .6) + box(0, 0, 4, 9, "copper", .9), only=SIDES)
    ball(low, c, 7, 39, True)
    b.box((30, 57, 30), (34, 82, 34), fill("copper", -.2), only=SIDES)
    ball(b, c, 7, 62, False)
    # deck, a square of grating that the four posts carry, and the grading ring on its spider
    b.box((17, 82, 17), (47, 87, 47), fill("galv", .2) + hseam(2) + bolts(y=1, pitch=4) + shade(0, 4, 40, 1, -.6),
          up=fill("char", .1) + grate() + frame("galv", .4, 2), down=fill("galv", -1.6) + frame("galv", -.8, 2))
    ring(b, c, 26, 4, 78, 4)

    def spider(f):
        for y in range(f.h):
            for x in range(f.w):
                if min(abs(x + .5 - f.w / 2), abs(y + .5 - f.h / 2)) < 1.1:
                    f.set(x, y, T("galv", .1))
    b.box((8, 80, 8), (56, 81, 56), None, up=Paint(spider), down=Paint(spider) + shade(0, 0, 60, 60, -1), solid=False).facet = "lrtb"
    for x in (20, 43):
        lug(b, x, 87, 31, "z", "kiosk", 1.6)
    # mast, flanged where it steps, a ladder from the deck to the head
    cone(b, c, 6, 4, 87, 160, fill("galv", .1) + hseam(22, 49) + bolts(y=20, pitch=2, start=1) + bolts(y=25, pitch=2, start=1) + bolts(y=47, pitch=2, start=1) + bolts(y=52, pitch=2, start=1), n=8)
    b.box((25, 133, 25), (39, 135, 39), fill("galv", .2) + bolts(y=0, pitch=3, start=1), up=fill("galv", .6) + bolts(y=1, pitch=4, start=1) + bolts(y=-3, pitch=4, start=1), down=fill("galv", -1.6))

    def steps(f):
        for k, y in enumerate(range(3, f.h - 1, 6)):
            for x in range(6) if k % 2 else range(f.w - 6, f.w):
                f.set(x, y, T("steel", .4))
            f.set(0 if k % 2 else f.w - 1, y - 1, T("steel", .9))
    b.box((22, 90, 31), (42, 158, 32), None, north=Paint(steps), south=Paint(steps), solid=False)
    # head: the streamer pod, status lights, and a crown of eight needles braced by a hoop
    cone(b, c, 4, 9, 160, 166, brushed(-1.2), n=8)
    lit = Paint(lambda f: [f.rect(x, 9, 2, 1, ("cold", 5, 1)) for x in range(3, f.w, 8)] and None)
    cone(b, c, 9, 9, 166, 178, brushed(-.3) + box(0, 3, 9, 5, "kiosk", .7) + lit, n=8)
    cone(b, c, 9, 3, 178, 186, brushed(.3), n=8)
    at = lambda r, y, a: (32 + r * math.sin(a), y, 32 + r * math.cos(a))    # noqa: E731
    for i in range(8):
        a = math.tau * (i + .5) / 8
        bar(b, at(7, 177, a), at(28, 214, a), needle("stainless", 5), 2)
    hoop = fill("galv", .3)
    cone(b, c, 17, 17, 196, 198, hoop, n=8, inside=hoop)
    b.box((31, 185, 31), (33, 238, 33), needle("stainless", 9), only=("up", *SIDES))
    # the strike itself, only while one is passing (shape 1)
    arc = m.part("arc", shapes=[1])

    def spark(f):
        x = f.w / 2
        for y in range(f.h):
            x += (h01(y // 2, 5, 9) - .5) * 3
            x = max(1, min(f.w - 2, x))
            f.set(int(x), y, ("arc", 1, 1)), f.set(int(x) + 1, y, ("arc", 0, 1))
    arc.box((28, 47, 31), (36, 56, 32), None, north=Paint(spark), south=Paint(spark), solid=False)
    arc.box((31, 47, 28), (32, 56, 36), None, east=Paint(spark), west=Paint(spark), solid=False)
    return m


MODELS = {
    "small-electric-pole": pole,
    "medium-electric-pole": pole_medium,
    "big-electric-pole": pole_big,
    "substation": substation,
    "lightning-rod": rod,
    "lightning-collector": collector,
}

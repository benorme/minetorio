"""Belts, underground belts and splitters. Black rubber at every tier; the rail, the
hood and the gate drive change. Marks across the rail top count the tier."""
import math
import painters
from kit import anim, belt, Model
from kit.paint import hash_, Paint
from painters import add, bars, bolts, box, brushed, fill, hazard, light, NOTHING, pocket, polish, shade, T
from shapes import hcyl, vcyl


# ==== transport-belt, express-transport-belt ==== from bw-field/conveyors.py
# Conveyors: a quarry belt on steel channel. Black rubber at every tier; the
# rail alone changes. The bend is a real curved rail in short straight pieces.

LO, HI, TOP, R = 5, 27, 10, 32
CHORDS = 8                                          # the outer rail in a bend: so many straight pieces, 6 px long each
SAG = 30 * (math.cos(math.pi / 4 / CHORDS) - 1)     # their corners, not their middles, are as far out as the straight rail


POST = ((0, 0, 5, 3), (0, 3, 3, 5))                 # the inner post of a bend: two boxes that meet, x0 z0 x1 z1


LEVEL = Paint(lambda f: [add(f, x, y, .25) for y in range(f.h) for x in range(f.w)] and None)     # `finish` lifts the tops of what is not turned by so much


def chords(code):
    """The pieces of the outer rail in the bend `code`: (i, turn, across, flip). `across(a, b)` is where a stretch of a piece's
    length lies in x, counted from -3 to 3; `flip(paint)` turns a drawing round on the mirrored bend, so that both bends
    begin on the side the belt comes from."""
    left = code == 1
    for i in range(CHORDS):
        a = (i + .5) * 90 / CHORDS
        # Turned about here it comes to the same as turned about the tile's corner and then moved in by SAG.
        x, z = SAG / 2 / math.tan(math.radians(a / 2)), -SAG / 2
        yield (i, ("y", a if left else -a, (x if left else R - x, 0, z)), (lambda a, b: (a, b)) if left else (lambda a, b: (R - b, R - a)),
               (lambda q: q) if left else (lambda q: q + Paint(lambda f: [row.reverse() for row in f.px] and None)))


def ends(i, code, first, last):
    """Which upright ends of the piece i stand free, when a run of pieces goes from `first` to `last`; the others meet."""
    a, b = ("west", "east") if code == 1 else ("east", "west")
    return (a,) * (i == first) + (b,) * (i == last)


def rubber(pitch):
    W = HI - LO

    def texel(lat, s):
        i, k = int(lat), int(s) % R
        t = 1
        if (s + abs(lat - W / 2) * .8) % pitch < 2 and 2 < lat < W - 2:
            t = 3                                               # moulded chevron
        if 6 < lat < W - 6 and hash_(i, k // 11, 3) % 5 == 0:
            t += 1                                              # stock has scuffed the middle
        if lat < 1 or lat > W - 1:
            t = 0                                               # shadow under the rail lip
        elif lat < 2 or lat > W - 2:
            t = 1
        elif hash_(i, k, 9) % 41 == 0:
            t -= 1
        return "rubber", max(0, t)
    return texel


def conveyor(name, tier):
    m = Model(name, (1, 1), "belt", res=32, contact=0)
    belt.strips(m, rubber(16 if tier == 1 else 8), LO, HI, under=1.5)
    belt.surface(m, TOP, LO, HI)
    late = tier == 3
    web = brushed(-1.4, "h") if late else fill("char", 0)

    def side(f):
        for x in range(f.w):
            if late:
                add(f, x, 1, -1.6), add(f, x, f.h - 1, -2), add(f, x, f.h - 2, -1)
            else:                                               # channel section: lit flange, dark web, lit toe
                add(f, x, 0, .8), add(f, x, 1, -1.6), add(f, x, 2, -.8), add(f, x, f.h - 1, .7), add(f, x, f.h - 2, -.4)
        if not late and f.w == R:                               # coupling plates, pinned to the next length
            for x in (0, 1, 2, 3, f.w - 4, f.w - 3, f.w - 2, f.w - 1):
                for y in range(1, f.h - 1):
                    f.set(x, y, T("steel", -1.4 + (.9 if y == 1 else 0)))
            for x in (1, f.w - 2):
                f.set(x, 3, T("steel", 1.4)), f.set(x, 6, T("ink", 0))
        for x in range(4, f.w, 8):
            if not late and 5 < x < f.w - 5 or not late and f.w != R:
                f.rect(x - 1, 3, 3, 3, T("char", .5)), f.set(x, 4, T("steel", .6))      # idler end
    face = web + Paint(side)
    if late:
        face = face + bars(3, 12, 4, 1, 4, 2, "ink", 0) + light(24, 5, 3, 1, "cold", 5)
    y0, y1 = (0, 14) if late else (3, 12)
    lip = brushed(-.4, "v") if late else fill("char", .6)

    def dots(f):
        for k in range(tier):
            f.rect(0, 14 + (k * 3 if f.h == R else 0), f.w, 2 if tier == 1 else 1, T("ink" if late else "stencil", 0))
    p = m.part("rails", shapes=[0])
    p.box((LO, 1, 0), (HI, TOP, R), fill("rubber", -1.5), only=("north", "south"))
    for x in (2, 27):
        p.box((x, y0, 0), (x + 3, y1, R), web, east=face, west=face, up=lip).facet = "lrtb"
        if not late:
            a = 1 if x == 2 else 27
            p.box((a, 12, 0), (a + 4, 13, R), fill("char", .5), up=fill("char", .5) + shade(0 if x == 27 else 3, 0, 1, R, 1.2) + Paint(dots)).facet = "lrtb"
            for z in (4, 24):
                p.box((x, 0, z), (x + 3, 3, z + 4), fill("iron", .2))
                p.box((x - 1, 0, z - 1), (x + 4, 1, z + 5), fill("iron", .4))
        else:
            p.box((x, 14, 0), (x + 3, 15, R), lip, up=lip + Paint(dots)).facet = "lrtb"
    if not late:
        for z in (5, 25):
            p.box((5, 1, z), (27, 3, z + 2), fill("iron", -.6))  # cross ties

    def bend(m, code):
        p = m.part("rails")
        mir = (lambda a, b: (a, b)) if code == 1 else (lambda a, b: (R - b, R - a))
        for i, rot, across, flip in chords(code):
            x0, x1 = across(-3, 3)
            p.box((x0, y0, 27), (x1, 15 if late else y1, 30), web, south=web + Paint(side), rot=rot, only=("south", "north") + ("up",) * late,
                  up=lip + LEVEL).facet = "tb"
            if late:
                continue
            p.box((x0, 12, 27), (x1, 13, 31), fill("char", .5), up=fill("char", .5) + shade(0, 0, 6, 1, 1.2) + LEVEL, rot=rot,
                  only=("south", "north", "up")).facet = "tb"
            if i in (0, CHORDS - 1):                            # a foot by either end
                x0, x1 = across(-2, 2)
                p.box((x0, 0, 27), (x1, 3, 30), fill("iron", .2), rot=rot)
        for a, z0, b, z1 in POST:
            x0, x1 = mir(a, b)
            p.box((x0, 0, z0), (x1, 15 if late else 13, z1), web, up=lip if late else fill("char", .5)).facet = "lrtb"
        x0, x1 = mir(5, 27)
        p.box((x0, 1, 0), (x1, TOP, 1), fill("rubber", -1.5), only=("north",))
        x0, x1 = mir(0, 1)
        p.box((x0, 1, 5), (x1, TOP, 27), fill("rubber", -1.5), only=("west" if code == 1 else "east",))
    m.by_shape((1, 2), bend)
    return m


# ==== fast-transport-belt, turbo-transport-belt ==== from fp-belt-tiers/belts.py
# The second and fourth belts, between and beyond Field Plant's own two.
#
# 2, fast:  a ground-hugging mine conveyor of the welded-stringer years: one deep
#           pressed channel under a galvanised cap, flanged and bolted at every
#           length, on one broad skid pan instead of four trestle feet.
# 4, turbo: a linear-motor belt: a stainless hull with nothing turning in it, the
#           finned stators that drive the belt hung outside in the open air.
#
# Belt width, belt height and the rail line are the approved belts'.

FAST, TURBO = "fast-transport-belt", "turbo-transport-belt"


def rubber_fast(tier):
    """The approved belts' black rubber. Fast: the early belt's wide-set chevron,
    doubled. Turbo: a long raked chevron, for a belt too quick for short ones."""
    W = HI - LO

    def texel(lat, s):
        i, k = int(lat), int(s) % R
        a = abs(lat - W / 2)
        t = 1
        if 2 < lat < W - 2:
            q = (s + a * (.8 if tier == 2 else 1.7)) % 16
            if q < 2 or tier == 2 and 4 <= q < 6:
                t = 3
        if 6 < lat < W - 6 and hash_(i, k // 11, 3) % 5 == 0:
            t += 1
        if lat < 1 or lat > W - 1:
            t = 0
        elif lat < 2 or lat > W - 2:
            t = 1
        elif hash_(i, k, 9) % 41 == 0:
            t -= 1
        return "rubber", max(0, t)
    return texel


def ticks(n, along, at, m, d):
    """The tier across the top of the rail: n marks, counted from above."""
    def fn(f):
        for k in range(n):
            f.rect(*((at + 3 * k, 0, 1, f.h) if along == "x" else (0, at + 3 * k, f.w, 1)), T(m, d))
    return Paint(fn)


def patch(along, at, n, m, d):
    return Paint(lambda f: f.rect(*((at, 0, n, f.h) if along == "x" else (0, at, f.w, n)), T(m, d)))


def bends(m, draw):
    """Calls draw(part, mirror, piece, code) for the pieces of each bend, see `chords`, and once with None."""
    for code in (1, 2):
        def one(m, code):
            p = m.part("rails")
            mir = (lambda a, b: (a, b)) if code == 1 else (lambda a, b: (R - b, R - a))
            for piece in chords(code):
                draw(p, mir, piece, code)
            draw(p, mir, None, code)
            x0, x1 = mir(5, 27)                                 # the ends of the belt's own body
            p.box((x0, 1, 0), (x1, TOP, 1), fill("rubber", -1.5), only=("north",))
            x0, x1 = mir(0, 1)
            p.box((x0, 1, 5), (x1, TOP, 27), fill("rubber", -1.5), only=("west" if code == 1 else "east",))
        m.by_shape((code,), one)


# ---- 2: welded stringer ------------------------------------------------------------
def fast():
    m = Model(FAST, (1, 1), "belt", res=32, contact=0)
    belt.strips(m, rubber_fast(2), LO, HI, under=1.5)
    belt.surface(m, TOP, LO, HI)
    cap = Paint(lambda f: [f.set(x, y, T("galv", -.5 + (.7 if x == 0 else -.5 if x == 2 else 0))) for y in range(f.h) for x in range(f.w)])
    cap_x = Paint(lambda f: [f.set(x, y, T("galv", -.5 + (-.5 if y == 0 else .7 if y == 2 else 0))) for y in range(f.h) for x in range(f.w)])

    def web(f):
        f.rect(0, 0, f.w, f.h, T("char", 0))
        for x in range(f.w):
            f.set(x, 0, T("galv", -.3)), f.set(x, 1, T("galv", -1.2)), add(f, x, 2, -1.6)
            add(f, x, f.h - 1, .8), add(f, x, f.h - 2, -.8)
    side = Paint(web)
    marks = lambda along, at: patch(along, at - 2, 8, "ink", 1) + ticks(2, along, at, "stencil", 1) + ticks(2, along, at + 1, "stencil", 1)   # noqa: E731
    flange = Paint(lambda f: [f.set(x, y, T("char", .9 if y in (0,) else .2)) for y in range(f.h) for x in range(f.w)] + [f.set(x, y, T("steel", .8)) for x in range(0, f.w, 2) for y in (3, 7) if f.h > 8 and f.w < 4] and None)
    pan = fill("iron", .1)

    p = m.part("rails", shapes=[0])
    p.box((LO, 1, 0), (HI, TOP, R), fill("rubber", -1.5), only=("north", "south"))
    for x in (2, 27):
        f = side + bars(2, 13, 4, 2, 5, 2, "stencil", .4)
        p.box((x, 2, 0), (x + 3, 14, R), side, east=f, west=f, up=cap + marks("z", 14)).facet = "lrtb"
        o = 1 if x == 2 else 30
        for z in (0, 30):
            p.box((o, 2, z), (o + 1, 13, z + 2), flange)
    p.box((1, 0, 7), (31, 3, 25), pan, up=pan)

    # Two marks across the cap, one of them where two pieces meet, so that both show the same there.
    near = patch("x", 1, 5, "ink", 1) + patch("x", 5, 1, "stencil", 1)
    far = patch("x", 0, 5, "ink", 1) + patch("x", 0, 1, "stencil", 1) + patch("x", 2, 2, "stencil", 1)

    def draw(p, mir, piece, code):
        if piece is None:                                       # inner post, and the flanges to the next length
            for a, z0, b, z1 in POST:
                x0, x1 = mir(a, b)
                p.box((x0, 0, z0), (x1, 14, z1), side, up=fill("galv", -.5)).facet = "lrtb"
            for lo, hi in (((30, 0), (31, 2)), ((0, 30), (2, 31))):
                x0, x1 = mir(lo[0], hi[0])
                p.box((x0, 2, lo[1]), (x1, 13, hi[1]), flange)
            return
        i, rot, across, flip = piece
        x0, x1 = across(-3, 3)
        top = cap_x + LEVEL + flip({0: near, 1: far, CHORDS - 2: near, CHORDS - 1: far}.get(i, painters.NOTHING))
        face = side + flip({2: bars(1, 3, 4, 2, 5, 2, "stencil", .4), 3: bars(1, 1, 4, 2, 5, 2, "stencil", .4)}.get(i, painters.NOTHING))
        b = p.box((x0, 2, 27), (x1, 14, 30), side, south=face, up=top, rot=rot, only=("south", "north", "up"))
        b.facet, b.laid = "tb", True
        if 2 <= i < CHORDS - 2:
            p.box((x0, 0, 25), (x1, 3, 31), pan, rot=rot, only=("south", "up") + ends(i, code, 2, CHORDS - 3))
    bends(m, draw)
    return m


# ---- 4: linear motor ---------------------------------------------------------------
def turbo():
    m = Model(TURBO, (1, 1), "belt", res=32, contact=0)
    belt.strips(m, rubber_fast(4), LO, HI, under=1.5)
    belt.surface(m, TOP, LO, HI)
    lip = brushed(.1, "v")

    def web(f):
        brushed(-.7, "h").fn(f)
        for x in range(f.w):
            add(f, x, 1, -1.4)
            add(f, x, f.h - 3, .8)
            for y in (f.h - 2, f.h - 1):                        # black plinth: the hull seems to hang clear
                f.set(x, y, T("graphite", -.6))
    side = Paint(web)

    def four(f):                                                # the tier again, between the stators
        for x in (13, 15, 17, 19):
            f.rect(x, 6, 1, 4, T("ink", 0))
    fins = Paint(lambda f: [f.set(x, y, T("char", 1.7 if x % 3 == 0 else .5 if x % 3 == 1 else -2)) for y in range(f.h) for x in range(f.w)])
    fins_z = Paint(lambda f: [f.set(x, y, T("char", 1.9 if y % 3 == 0 else .6 if y % 3 == 1 else -2)) for y in range(f.h) for x in range(f.w)])

    p = m.part("rails", shapes=[0])
    p.box((LO, 1, 0), (HI, TOP, R), fill("rubber", -1.5), only=("north", "south"))
    for x in (2, 27):
        f = side + light(13, 3, 7, 1, "cold", 5) + Paint(four)
        p.box((x, 0, 0), (x + 3, 15, R), side, east=f, west=f, up=lip + ticks(4, "z", 11, "ink", 0)).facet = "lrtb"
        o = 0 if x == 2 else 30
        for z in (1, 21):
            p.box((o, 5, z), (o + 2, 11, z + 10), fins, up=fins_z)

    def draw(p, mir, piece, code):
        if piece is None:
            for a, z0, b, z1 in POST:
                x0, x1 = mir(a, b)
                p.box((x0, 0, z0), (x1, 15, z1), side, up=brushed(.1, "h")).facet = "lrtb"
            return
        i, rot, across, flip = piece
        x0, x1 = across(-3, 3)
        end = i in (0, 1, CHORDS - 2, CHORDS - 1)
        p.box((x0, 0, 27), (x1, 15, 30), side, up=brushed(.1, "h") + LEVEL + (flip(ticks(2, "x", 1, "ink", 0)) if end else painters.NOTHING),
              rot=rot, only=("south", "north", "up")).facet = "tb"
        x0, x1 = across(-1, 3) if i % 2 == 0 else across(-3, 1)     # a stator hangs over the joint of two pieces
        p.box((x0, 5, 30), (x1, 11, 32), fins, up=fins + LEVEL, rot=rot, only=("south", "up") + ends(i, code, i // 2 * 2, i // 2 * 2 + 1))
    bends(m, draw)
    return m


# ==== underground-belt, fast-underground-belt, express-underground-belt, turbo-underground-belt ==== from fp-underground-belts/portal.py
# Underground belts: the prefabricated steel portal of a conveyor drift.
#
# A plated hood stands over the belt and its roof runs down into the ground like a
# storm-cellar door. Shape 0, the entry, and shape 1, the exit, both carry north:
# the entry's roof falls away north, the exit's climbs north to its mouth.
#   Way in:  loading skirts on the rails, a striped lip, rubber strips in the mouth.
#   Way out: an open mouth, and the drive on the lintel, for a belt is pulled from
#            its head end.
# The rails, the rubber and the tier marks are the approved belts'; the hood ages
# with them: riveted black plate, then a galvanised-edged weldment, then a stainless
# shell with a light in the mouth, then the same shell with a linear motor's fins.

NAMES = ("underground-belt", "fast-underground-belt", "express-underground-belt", "turbo-underground-belt")
FRONT, BACK, SPRING, DEG, LONG = 20, 15, 24, 54, 26       # the portal frame in z; the roof's top edge, fall and length
SLOPE = math.tan(math.radians(DEG))


def rubber_underground(tier):
    """The approved belts' chevrons (fast and turbo: twice over, and raked)."""
    W, pitch = HI - LO, (16, 16, 8, 16)[tier - 1]

    def texel(lat, s):
        i, k, a = int(lat), int(s) % R, abs(lat - W / 2)
        t = 1
        if 2 < lat < W - 2:
            q = (s + a * (1.7 if tier == 4 else .8)) % pitch
            if q < 2 or tier == 2 and 4 <= q < 6:
                t = 3
        if 6 < lat < W - 6 and hash_(i, k // 11, 3) % 5 == 0:
            t += 1
        if lat < 1 or lat > W - 1:
            t = 0
        elif lat < 2 or lat > W - 2:
            t = 1
        elif hash_(i, k, 9) % 41 == 0:
            t -= 1
        return "rubber", max(0, t)
    return texel


def arrow(y, m, d):
    """The way the belt runs, the full width of the roof: 14 wide, 13 long."""
    def fn(f):
        c = f.w // 2
        for j in range(13):
            half = j + 1 if j < 7 else 3
            for i in range(c - half, c + half):
                f.set(i, y + j, T(m, d - .8 * (hash_(i, j, 5) % 9 == 0)))
    return Paint(fn)


def curtain(f):
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, None if x % 5 == 4 or y > f.h - 1 - hash_(x // 5, 3, 1) % 3 else T("rubber", 2.6 if x % 5 == 0 else 1.6))


def underground(tier):
    late, name = tier > 2, NAMES[tier - 1]
    m = Model(name, (1, 1), "underground", res=32, contact=0)
    belt.strips(m, rubber_underground(tier), LO, HI, ())
    m.attach["item_y"] = TOP
    mark, md = ("ink", 0) if late else ("stencil", .6)
    web = brushed(-1.4, "h") if tier == 3 else brushed(-1.0, "h") if late else fill("char", 0)
    lip = brushed(-.4, "v") if tier == 3 else brushed(.1, "v") if late else fill("galv", -.9) if tier == 2 else fill("char", .6)
    shell = brushed(-1.2, "v") if late else fill("char", .15)
    trim = lip if tier > 1 else fill("char", .9)
    base = fill("graphite", .6) if late else fill("iron", .2) if tier == 2 else fill("timber", .4)

    def build(m, code):
        entry = code == 0
        mouth, back = ("south", "north") if entry else ("north", "south")
        Z = (lambda a, b: (a, b)) if entry else (lambda a, b: (R - b, R - a))
        swap = {"mouth": mouth, "back": back}
        p = m.part("frame")

        def bx(lo, hi, paint, only=None, rot=None, facet=None, **kw):
            a, b = Z(lo[2], hi[2])
            if rot:
                a_, piv = rot
                kw["rot"] = ("x", a_ if entry else -a_, (16, piv[0], piv[1] if entry else R - piv[1]))
            b = p.box((lo[0], lo[1], a), (hi[0], hi[1], b), paint, only=only and [swap.get(k, k) for k in only],
                      **{swap.get(k, k): v for k, v in kw.items()})
            if facet:
                b.facet = facet
            return b

        a, b = Z(8, R)
        m.part("surface", strip="straight").box((LO, TOP - 1, a), (HI, TOP, b), None, up=painters.NOTHING)

        # ---- the belt's own rails, out to the next tile
        def web_marks(f):
            for x in range(f.w):
                if late:
                    add(f, x, 1, -1.6), add(f, x, f.h - 1, -2), add(f, x, f.h - 2, -1)
                else:
                    add(f, x, 0, .8), add(f, x, 1, -1.6), add(f, x, 2, -.8), add(f, x, f.h - 1, .7), add(f, x, f.h - 2, -.4)
            if not late:
                for x in range(4):
                    for y in range(1, f.h - 1):
                        f.set(x, y, T("steel", -1.4 + (.9 if y == 1 else 0)))
                f.set(1, 3, T("steel", 1.4)), f.set(1, 6, T("ink", 0))

        def outer(d):
            def fn(f):
                web_marks(f)
                if (d == "west") == entry:                       # the coupling plate belongs at the open end
                    f.px = [r[::-1] for r in f.px]
            return web + Paint(fn)

        def dots(f):
            f0 = 4 if entry else f.h - 4 - (3 * tier - 1)
            for k in range(tier):
                f.rect(0, f0 + 3 * k, f.w, 2 if tier == 1 else 1, T(mark, 0 if tier != 2 else 1))
        y0, y1, y2 = ((3, 12, 13), (2, 13, 14), (0, 14, 15), (0, 14, 15))[tier - 1]
        bx((LO, 1, FRONT), (HI, TOP, R), fill("rubber", -1.5), only=("mouth",))
        for x in (2, 27):
            c, w = ((1 if x == 2 else 27), 4) if tier == 1 else (x, 3)
            bx((x, y0, FRONT), (x + 3, y1, R), web, only=("mouth", "east", "west"), east=outer("east"), west=outer("west"), facet="lrtb")
            bx((c, y1, FRONT), (c + w, y2, R), lip,
               only=("up", "east", "west", "mouth"), up=lip + Paint(dots), facet="lrtb")
            o = 1 if x == 2 else 30
            if tier == 2:                                        # the bolted flange to the next length
                bx((o, 2, 30), (o + 1, 13, R), fill("char", .8), only=("up", "east", "west", "mouth", "back"))
            if tier == 4:                                        # stators, hung outside as on the belt
                fin = lambda axis: Paint(lambda f: [f.set(i, j, T("graphite", 1.8 if (i if axis else j) % 2 == 0 else -.8)) for j in range(f.h) for i in range(f.w)] and None)   # noqa: E731
                o = 0 if x == 2 else 30
                bx((o, 4, 21), (o + 2, 12, 31), fin(1), up=fin(0))
            if tier == 1:
                bx((x - 1, 0, 23), (x + 4, 3, 29), fill("iron", .3), only=("up", "east", "west", "mouth"))

        if tier == 2:
            bx((1, 0, FRONT), (31, 3, 25), fill("iron", .1), only=("up", "mouth", "east", "west"))

        # ---- the hood
        n = bars(tier, (22 - (5 * tier - 2)) // 2 + 5, 1, 3, 4, 2, mark, .4)
        stripe = painters.hazard(0, -1, 32, 2, 3) if entry else painters.NOTHING
        glow = light(9, -1 if not entry else -3, 14, 1, "cold", 5) if late else painters.NOTHING
        for x in (0, 26):
            bx((x, 0, BACK), (x + 6, 21, FRONT), trim if tier != 2 else fill("char", .4), only=("east", "west", "mouth", "back"),
               mouth=(trim if tier != 2 else fill("char", .5)) + (bolts(x=2, pitch=5) if not late else painters.NOTHING))
        bx((0, 20, BACK - 1), (32, 27, FRONT + 1), trim, mouth=trim + n + stripe + glow, up=trim + (bolts(y=1, pitch=6) if not late else painters.box(2, 2, 4, 3, "ink", 0) + painters.box(26, 2, 4, 3, "ink", 0)), down=fill("char", -2))

        def cheek(d):
            def fn(f):
                for i in range(f.w):
                    z = i if d == "west" else f.w - 1 - i
                    z = (z if entry else f.w - 1 - z) + 2
                    top = SPRING - (BACK + 1 - z) * SLOPE + .5
                    for j in range(f.h):
                        if f.h - 1 - j > top:
                            f.set(i, j, None)
            joint = painters.vseam(6) if not late else painters.NOTHING
            return shell + joint + (bolts(x=5, pitch=4) + bolts(x=9, pitch=4) if tier == 1 else painters.NOTHING) + painters.text("2T", 6 if (d == "west") == entry else 0, 16, mark, md) + Paint(fn)
        for x in (2, 27):
            bx((x, 0, 2), (x + 3, 23, BACK), shell, only=("east", "west"), east=cheek("east"), west=cheek("west"), solid=False)
        z1 = BACK + 1
        top = shell
        if tier == 1:
            top = shell + painters.riveted(4)
        elif tier == 2:
            top = shell + painters.ribs(22, 2, .7, "h", start=1)
        a_y, b_y = (2, 18) if entry else (12, 4)
        top = top + arrow(a_y, mark, md) + bars(tier, (22 - (5 * tier - 2)) // 2, b_y, 3, 5, 2, mark, .4)
        bx((LO, SPRING - 2, z1 - LONG), (HI, SPRING, z1), top, only=("up", "down"), down=fill("ink", 0), rot=(-DEG, (SPRING, z1)))
        for x in (1, 27):                                        # the roof's edge beams
            bx((x, SPRING - 3, z1 - LONG), (x + 4, SPRING + 1, z1), trim, only=("up", "east", "west"), rot=(-DEG, (SPRING, z1)), facet="lrtb")
        bx((0, 0, 0), (32, 3, 5), base, only=("up", "back", "mouth", "east", "west"),
           up=base + (Paint(lambda f: [f.rect(x, 1, 2, 2, T("steel", .4)) for x in (2, 28)] and None)))

        if entry:                                                # loading skirts, and strips to keep the dust below
            for x in (3, 27):
                def rake(d):
                    def fn(f):
                        for i in range(f.w):
                            z = i if (d == "west") == entry else f.w - 1 - i
                            for j in range(f.h):
                                if y2 + f.h - j > 21.6 - .8 * (z + .5):
                                    f.set(i, j, None)
                    return trim + Paint(fn)
                bx((x, y2, FRONT + 1), (x + 2, 22, 31), trim, only=("east", "west"), east=rake("east"), west=rake("west"), solid=False)
                bx((x, 20, FRONT + 1), (x + 2, 22, FRONT + 1 + round((22 - y2) * 1.6)), trim, only=("up", "east", "west"), rot=(math.degrees(math.atan(.8)), (22, FRONT + 1)), facet="lrtb")
            for x in (4, 23) if not late else ():                # lifting eyes; the late hood has slots cast in its corners
                eye = fill("steel", -.6) + Paint(lambda f: [f.set(i, j, None) for i, j in ((0, 0), (4, 0))] + [f.rect(2, 1, 1, 2, T("ink"))] and None)
                bx((x, 27, 17), (x + 5, 31, 18), eye, only=("mouth", "back"), solid=False)
                bx((x + 1, 30, 17), (x + 4, 31, 18), fill("steel", 0), only=("up",))
            bx((6, 12, 18), (26, 20, 19), Paint(curtain), only=("mouth",), solid=False)
        else:
            drive(bx, tier, trim)
    m.by_shape((0, 1), build)
    return m


def drive(bx, tier, trim):
    """What pulls the belt: a flange motor and gearbox; a bigger finned one; a
    flat enclosed servo; a linear motor's stator, which needs neither."""
    fins = Paint(lambda f: [f.set(x, y, T("char", .9 if x % 2 else -1.2)) for y in range(f.h) for x in range(f.w)] and None)
    if tier < 3:
        r = 2 if tier == 1 else 3
        x1 = 21 if tier == 1 else 26
        bx((5, 27, 14), (11, 34, 21), fill("steel", -1), up=fill("steel", -.8) + bolts(1, pitch=4, start=1), only=("up", "east", "west", "mouth", "back"))
        for ins, h in ((1, 0), (0, 1)):
            bx((11, 27 + h, 17 - r + ins - 0), (x1, 27 + 2 * r + 1 - h, 18 + r - ins), fins, only=("up", "east", "mouth", "back"))
        bx((x1, 28, 18 - r), (x1 + 2, 26 + 2 * r, 17 + r), fill("steel", -.4), only=("up", "east", "mouth", "back"))
    else:
        g = Paint(lambda f: [f.set(x, y, T("graphite", 1.8 if x % 2 else -.6)) for y in range(f.h) for x in range(f.w)] and None)
        if tier == 3:
            bx((6, 27, 15), (26, 31, 20), brushed(-.6, "v"), up=brushed(-.2, "v") + painters.louvre(11, 1, 7, 3, 2))
        else:
            for x in (4, 18):
                bx((x, 27, 14), (x + 10, 32, 21), g)


# ==== splitter, fast-splitter, express-splitter, turbo-splitter ==== from fp-splitters/splitters.py
# Splitters: a swing-gate belt diverter. An open-topped plate box stands over
# two strands; at the exit end a pivot carries the gate, which swings across both
# strands over a polished transfer plate. The gate drive is what changes by era:
# a tumbler weight, a pair of air rams, twin servo gates, a plough on a linear motor.

NAMES_SPLITTER = ("splitter", "fast-splitter", "express-splitter", "turbo-splitter")
Z0, Z1, WALL, H0, H1 = 5, 27, 5, 19, 26          # the box, and the headers over its two mouths
PX, PZ = 32, 8                                    # the gate's pivot


def rubber_splitter(tier):
    """The belts' own rubber: tiers 1 and 3 as approved, 2 and 4 as `fp-belt-tiers` draws them."""
    if tier % 2:
        return rubber(16 if tier == 1 else 8)
    W = HI - LO

    def texel(lat, s):
        i, k, a, t = int(lat), int(s) % 32, abs(lat - W / 2), 1
        q = (s + a * (.8 if tier == 2 else 1.7)) % 16
        if 2 < lat < W - 2 and (q < 2 or tier == 2 and 4 <= q < 6):
            t = 3
        if 6 < lat < W - 6 and hash_(i, k // 11, 3) % 5 == 0:
            t += 1
        if lat < 1 or lat > W - 1:
            t = 0
        elif lat < 2 or lat > W - 2:
            t = 1
        elif hash_(i, k, 9) % 41 == 0:
            t -= 1
        return "rubber", max(0, t)
    return texel


def fins(along):
    """Stator fins, as the turbo belt wears them."""
    return Paint(lambda f: [f.set(x, y, T("char", (1.8, .6, -2)[(x if along == "x" else y) % 3])) for y in range(f.h) for x in range(f.w)])


def marks(tier, late):
    """The belts' own tier mark: bars across the top flange."""
    def fn(f):
        n, w = tier, 2 if tier == 1 else 1
        y = (f.h - (3 * n - (3 - w))) // 2
        for k in range(n):
            f.rect(0, y + 3 * k, f.w, w, T("ink" if late else "stencil", 0))
    return Paint(fn)


def channel(tier):
    """Rail ends, in each belt's own section: a pinned coupling plate, a pressed
    channel under a galvanised cap, a closed skirt, a hull on a black plinth."""
    late = tier > 2

    def welded(f):
        f.rect(0, 0, f.w, f.h, T("char", 0))
        for x in range(f.w):
            f.set(x, 0, T("galv", -.3)), f.set(x, 1, T("galv", -1.2)), add(f, x, 2, -1.6)
            add(f, x, f.h - 1, .8), add(f, x, f.h - 2, -.8)
    if tier == 2:
        return Paint(welded)

    def hull(f):
        brushed(-.7, "h")(f)
        for x in range(f.w):
            add(f, x, 1, -1.4), add(f, x, f.h - 3, .8)
            f.rect(x, f.h - 2, 1, 2, T("graphite", -.6))
    if tier == 4:
        return Paint(hull)

    def fn(f):
        for x in range(f.w):
            if late:
                add(f, x, 1, -1.6), add(f, x, f.h - 1, -2), add(f, x, f.h - 2, -1)
            else:
                f.rect(x, 1, 1, f.h - 2, T("steel", -1.4)), f.set(x, 1, T("steel", -.5))
                add(f, x, 0, .8), add(f, x, f.h - 1, .7)
        if not late:
            f.set(f.w // 2, 3, T("steel", 1.4)), f.set(f.w // 2, 6, T("ink", 0))
    return (brushed(-1.4, "h") if late else fill("char", 0)) + Paint(fn)


def blade(tier):
    """A worn gate: bright where stock rubs, striped along its upper edge."""
    m = "steel" if tier < 3 else "stainless"
    return fill(m, .3) + shade(0, 7, 64, 2, -.9) + hazard(0, 0, 64, 2, 3)


def gate(m, name, x, r, tier, rate, tiller=None, turn=50):
    g = m.part(name, anim=anim("swing", (x, 0, PZ), (0, 1, 0), "work", scale=2 * turn, offset=-turn, rate=rate, wave="tri"))
    g.box((x - 1, 11, PZ + 1), (x + 1, 20, PZ + r), blade(tier), up=fill("steel", .9))
    g.box((x - 2, 11, PZ - 2), (x + 2, H1 + 1, PZ + 2), fill("steel", -.6), only=("north", "south", "east", "west"))
    if tiller:
        tiller(g)
    return g


def splitter(tier):
    late, name = tier > 2, NAMES_SPLITTER[tier - 1]
    m = Model(name, (2, 1), res=32, contact=0, pose={"work": 0})
    belt.strips(m, rubber_splitter(tier), LO, HI, ())
    m.attach["item_y"] = TOP
    for i in (0, 32):
        m.part("surface_%d" % i, strip="straight").box((i + LO, TOP - 1, 0), (i + HI, TOP, 32), None, up=NOTHING)
    p = m.part("frame")
    body = brushed(-1.0, "h") if late else fill("char", .2)
    lip = brushed(-.4 if tier == 3 else .1, "v") if late else fill("char", .6) if tier == 1 else fill("galv", -.5) + shade(0, 0, 64, 1, .5)

    # the strands, exactly the belts' section, running on out of both mouths
    for z, end in ((0, "north"), (Z1, "south")):
        for x in (2, 27, 34, 59):
            y0, y1 = ((3, 12), (2, 14), (0, 15), (0, 15))[tier - 1]
            p.box((x, y0, z), (x + 3, y1, z + 5), channel(tier), up=lip, only=("up", "east", "west", end)).facet = "lrtb"
            if tier == 1:
                a = x - 1 if x in (2, 34) else x
                p.box((a, 12, z), (a + 4, 13, z + 5), fill("char", .5), up=fill("char", .7), only=("up", "east", "west", end)).facet = "lrtb"
        for x in (LO, 32 + LO):
            p.box((x, 1, z), (x + 22, TOP, z + 5), fill("rubber", -1.5), only=(end,))
    # transfer plate between them, polished by what crosses it
    p.box((27, 2, Z0), (37, TOP, Z1), fill("char", -1), up=fill("steel", .2) + polish(1, 5, 8, 13, .6) + bolts(y=1, pitch=7, start=1) + bolts(y=-2, pitch=7, start=1), only=("up", "north", "south"))

    # cheeks and headers: the wide box
    def cheek(f):
        for x in range(f.w):
            add(f, x, 0, .8), add(f, x, H1 - H0, -1.2), add(f, x, H1 - H0 + 1, .5)
        for x in (3, f.w - 4) if not late else ():
            for y in range(6, f.h - 8):
                add(f, x, y, .7), add(f, x + 1, y, -1.3)
    c = body + Paint(cheek) + bars(tier, 11 - (5 * tier - 2) // 2 if not late else 11 - (3 * tier - 1) // 2, 8, 3 if not late else 2, 6, 2 if not late else 1, "ink" if late else "stencil", .2)
    c += pocket(7, y=18, w=8, h=3)
    if late:
        c += light(6, 2, 10, 1, "cold", 5) + (Paint(lambda f: f.rect(0, f.h - 2, f.w, 2, T("graphite", -.6))) if tier == 4 else NOTHING)
    else:
        c += bolts(y=2, pitch=5, start=3)
    for x0, x1 in ((0, WALL), (64 - WALL, 64)):
        p.box((x0, 0, Z0), (x1, H1, Z1), body, east=c, west=c, up=lip + marks(tier, late))
    web = body + Paint(lambda f: [add(f, x, y, v) for x in range(f.w) for y, v in ((0, .8), (1, -1), (f.h - 1, -.8))] and None)
    front = web + (bolts(y=2, pitch=6, start=3) if not late else light(4, 2, 8, 1, "cold", 5) + light(42, 2, 8, 1, "cold", 5))
    for z in (Z0, Z1 - 4):
        p.box((WALL, H0, z), (64 - WALL, H1, z + 4), web, north=front, south=front, up=lip, down=fill("char", -2), only=("up", "down", "north", "south"))
    p.box((30, TOP, Z0), (34, H0, Z0 + 2), body, only=("north", "south", "east", "west"))
    if not late:
        for x in (9, 55):
            p.box((x - 2, H1, Z1 - 3), (x + 2, H1 + 4, Z1 - 1), fill("char", 1.2) + box(1, 1, 2, 2, "ink", 0), up=fill("char", 1.7), east=fill("char", .8), west=fill("char", .8))    # lifting eyes
    DRIVE[tier](m, p, body, lip)
    return m


def tumbler(m, p, body, lip):
    """Early: a geared motor throws the gate; a cast weight on the tiller holds it over."""
    p.box((25, H1, 3), (39, 31, 13), fill("iron", .3) + bolts(y=1, pitch=4, start=2), up=fill("iron", .5) + bolts(y=1, pitch=5) + bolts(y=-2, pitch=5))
    hcyl(p, "x", (31, 8), 4, 39, 54, lambda a: ("char", (.9, -.7)[a % 2] if 2 < a < 11 else .4), (fill("char", 0), fill("char", .2) + shade(3, 3, 2, 2, -2)), n=8)
    p.box((42, H1, 5), (50, 28, 11), fill("iron", 0), only=("north", "south", "east", "west"))

    def arm(g):
        g.box((30, 32, 6), (34, 34, 24), fill("steel", 0), up=fill("steel", .4))
        g.box((29, 31, 5), (35, 35, 11), fill("iron", .8))
        vcyl(g, (32, 21), 5, 31, 38, fill("iron", .8) + shade(0, 0, 64, 1, .9) + shade(0, 3, 64, 1, -1.2), fill("iron", 1) + box(3, 3, 4, 4, "steel", .4), n=8, rim=False)
    gate(m, "gate", PX, 21, 1, 1, arm)


def rams(m, p, body, lip):
    """Middle: two air rams, nose to nose, shove one yoke."""
    for a, b in ((7, 23), (41, 57)):
        hcyl(p, "x", (30, 7), 4, a, b, lambda k: ("galv", -.8 if k in (2, 13) else .3), (fill("char", .4), fill("char", .4)), n=8)
        for x in (a + 1, b - 4):
            p.box((x, H1, 4), (x + 3, 31, 10), fill("char", .3), only=("north", "south", "east", "west"))
    r = m.part("rod", anim=anim("slide", (0, 0, 0), (1, 0, 0), "work", scale=10, offset=-5, rate=1.5, wave="tri"))
    r.box((18, 29, 6), (46, 31, 8), fill("steel", 1.6), only=("up", "north", "south"))
    r.box((28, 27, 4), (36, 33, 11), fill("steel", -.8) + bolts(y=1, pitch=5, start=1))

    def arm(g):
        g.box((30, 33, 6), (34, 35, 22), fill("steel", 0), up=fill("steel", .2) + hazard(0, 10, 4, 6, 3))
    gate(m, "gate", PX, 21, 2, 1.5, arm)


def servos(m, p, body, lip):
    """Late: two gates in step, each on its own servo drum, make a channel across."""
    p.box((14, H1, 4), (50, 28, 13), fill("graphite", .6), up=fill("graphite", .9))
    for x in (22, 42):
        vcyl(p, (x, PZ), 5, 28, 34, fill("graphite", 1) + shade(0, 2, 64, 1, -1.5) + light(0, 3, 64, 1, "cold", 5), fill("stainless", -.6) + shade(3, 3, 4, 4, -1.4), n=8, rim=False)
        gate(m, "gate_%d" % x, x, 19, 3, 2,
             lambda g, x=x: g.box((x - 2, 34, PZ - 3), (x + 2, 36, PZ + 13), fill("stainless", -.4), up=fill("stainless", .2) + hazard(0, 12, 4, 4, 3)))


def plough(m, p, body, lip):
    """Last: a V plough hung from a linear motor beam, thrown from side to side."""
    for x in (0, 60):
        p.box((x, H1, 11), (x + 4, 32, 21), body, only=("north", "south", "east", "west"))
    rail_ = fill("graphite", .7) + light(3, 2, 58, 1, "cold", 5)
    p.box((0, 32, 13), (64, 37, 19), fill("graphite", .6), north=rail_, south=rail_, up=fins("x"), down=fill("graphite", -1))
    g = m.part("plough", anim=anim("slide", (0, 0, 0), (1, 0, 0), "work", scale=22, offset=-11, rate=3, wave="tri"))
    g.box((26, 30, 11), (38, 39, 21), brushed(-.2), up=brushed(.2) + hazard(0, 0, 12, 2, 3) + hazard(0, 8, 12, 2, 3))
    g.box((30, 19, 14), (34, 30, 18), fill("graphite", 1), only=("north", "south", "east", "west"))
    for s in (1, -1):
        g.box((31, 11, 3), (33, 19, 25), blade(4), up=fill("steel", 1.2), rot=("y", s * 42, (32, 11, 24)))

DRIVE = {1: tumbler, 2: rams, 3: servos, 4: plough}


MODELS = {
    "transport-belt": lambda: conveyor("transport-belt", 1),
    "express-transport-belt": lambda: conveyor("express-transport-belt", 3),
    "fast-transport-belt": fast,
    "turbo-transport-belt": turbo,
    "underground-belt": lambda: underground(1),
    "fast-underground-belt": lambda: underground(2),
    "express-underground-belt": lambda: underground(3),
    "turbo-underground-belt": lambda: underground(4),
    "splitter": lambda: splitter(1),
    "fast-splitter": lambda: splitter(2),
    "express-splitter": lambda: splitter(3),
    "turbo-splitter": lambda: splitter(4),
}

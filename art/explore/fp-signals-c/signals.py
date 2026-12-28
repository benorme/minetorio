"""The light column: a safety beacon post. A square steel case stands on a bolted
foot; in it is one light tube, seen through a slot in each face and through the lens
on top, so every side and the sky see the same colour. The slot is made of equal
light modules with a guard strap between: the rail signal has two, the chain
signal's two columns have one and three.

The track is on the west and the train runs north. Shapes: 0 green, 1 amber, 2 red."""
import math
import painters
from kit import Model
from kit.paint import Paint, emit
from painters import T, add, bolts, box, door, fill, louvre, shade, text

painters.PAINT.add("railred")                                    # it chips and weathers like the other paints
ASPECTS = ("lampgo", "lampamber", "lampred")
CAP, MODULE, STRAP, SILL = 4, 11, 2, 13                          # cap height, light module, guard strap, bottom of every slot


def top_of(n):
    return SILL + n * (MODULE + STRAP) - STRAP + CAP


def case(post, y0, mark=None):
    """One side of the case: corner posts, a red kick plate, a cap, and the slot."""
    def fn(f):
        fill("char", .1)(f)
        a, b = CAP, f.h - (SILL - y0)                            # slot, top and bottom rows
        for y in range(f.h):
            add(f, 0, y, .7)
            if a <= y < b:
                add(f, post - 1, y, -.9), add(f, f.w - post, y, -.6)
                k = (y - a) % (MODULE + STRAP) - MODULE
                if k >= 0:                                       # a strap, bolted to both posts
                    f.rect(post, y, f.w - 2 * post, 1, T("char", 1.6 - 1.7 * k))
                    if k == 0:
                        f.set(post - 2, y, T("steel", -.2)), f.set(f.w - post + 1, y, T("steel", -.2))
                else:
                    f.rect(post, y, f.w - 2 * post, 1, None)
        for x in range(f.w):                                     # the cap's joint, the sill's lit lip
            add(f, x, CAP - 1, -1.3), add(f, x, b, .9)
        f.rect(0, b + 1, f.w, f.h - b - 1, T("railred", .2))
        shade(0, b + 1, f.w, 1, -1)(f)
        f.rect(f.w // 2 - 1, 1, 2, 2, T("ink", 0))               # a tapped hole for a lifting eye
        f.rect(f.w // 2 - 1, 0, 2, 1, T("steel", -.3))
        if mark:
            mark(f)
    return Paint(fn)


import os
V = os.environ.get("V", "A")


def tone(d, x, y, half):
    """One texel of lit lens, d from its middle, half its half-width."""
    if V == "A":                                                 # an even diffuser with fine ribs
        return (5.4 if d < half - 2 else 5 if d < half - 1 else 3.6) - (.9 if y % 3 == 0 else 0)
    if V == "B":                                                 # a board of lamps, two texels apart
        return 6 if (x % 2 == 0 and y % 2 == 0) and d < half else 4 if d < half - 1 else 3
    if V == "C":                                                 # quincunx
        return (6 if (x + y) % 2 == 0 else 4) - (1 if d > half - 1 else 0)
    return (6 if d < 1 else 5 if d < half - 1 else 4) - (1.6 if y % 4 == 0 else 0)    # D: lamp cells


def tube(a):
    """The light tube behind the slot."""
    def fn(f):
        for y in range(f.h):
            r = (f.h - 1 - y) % (MODULE + STRAP)                 # from the module's bottom
            for x in range(f.w):
                d = abs(x + .5 - f.w / 2)
                f.set(x, y, (a, tone(d, x, r, 3) if d < 3 else 2))
    return emit(Paint(fn))


def lens(a, ring):
    """The cap from above: a bolted steel ring round a lens."""
    def fn(f):
        fill("char", .9)(f)
        c, R = f.w / 2, f.w / 2 - ring
        for y in range(ring, f.h - ring):
            for x in range(ring, f.w - ring):
                dx, dy = abs(x + .5 - c), abs(y + .5 - c)
                if dx + dy < 2 * R - 1.5:                        # corners cut
                    f.set(x, y, (a, tone(max(dx, dy), x, y, R), 1))
                else:
                    f.set(x, y, T("steel", -.4))
    return Paint(fn)


def spill(a, x0, z0, x1, z1):
    """Light on the foot below the slots."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = max(x0 - x, x - x1 + 1, 0), max(z0 - y, y - z1 + 1, 0)
                if (dx == 0) != (dy == 0) and dx + dy < 3 and (min(x - x0, x1 - 1 - x) if dy else min(y - z0, z1 - 1 - y)) >= dx + dy + 1:
                    f.set(x, y, (a, 2 - dx - dy, 1))
    return Paint(fn)


def column(m, lamps, cx, cz, w, post, y0, n, ring=2, **marks):
    """A case of n modules: 19 quads for any one colour."""
    b, r, y1 = m.part("case_%d" % n), w // 2, top_of(n)
    s1 = y1 - CAP
    x0, x1, z0, z1 = cx - r, cx + r, cz - r, cz + r
    b.box((x0, y0, z0), (x1, y1, z1), None, solid=False, **{d: case(post, y0, marks.get(d)) for d in ("north", "south", "east", "west")})
    b.box((x0, SILL - 1, z0), (x1, SILL, z1), None, up=fill("char", -.5), solid=False)
    b.box((x0, s1, z0), (x1, s1 + 1, z1), None, down=fill("char", -1), solid=False)
    for p, a in zip(lamps, ASPECTS):
        p.box((x0 + 2, SILL, z0 + 2), (x1 - 2, s1, z1 - 2), None, side=tube(a))

        def reveal(lo, hi, d, near):
            """The inner side of a corner post, lit by the tube; `near` is the column of texels beside it."""
            p.box(lo, hi, None, solid=False, **{d: emit(Paint(lambda f, a=a: [f.set(i, j, (a, 2 if i == near else 1)) for i in range(2) for j in range(f.h)] and None))})
        for k, v in enumerate((z0, z1 - 2)):
            reveal((x0 + post - 1, SILL, v), (x0 + post, s1, v + 2), "east", k)
            reveal((x1 - post, SILL, v), (x1 - post + 1, s1, v + 2), "west", 1 - k)
        for k, v in enumerate((x0, x1 - 2)):
            reveal((v, SILL, z0 + post - 1), (v + 2, s1, z0 + post), "south", 1 - k)
            reveal((v, SILL, z1 - post), (v + 2, s1, z1 - post + 1), "north", k)
        p.box((x0, y1 - 1, z0), (x1, y1, z1), None, up=lens(a, ring), solid=False)


CHANNEL = fill("char", .1) + shade(0, 0, 64, 1, .9) + shade(0, 1, 64, 1, -.9)


def foot(b, lamps, lo, hi, col, mark=None):
    """A steel foot plate, its bolts, and the light that falls on it."""
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    b.box(lo, hi, None, side=CHANNEL).clean = True
    p0 = x1 - x0 - 4
    for p, a in zip(lamps, ASPECTS):
        top = fill("char", .3) + bolts(y=1, pitch=p0, start=1, d=2) + bolts(y=-3, pitch=p0, start=1, d=2) + spill(a, col[0] - x0, col[1] - z0, col[2] - x0, col[3] - z0)
        p.box((x0, y1 - 1, z0), (x1, y1, z1), None, up=top + mark if mark else top, solid=False).clean = True


def stencil(s, x):
    return text(s, x, -7, "cream", .9)


def ahead(cx):
    """A stencilled arrowhead: the way the train runs."""
    return Paint(lambda f: [f.set(cx + i, 3 - j, T("cream", .6)) for j in range(3) for i in (-(2 - j) - 1, 2 - j)] and None)


def signal():
    m = Model("rail-signal", (1, 1), "aspect", res=32, contact=0)
    lamps = [m.part("lamp@%d" % k, shapes=[k]) for k in range(3)]
    b = m.part("body")
    for x in (5, 22):                                            # two channel runners on bare ground
        b.box((x, 0, 4), (x + 5, 3, 28), CHANNEL, up=fill("char", .5)).clean = True
    foot(b, lamps, (5, 3, 5), (27, 5, 27), (9, 9, 23, 23), ahead(11))
    column(m, lamps, 16, 16, 14, 4, 5, 2, south=stencil("S7", 4), north=stencil(".2T", 1))
    # relay box on the side away from the track, its cable running down to the foot
    b.box((23, 5, 11), (26, 13, 21), fill("char", .6), east=fill("char", .6) + louvre(1, 1, 6, 6) + box(8, 3, 1, 2, "steel", .6), up=fill("char", 1))
    return m


def chain():
    m = Model("rail-chain-signal", (1, 1), "aspect", res=32, contact=0)
    lamps = [m.part("lamp@%d" % k, shapes=[k]) for k in range(3)]
    b = m.part("body")
    foot(b, lamps, (1, 0, 17), (15, 5, 31), (2, 18, 14, 30))
    foot(b, lamps, (17, 0, 1), (31, 5, 15), (18, 2, 30, 14))
    column(m, lamps, 8, 24, 12, 3, 5, 1, 1, south=stencil("7", 5), north=stencil("7", 5))
    column(m, lamps, 24, 8, 12, 3, 5, 3, 1, south=stencil("C7", 3), north=stencil("C7", 3))
    turn = ("y", 45, (16, 0, 16))
    b.box((11, 0, 12), (21, 4, 20), CHANNEL, up=fill("char", .4), only=("up", "north", "south"), rot=turn, solid=False).clean = True
    y = top_of(1) - CAP                                          # from the short one's cap to the tall one's strap
    b.box((11, y, 14), (21, y + 4, 18), fill("railred", .3), up=fill("char", .6), only=("up", "down", "north", "south"), rot=turn, solid=False)
    return m


def models():
    return [signal(), chain()]

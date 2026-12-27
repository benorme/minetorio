"""Furnaces. One idea in two eras: a round banded shell standing in a square of
corner piers, a glowing arch in the middle of all four sides, an open eye on top.
Early: a foundry cupola on a stone hearth, blown through an iron wind belt.
Late: a submerged-arc smelter, its three electrodes hung from a welded crown."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, blaze, bolts, box, brick, brushed, chequer, cored, door, eye, fill, h01, hazard, hseam, light, bead, louvre, machined, maker,
                      masonry, noise, ribs, riveted, run, shade, slots, smudge, vseam)
from shapes import hcyl, lamp, lathe, nuts, pipe, hoop, ring, round_cap, slab, vcyl

SIDES = ("north", "south", "east", "west")


def around(size, lo, hi):
    """The same box on all four sides: given for the south, turned about the middle."""
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    return {"south": (lo, hi), "north": ((size - x1, y0, size - z1), (size - x0, y1, size - z0)),
            "east": ((z0, y0, size - x1), (z1, y1, size - x0)), "west": ((size - z1, y0, x0), (size - z0, y1, x1))}


def arch(w, h, paint, frame="iron", d=.4, t=3):
    """A tap arch: cast frame with a round head, fire inside."""
    def fn(f):
        paint(f)
        r = w / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x + .5 - f.w / 2, y + .5 - (f.h - h) - r
                q = math.hypot(dx, dy) if dy < 0 else abs(dx)
                if q > r + t:
                    f.set(x, y, T(frame, d - 1))
                elif q > r:
                    f.set(x, y, T(frame, d + (.9 if q > r + t - 1 else -.8 if q < r + 1 else 0)))
    return Paint(fn)


def stone():
    m = Model("stone-furnace", (2, 2), "none", res=32, contact=0)
    b = m.part("body")
    C = (32, 32)
    b.box((1, 0, 1), (63, 4, 63), masonry(bh=9, seed=3), up=masonry(bw=15, bh=15, seed=5) + smudge(31, 31, 34, 34, -1.2))
    # hearth: four corner piers of dressed stone, an arch between each pair
    st = masonry(bw=13, bh=9)
    for x in (4, 44):
        for z in (4, 44):
            b.box((x, 4, z), (x + 16, 27, z + 16), st, up=fill("stone", .3))
    for s, (lo, hi) in around(64, (20, 4, 40), (44, 27, 54)).items():
        b.box(lo, hi, None, solid=True, only=(s, "up"), up=fill("stone", 0), **{s: arch(14, 17, blaze(.4, 3.6))})
    for s, (lo, hi) in around(64, (22, 4, 54), (42, 6, 60)).items():      # tap lips, warm from what has run over them
        lipd = {"south": (3, 1), "north": (3, 1), "east": (1, 3), "west": (1, 3)}[s]
        b.box(lo, hi, fill("iron", .2) + bolts(y=0, pitch=5), up=fill("iron", -.6) + smudge((hi[0] - lo[0]) / 2, (hi[2] - lo[2]) / 2, lipd[0] * 3, lipd[1] * 3, 1.5))
    b.box((3, 27, 3), (61, 31, 61), masonry(bw=19, bh=6, seed=8), up=masonry(bw=19, bh=14, seed=2) + smudge(29, 29, 30, 30, -2), down=fill("stone", -1.5))
    # bed plate on foundation bolts, then the shaft
    lathe(b, C, [(26, 31), (26, 35)], 16, fill("iron", .5) + bolts(y=1, pitch=5, d=1.6), cap=fill("iron", .1) + bolts(y=2, pitch=6))
    sh = fill("oxide", .1) + riveted(4) + vseam(20, 60, 100)
    lathe(b, C, [(22, 35), (22, 41)], 16, sh)
    lathe(b, C, [(24, 41), (27, 43), (27, 50), (24, 52)], 16, [fill("iron", -.4), fill("iron", .4) + slots((0,) * 21 + (-1.6, .6), "v") + bolts(y=1, pitch=5) + bolts(y=5, pitch=5), fill("iron", .8)])     # wind belt
    ring(b, C, 24.5, 21, 41, fill("iron", -1.2), end=0), ring(b, C, 24.5, 21, 52, fill("iron", .3)), ring(b, C, 20.5, 17, 73, fill("iron", -1.4), end=0)
    lathe(b, C, [(22, 52), (18, 74)], 16, fill("oxide", .1) + bolts(y=2, pitch=4) + hseam(11) + bolts(y=9, pitch=4) + bolts(y=13, pitch=4) + vseam(16, 48, 80, 112) + smudge(64, -4, 200, 15, -1.6) + bars(1, 62, 12, 3, 7))
    # charging throat: a cast ring worn bright, lined in brick, the fire a man's arm below the lip
    lathe(b, C, [(20, 73), (21, 76), (21, 80), (19, 82)], 16, [fill("iron", -.4), fill("iron", .5) + bolts(y=1, pitch=5, d=1.6), fill("iron", 1.2)], core=False)
    ring(b, C, 19.2, 13.3, 82, fill("iron", 1.2) + smudge(20, 20, 17, 17, -1.6))
    lathe(b, C, [(14, 71), (14, 82)], 16, brick() + smudge(40, 14, 80, 13, 1), inward=True, core=False)
    ring(b, C, 15, 0, 72, eye())
    # tuyere elbows down from the wind belt, on the diagonals and out of the way
    for x, z in ((14, 14), (45, 14), (14, 45), (45, 45)):
        b.box((x, 33, z), (x + 5, 46, z + 5), fill("iron", .2) + bolts(y=2, pitch=3), up=fill("iron", .6))
    # the blower, on the north-west pier: fan casing and its trunk
    b.box((5, 31, 6), (14, 33, 18), fill("iron", 0))
    hcyl(b, "x", (39, 12), 7, 5, 12, lambda a: ("oxide", .8 if a in (0, 6) else .2), (fill("oxide", .2) + bolts(y=2, pitch=4), fill("oxide", .2)), n=8)
    b.box((12, 42, 9), (20, 48, 15), fill("iron", .4), up=fill("iron", .6))
    return m


def steel():
    m = Model("steel-furnace", (2, 2), "none", res=32, contact=0)
    b = m.part("body")
    C = (32, 32)
    b.box((1, 0, 1), (63, 4, 63), fill("concrete", -.4), up=fill("concrete", -.1) + smudge(31, 31, 34, 34, -1))
    p = fill("oxide", .1) + bead(.6, 2) + bolts(y=4, pitch=4, start=4) + bolts(y=-5, pitch=4, start=4)
    for x in (3, 45):                                           # corner piers in cast iron, painted
        for z in (3, 45):
            b.box((x, 4, z), (x + 16, 30, z + 16), p, side=p + cored(5, 8, 6, 10), up=fill("oxide", .1) + bolts(y=2, pitch=11), )
    for s, (lo, hi) in around(64, (19, 4, 40), (45, 30, 56)).items():
        b.box(lo, hi, None, only=(s, "up"), up=fill("iron", .2), **{s: fill("iron", .2) + arch(15, 19, blaze(.6, 3.8), "steel", -.8) + bolts(y=1, pitch=5)})
    for s, (lo, hi) in around(64, (22, 4, 56), (42, 7, 62)).items():
        b.box(lo, hi, fill("iron", .3) + bolts(y=1, pitch=5), up=fill("iron", -.5) + smudge(10, 3, 9, 4, 1.4) if s in ("north", "south") else fill("iron", -.5) + smudge(3, 10, 4, 9, 1.4))
    hoop(b, C, 18, 28, 30, 35, fill("iron", .5) + bolts(y=2, pitch=5, d=1.6), fill("iron", .3) + bolts(y=3, pitch=7), fill("iron", -1))
    ox = fill("oxide", .1)
    lathe(b, C, [(23, 35), (23, 72)], 16, ox + riveted(4) + vseam(18, 54, 90, 126) + hseam(21) + bolts(y=19, pitch=4) + bolts(y=24, pitch=4) + bars(2, 68, 24, 3, 9) + run(30, 22, 12) + run(104, 22, 13))
    lathe(b, C, [(25, 43), (28, 45), (28, 52), (25, 54)], 16, [fill("iron", -.4), ox + vseam(24, 72, 120) + bolts(y=1, pitch=5) + bolts(y=5, pitch=5), fill("oxide", .5)], core=False)
    ring(b, C, 25.5, 22, 43, fill("iron", -1.2), end=0), ring(b, C, 25.5, 22, 54, fill("iron", .3))
    lathe(b, C, [(23, 72), (19, 80)], 16, ox + bolts(y=1, pitch=4) + smudge(64, 0, 200, 9, -1.4), core=False)
    lathe(b, C, [(21, 79), (22, 82), (22, 87), (20, 89)], 16, [fill("iron", -.4), fill("iron", .5) + bolts(y=1, pitch=5, d=1.6), fill("iron", 1.2)], core=False)
    ring(b, C, 21.5, 18, 79, fill("iron", -1.4), end=0), ring(b, C, 20.2, 14.3, 89, fill("iron", 1.1) + smudge(21, 21, 18, 18, -1.6))
    lathe(b, C, [(15, 78), (15, 89)], 16, brick() + smudge(40, 14, 90, 13, 1), inward=True, core=False)
    ring(b, C, 16, 0, 79, eye())
    for x, z in ((12, 12), (46, 12), (12, 46), (46, 46)):      # four blast pipes down to the tuyeres
        b.box((x, 30, z), (x + 6, 50, z + 6), fill("iron", .3) + hseam(6), up=fill("iron", .6))
    return m


SPOTS = [(48, 36), (37, 55), (59, 55)]


def electric():
    m = Model("electric-furnace", (3, 3), "none", res=32, contact=0)
    b = m.part("body")
    C = (48, 48)
    ch = fill("char", .3)
    b.box((1, 0, 1), (95, 4, 95), fill("concrete", -.3), up=fill("concrete", 0) + vseam(46) + hseam(46))
    # hearth storey: welded casing, four corner piers, a tap arch in every side
    for x in (4, 70):
        for z in (4, 70):
            p = fill("oxide", .3)
            sd = p + hseam(4, 34) + louvre(5, 9, 12, 12) + light(5, 25, 5, 3, "cold", 5) + light(12, 25, 5, 3, "cold", 5)
            b.box((x, 4, z), (x + 22, 44, z + 22), p, side=sd, up=fill("oxide", .55) + bolts(y=2, pitch=17) + bolts(y=-3, pitch=17))
            b.box((x - 1, 4, z - 1), (x + 23, 8, z + 23), fill("graphite", .8))
    for s, (lo, hi) in around(96, (26, 4, 48), (70, 32, 84)).items():
        b.box(lo, hi, None, only=(s, "up"), up=fill("char", .2), **{s: fill("char", .3) + arch(22, 22, blaze(.6, 3.7), "steel", -.2, 4) + bolts(y=2, pitch=6) + light(3, 12, 3, 2, "amber", 0)})
    for s, (lo, hi) in around(96, (36, 4, 84), (60, 9, 93)).items():
        cx, cz = (hi[0] - lo[0]) / 2, (hi[2] - lo[2]) / 2
        b.box(lo, hi, ch, up=fill("iron", -.4) + smudge(cx, cz, 9 if cx > cz else 5, 9 if cz > cx else 5, 1.4), **{s: hazard(0, 0, 24, 5)})
    # shell: one rolled plate, two water jackets, tier bars to every side
    sh = fill("oxide", .4) + hseam(3) + vseam(16, 80, 144, 208, y0=3) + bars(3, 108, 7, 3, 10)
    for q in (0, 64, 192):
        sh = sh + bars(3, q + 45, 7, 3, 10)
    lathe(b, C, [(38, 30), (38, 54)], 16, sh)
    lathe(b, C, [(39, 32), (40, 33), (40, 37), (39, 38)], 16, [fill("char", 0), brushed(-.8, "h"), fill("char", 1)], core=False)
    ring(b, C, 39.5, 37, 32, fill("char", -1.2), end=0), ring(b, C, 39.5, 37, 38, fill("char", .4)), ring(b, C, 40, 37, 54, fill("char", -1.2), end=0)
    lathe(b, C, [(40, 54), (40, 60)], 16, brushed(-.5, "h") + bolts(y=3, pitch=7, d=1.4), cap=fill("char", .8) + smudge(40, 40, 38, 38, -1))
    # refractory roof: a low cone, open at its heart where the arcs burn
    lathe(b, C, [(37, 60), (24, 68)], 16, brick() + smudge(100, 12, 300, 10, -1))
    ring(b, C, 24, 20.3, 68, fill("char", .6))
    lathe(b, C, [(21, 62), (21, 68)], 16, brick() + shade(0, 0, 300, 9, .8), inward=True, core=False)
    ring(b, C, 22, 0, 63, eye([(x - 26, z - 26) for x, z in SPOTS], 5))
    # the crown: four posts and a box ring, clear of the shell all round
    ox = fill("oxide", .3)
    for x in (8, 78):
        for z in (8, 78):
            b.box((x, 44, z), (x + 10, 102, z + 10), ox + hseam(28) + shade(4, 3, 2, 50, -1), up=ox)
            b.box((x - 1, 44, z - 1), (x + 11, 47, z + 11), fill("char", .6) + bolts(y=1, pitch=4))
    bm = ox + hseam(2, -3)
    for s, (lo, hi) in around(96, (6, 102, 78), (90, 114, 90)).items():
        bb = Paint(lambda f: (bm + vseam(26, 58) + maker("F3", None, 2) if f.w > 20 else bm)(f))
        ox = fill("oxide", .05)
        b.box(lo, hi, bb, up=ox + bolts(y=2, pitch=8) + bolts(y=-3, pitch=8) if s in ("north", "south") else ox, down=fill("oxide", -1) + light(None, 5, 40, 2, "sodium", 1) if s in ("north", "south") else fill("oxide", -1))
    for z in (32, 54):                                          # bus beams carry the holders across the ring
        b.box((18, 104, z - 3), (78, 110, z + 3), fill("copper", -.4), up=fill("copper", 0) + bolts(y=2, pitch=6))
    b.box((44, 103, 30), (52, 109, 57), fill("copper", -.6))
    for i, (x, z) in enumerate(SPOTS):
        e = m.part("electrode%d" % i, anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=(5, -6, 7)[i], rate=(1, 2, 1.5)[i], wave="tri"))
        hot = Paint(lambda f: [f.set(a, j, ("fire", (0, 0, 1, 1, 2, 2, 3, 3)[j - f.h + 8], 1)) for j in range(f.h - 8, f.h) for a in range(f.w) if h01(a, j, 2) > (.5 if j < f.h - 6 else 0)] and None)
        vcyl(e, (x, z), 5, 58, 124, fill("graphite", 1.1) + hseam(20, 41) + hot, fill("graphite", 1.7), n=8)
        e.box((x - 8, 92, z - 8), (x + 8, 100, z + 8), brushed(-.7, "h") + bolts(y=3, pitch=5), up=brushed(-.2))
    return m


def models():
    return [stone(), steel(), electric()]

"""Furnaces: one idea in three eras. A round shaft on a square hearth, a glowing
mouth in the middle of all four sides, and the charge glowing at the top.
1 is a stone and brick blast furnace of the charcoal age, 2 a riveted hot-blast
cupola, 3 a submerged-arc smelter. Inserters reach every side of each."""
import math
from kit import anim
from kit.paint import Paint, hash_
from painters import (T, bars, boltline, boltrow, brick, brushed, disc, fins, flat, gauge, grating, lamp, louvre, panel, plate, px, recess, rubbed, seam, slab, spangle, stiff, stone,
                      text, tone, warning, weld)
from parts import drum, machine, pipe
from rounds import bar, cone, core, cut_round, ringplate, shell, strut

SIDES4 = ("north", "south", "east", "west")


def each(c, r0, r1, half, y0, y1):
    """The same box on all four sides of a square plan: r0 to r1 out from the middle, `half` to each side."""
    x, z = c
    return (("south", (x - half, y0, z + r0), (x + half, y1, z + r1)), ("north", (x - half, y0, z - r1), (x + half, y1, z - r0)),
            ("east", (x + r0, y0, z - half), (x + r1, y1, z + half)), ("west", (x - r1, y0, z - half), (x - r0, y1, z + half)))


def fire(dim=0):
    """Looking into the hearth: white at the bed, orange above, soot-dark brick at the crown."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = (y + 1) / f.h - .34 * abs(x + .5 - f.w / 2) / (f.w / 2) + (hash_(x // 2, y // 2, 5) % 7 - 3) * .05 - dim
                f.set(x, y, ("fire", 3, 1) if k > .84 else ("fire", 2, 1) if k > .66 else ("fire", 1, 1) if k > .44 else ("fire", 0, 1) if k > .27 else ("ember", 1, 1) if k > .1 else ("ember", 0, 1))
    return Paint(fn)


def charge(r, hot=0, seed=0):
    """The burden from above: dark lumps with fire in the gaps, hottest in the middle."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                q = 1 - math.hypot(x + .5 - c, y + .5 - c) / r
                h = hash_((x + (y // 3) % 2) // 3, y // 3, 11 + seed) % 9 / 9
                e = hash_(x, y, 12 + seed) % 5 / 10
                k = q * .9 + h * .75 + e + hot
                f.set(x, y, ("fire", 2, 1) if k > 1.55 else ("fire", 1, 1) if k > 1.3 else ("fire", 0, 1) if k > 1.02 else ("ember", 2, 1) if k > .8 else ("ember", 1, 1) if k > .6 else ("ember", 0, 1))
    return Paint(fn)


def soot(y0, n, d=-2.6, up=True):
    """Smoke-blackened from a height, fading as it climbs."""
    def fn(f):
        for j in range(f.h):
            k = (y0 - j) / n if up else (j - y0) / n
            if 0 <= k < 1:
                for x in range(f.w):
                    f.step(x, j, d * (1 - k) * (.7 + (hash_(x // 2, 3) % 4) * .15))
    return Paint(fn)


def stone_furnace():
    m = machine("stone-furnace", (2, 2), pose={"work": .3})
    b = m.part("body")
    C = (32, 32)
    iron, st = flat("cast", .4), stone(0, 6)
    # footing and a hearth of dressed rubble, open on four sides
    b.box((1, 0, 1), (63, 3, 63), stone(-.3, 4, 3), up=stone(-.4, 9, 5) + tone(20, 0, 24, 62, -.8) + tone(0, 20, 62, 24, -.8))
    b.box((16, 3, 16), (48, 27, 48), None, **{d: fire(.02) + soot(3, 5, -1, False) for d in SIDES4}, only=SIDES4)
    for x in (8, 41):
        for z in (8, 41):
            b.box((x, 3, z), (x + 15, 28, z + 15), stone(.3, 6, x + z), up=flat("stone", 1))
    for d, lo, hi in each(C, 14, 23, 9, 20, 28):                                        # lintels: a cast plate under two courses
        b.box(lo, hi, stone(.2, 4, 9) + soot(7, 6), up=flat("stone", 1), down=flat("stone", -2))
    for d, lo, hi in each(C, 21, 25, 11, 18, 21):
        b.box(lo, hi, iron, side=iron + boltline(1, 18, 2))
    for d, lo, hi in each(C, 16, 24, 9, 3, 5):                                          # hearth sills, ash and clinker on them
        b.box(lo, hi, flat("cast", -.6), up=Paint(lambda f: [f.set(x, y, ("ember", hash_(x // 2, y // 2, 4) % 3, 1) if hash_(x // 2, y // 2, 6) % 3 == 0 else T("cast", -1.5)) for y in range(f.h) for x in range(f.w)] and None))
    # brick stack, battered in, hooped with iron
    prof = lambda y: 22.5 - (y - 28) * .235                                                 # noqa: E731
    b.box((9, 28, 9), (55, 30, 55), stone(.4, 2, 1), up=stone(.6, 9, 8))
    cone(b, C, prof(30), prof(66), 30, 66, bricks(.5) + soot(0, 16, -3, False), n=16)
    for y in (36, 47, 58):
        r = prof(y) + .7
        cone(b, C, r, r - .5, y, y + 2, flat("cast", 1.2) + tone(0, 1, 99, 1, -1), n=16, solid=False, over=.2)
    # the mouth: a cast collar round the glowing charge
    drum(b, (32, 66, 32), 17, 5, flat("cast", .3) + boltline(2, 3, 1, 1.4), sides=16, proxy=False)
    ringplate(b, C, 17, 10.8, 71, flat("cast", .9)), ringplate(b, C, 17, 11, 67, None, under=flat("cast", -1))
    shell(b, (32, 0, 32), "y", [(12, 64), (12, 71)], 16, None, flat("cast", -1) + tone(0, 3, 9, 9, -1))
    ringplate(b, C, 12, 0, 66, charge(12, .12), sides=16)
    core(b, C, 15, 60, 65)
    # tie rods through the stonework, and the tuyere pipe coming in at one corner
    for d, lo, hi in each(C, 24, 25, 24, 23, 24):
        b.box(lo, hi, flat("cast", .8), only=(d, "up", "down")).nochip = True
    for x in (11, 50):
        for z, s in ((7, 0), (56, 1)):
            b.box((x, 21, z), (x + 3, 26, z + 1), flat("cast", 1))
    for z in (11, 50):
        for x in (7, 56):
            b.box((x, 21, z), (x + 1, 26, z + 3), flat("cast", 1))
    return m


def bricks(d=0):
    """A battered brick stack: every fourth course a header course, half of them sooted."""
    def fn(f):
        for y in range(f.h):
            r = (f.h - 1 - y) // 2
            for x in range(f.w):
                q = (hash_((x + r * 2) // 4, r, f.w) % 7 - 3) * .5 - (1.5 if (f.h - 1 - y) % 2 == 0 and r % 2 == 0 else 0)
                f.set(x, y, T("brick", d + q))
    return Paint(fn)


def rivets(d=0):
    return flat("oxide", d) + boltline(1, 3, 1, 1.3) + boltline(-3, 3, 1, 1.3)


def steel_furnace():
    m = machine("steel-furnace", (2, 2), pose={"work": .3})
    b = m.part("body")
    C = (32, 32)
    iron, dark, red = flat("cast", .4), flat("charcoal"), flat("oxide")
    b.box((1, 0, 1), (63, 3, 63), flat("concrete", -.6), up=slab(2, [(32, 56, 16, 1.6), (32, 8, 16, 1.6), (56, 32, 16, 1.6), (8, 32, 16, 1.6)]))
    # hearth: cast plates between four stanchions
    b.box((15, 3, 15), (49, 26, 49), None, **{d: fire(0) for d in SIDES4}, only=SIDES4)
    for x in (9, 42):
        for z in (9, 42):
            p = iron + seam(ys=(12,), d=-1) + boltrow(2, 2, 4, 0, 6, 1.4) + boltrow(-3, 2, 4, 0, 6, 1.4)
            b.box((x, 3, z), (x + 13, 28, z + 13), p, up=iron)
            b.box((x - 1, 3, z - 1), (x + 14, 5, z + 14), iron)
    for d, lo, hi in each(C, 14, 24, 10, 19, 28):
        b.box(lo, hi, iron + boltline(1, 5, 2) + tone(0, 6, 99, 3, -1.4), up=iron, down=flat("cast", -2))
    for d, lo, hi in each(C, 17, 25, 8, 3, 6):                                          # tapping lip
        b.box(lo, hi, iron, up=Paint(lambda f: [f.set(x, y, ("ember", 1 + hash_(x, y) % 2, 1) if min(x, f.w - 1 - x) > 5 or min(y, f.h - 1 - y) > 5 else T("cast", -.4)) for y in range(f.h) for x in range(f.w)] and None))
    b.box((8, 28, 8), (56, 31, 56), dark, side=dark + boltline(1, 6), up=flat("charcoal", .6))
    # riveted shaft in two strakes, wind belt and its four tuyere legs
    strake = red + boltline(1, 3, 1, 1.3) + boltline(19, 3, 1, 1.3) + weld(ys=(20,)) + boltline(22, 3, 1, 1.3) + soot(16, 16, -2.2, False)
    drum(b, (32, 31, 32), 20, 38, strake, sides=16, gloss=.8)
    wind = flat("galv", -1.6) + seam(xs=(0,), d=-1.2) + boltline(1, 3, 1, 1.2)
    drum(b, (32, 35, 32), 27, 8, wind, sides=16, proxy=False)
    ringplate(b, C, 27, 19, 43, flat("galv", -1.2), under=flat("galv", -2))
    core(b, C, 25, 36, 42)
    drum(b, (32, 66, 32), 21, 3, flat("cast", .8) + boltline(1, 3, 1, 1.2), sides=16, proxy=False)
    cone(b, C, 20.5, 14, 69, 78, red + soot(9, 9, -1), n=16, seam=True)
    # throat ring with glowing charge, and the lid swung clear on its davit
    drum(b, (32, 78, 32), 15, 4, dark + boltline(1, 3, 1), sides=16, proxy=False)
    ringplate(b, C, 15, 9.8, 82, flat("charcoal", 1)), ringplate(b, C, 15, 11, 79, None, under=flat("charcoal", -1)), ringplate(b, C, 21, 17, 67, None, under=flat("cast", -1))
    shell(b, (32, 0, 32), "y", [(11, 76), (11, 82)], 16, None, flat("cast", -1.4))
    ringplate(b, C, 11, 0, 78, charge(11, .25, 3))
    # blast main up one corner, platework number, ladder
    for d, lo, hi in each(C, 20, 21, 5, 48, 57):
        b.box(lo, hi, flat("oxide", .4), only=(d,), **{d: flat("oxide", .4) + bars(2, None, 1, 3, 7)}).nochip = True
    pipe(b, [(53, 3, 5), (53, 39, 5), (53, 39, 13), (50, 39, 13)], "galv", 3, -1.2)
    return m


def clean(m, d=0, joint=0):
    return flat(m, d) + (seam(xs=(0,), d=-1) if joint else flat(m, d))


def electric_furnace():
    m = machine("electric-furnace", (3, 3), pose={"work": .3})
    b = m.part("body")
    C = (48, 48)
    red, g, st = flat("oxide", .4), flat("graphite", 1), brushed("stainless", -.4)
    b.box((1, 0, 1), (95, 3, 95), flat("graphite", -1), up=flat("graphite", 0) + seam(xs=(31, 62), ys=(31, 62), d=-1.2))
    b.box((4, 3, 4), (92, 8, 92), g, side=g + tone(0, -1, 99, 1, -2) + seam(xs=(30, 58), d=-1), up=flat("graphite", 1.2) + seam(xs=(29, 58), ys=(29, 58), d=-1))
    # hearth: four launders glowing out of a square refractory casing
    b.box((22, 8, 22), (74, 24, 74), None, **{d: fire(-.04) for d in SIDES4}, only=SIDES4)
    for x in (16, 58):
        for z in (16, 58):
            b.box((x, 8, z), (x + 22, 28, z + 22), g, side=g + seam(ys=(6,), d=-1), up=g)
    for d, lo, hi in each(C, 24, 33, 10, 19, 28):
        b.box(lo, hi, g, side=g, down=flat("graphite", -1))
        s = (lo[0], 18, lo[2]), (hi[0], 20, hi[2])
    for d, lo, hi in each(C, 32, 34, 12, 18, 20):
        b.box(lo, hi, brushed("stainless", .2, True))
    for d, lo, hi in each(C, 24, 44, 8, 8, 12):                                         # launders
        def run(f, along=d in ("north", "south")):
            for y in range(f.h):
                for x in range(f.w):
                    k = abs((x if along else y) + .5 - (f.w if along else f.h) / 2)
                    f.set(x, y, ("fire", 2, 1) if k < 1.6 else ("fire", 1, 1) if k < 3 else ("ember", 1, 1) if k < 4 else T("graphite", 1.6))
        b.box(lo, hi, g, up=Paint(run), side=g + tone(0, 0, 99, 1, 1))
    # shell: a flanged ring, clean red panels, a glowing gap, and the hood over it
    drum(b, (48, 28, 48), 36, 3, brushed("stainless", -.2, True), sides=16, cap=flat("stainless", -.4), ends=(2, 1))
    shellp = red + seam(xs=(0,), ys=(9,), d=-1.1) + px(3, 13, "graphite", 1, 7, 2)
    drum(b, (48, 31, 48), 34, 22, shellp, sides=16, gloss=1)
    drum(b, (48, 53, 48), 35, 2, brushed("stainless", 0, True), sides=16, proxy=False)
    ringplate(b, C, 35, 24, 55, Paint(lambda f: [f.set(x, y, T("stainless", 0) if math.hypot(x - 34.5, y - 34.5) > 31.5 else ("fire", 0 if math.hypot(x - 34.5, y - 34.5) > 29 else 1, 1)) for y in range(f.h) for x in range(f.w)] and None))
    drum(b, (48, 53, 48), 26, 7, Paint(lambda f: [f.set(x, y, ("fire", 2 if y > 3 else 1, 1)) for y in range(f.h) for x in range(f.w)] and None), sides=16, proxy=False)
    for i in range(8):                                                                  # hood posts
        a = math.tau * (i + .5) / 8
        x, z = round(48 + 31 * math.sin(a)), round(48 + 31 * math.cos(a))
        b.box((x - 1, 54, z - 1), (x + 1, 61, z + 1), flat("stainless", -.6), only=SIDES4)
    ringplate(b, C, 35, 24, 60, None, under=flat("graphite", -.6))
    drum(b, (48, 59, 48), 35, 4, brushed("stainless", .1, True), sides=16, proxy=False)
    cone(b, C, 35, 21, 63, 76, red, n=16)
    for k, d in enumerate(SIDES4):
        pass
    drum(b, (48, 76, 48), 21, 3, brushed("stainless", .2, True), sides=16, proxy=False)
    core(b, C, 19, 70, 76)
    P = [(48 + 10.5 * math.sin(math.tau * i / 3), 48 + 10.5 * math.cos(math.tau * i / 3)) for i in range(3)]
    P = [(round(x), round(z)) for x, z in P]

    def top(f):
        for y in range(f.h):
            for x in range(f.w):
                q = min(math.hypot(x + .5 - f.w / 2 - (px_ - 48), y + .5 - f.h / 2 - (pz - 48)) for px_, pz in P)
                r = math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2)
                f.set(x, y, ("fire", 2, 1) if q < 7 else ("fire", 1, 1) if q < 8 else T("graphite", 1.6) if r < 18.6 else T("stainless", .4))
    ringplate(b, C, 21, 0, 79, Paint(top))
    # three electrodes, graphite in stainless clamps, slipping slowly as they burn
    for i, (x, z) in enumerate(P):
        e = m.part("electrode%d" % i, anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=4, rate=1, offset=i, wave="tri"))
        drum(e, (x, 74, z), 6, 40, flat("rubber", 1.6) + seam(ys=(24,), d=-1.4) + Paint(lambda f: [f.set(q, f.h - 9 + k, ("ember", 2 - k // 3, 1)) for k in range(4) for q in range(f.w) if hash_(q, k, 2) % 4] and None), sides=8, cap=flat("rubber", 2.4) + px(None, None, "rubber", 0, 4, 4), gloss=.9)
        drum(e, (x, 92, z), 8, 7, brushed("stainless", 0, True) + seam(ys=(3,), d=-1.2), sides=8, cap=brushed("stainless", .4), proxy=False, ends=(2, 1))
    # power modules on the four corners, each cabled into the ring main under the hood
    for i, (x, z) in enumerate(((4, 4), (76, 4), (4, 76), (76, 76))):
        w = flat("graphite", 2)
        X, Z = (x, x + 16), (z, z + 16)
        door = w + panel(1, 3, 14, 24, .2, "r") + louvre(4, 18, 8, 6) + lamp(4, 6, "go") + lamp(7, 6, "cold", 5, 5, 2)
        b.box((x, 8, z), (x + 16, 38, z + 16), w, side=w, up=flat("graphite", 2.4), **{("south" if z > 40 else "north"): door, ("east" if x > 40 else "west"): w + panel(1, 3, 14, 24, .2, "r") + bars(3, 3, 6, 2, 8)})
        b.box((x, 38, z), (x + 16, 40, z + 16), brushed("stainless", -.4, True), up=brushed("stainless", 0) + px(3, 3, "graphite", 1, 10, 10))
        cx, cz = x + 8, z + 8
        ux, uz = (1 if x < 40 else -1), (1 if z < 40 else -1)
        for o in (-2, 2):
            p = (cx + o, 40, cz - o * ux * uz)
            strut(b, p, (p[0], 56, p[2]), bar("rubber", 2), 2)
            strut(b, (p[0], 56, p[2]), (p[0] + 14 * ux, 62, p[2] + 14 * uz), bar("rubber", 2), 2)
    return m


def models():
    return [stone_furnace(), steel_furnace(), electric_furnace()]

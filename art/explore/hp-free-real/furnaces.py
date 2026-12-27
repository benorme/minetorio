"""Furnaces. Stone: a reverberatory furnace of brick on a rubble base, held
together the way they were, by iron buckstays and tie rods, with a square
stack. Electric: a three-phase arc furnace on its tilting platform, with mast,
arms, water-cooled cables, transformer vault and fume elbow."""
import math
from kit import anim
from kit.paint import Paint, emit, hash_
from painters import (T, bars, boltline, boltrow, brick, chequer, disc, fins, flat, gauge, grating, hazard, ibeam, lamp, louvre, panel, plate, px,
                      recess, rubbed, seam, slab, spangle, stiff, stone, text, tone, warning, weld)
from parts import climb, drum, machine, motor, pipe, rail


def fire(bright=0):
    """Looking into a charge: pale in the middle, deep orange at the walls, dark lumps along the floor."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = 1 - math.hypot((x + .5 - f.w / 2) / (f.w * .62), (y + .5 - f.h * .55) / (f.h * .75))
                q = k * 3.6 + bright + (hash_(x // 2, y // 2, 4) % 5 - 2) * .22
                t = ("ember", 1) if q < .1 else ("ember", 2) if q < .6 else ("fire", max(0, min(3, int(q - .6))))
                if y >= f.h - 2 and hash_(x // 2, 9) % 3:
                    t = ("ember", 0)
                f.set(x, y, (*t, 1))
    return Paint(fn)


def soot(x, y, w, h, d=-2.4):
    """Smoke stain climbing from an opening: strongest at the foot, ragged at the top."""
    def fn(f):
        X = x if x is not None else (f.w - w) // 2
        for j in range(h):
            for i in range(w):
                e = abs(i - w / 2 + .5) / (w / 2)
                q = (j / h) * 1.25 - e * .6 + (hash_((X + i) // 2, (y + j) // 4, 3) % 5 - 2) * .08
                if q > 0:
                    f.step(X + i, y + j, d * min(1, q))
    return Paint(fn)


def stone_furnace():
    m = machine("stone-furnace", (2, 2), pose={"work": .3})
    b = m.part("body")
    iron, red = flat("cast"), flat("oxide")
    # rubble base with a dressed top course
    b.box((2, 0, 2), (62, 14, 62), stone(0, 7, 1), up=flat("stone", .3) + seam(xs=(14, 31, 47), ys=(13, 30, 46), d=-1.6))
    b.box((4, 14, 4), (60, 20, 58), stone(.4, 6, 5), up=flat("stone", .4) + seam(xs=(19, 38), ys=(17, 37), d=-1.4))
    # brick chamber, south wall thick round the mouth
    bk = brick(0, 1)
    b.box((8, 20, 8), (56, 48, 50), bk, up=brick(-.3, 3))
    b.box((8, 20, 50), (22, 48, 54), bk), b.box((42, 20, 50), (56, 48, 54), bk)
    b.box((22, 38, 50), (42, 48, 54), bk, south=bk + soot(None, 0, 20, 10))
    b.box((22, 20, 50), (42, 22, 56), flat("cast", .5), up=flat("cast", .3))                       # sill
    b.box((22, 22, 49), (42, 38, 50), fire(.1), only=("south",))
    # cast mouth frame painted red lead, with the door swung open on its hinges
    fr = red + boltline(1, 5, 2, 1.8)
    b.box((19, 20, 54), (23, 41, 56), red), b.box((41, 20, 54), (45, 41, 56), red), b.box((19, 38, 54), (45, 43, 56), fr)
    b.box((45, 21, 55), (47, 38, 63), red, east=red + stiff((3,), 2) + boltrow(1, 2, 3, 0, 6), west=flat("rust", -.6))
    b.box((46, 24, 54), (47, 26, 56), iron), b.box((46, 33, 54), (47, 35, 56), iron)
    # crown of the furnace: a flat brick arch between the skews
    b.box((9, 48, 13), (55, 51, 49), brick(-.2, 4)), b.box((9, 51, 19), (55, 53, 43), brick(-.2, 5))
    # buckstays: paired iron posts up every wall, tied across the top by rods
    stay = ibeam("cast", .4, True)
    for x in (12, 30, 48):
        for z in (5, 54 if x != 30 else None):
            if z is not None:
                b.box((x, 14, z), (x + 4, 56, z + 3), stay)
        b.box((x + 1, 53, 7), (x + 2, 54, 55 if x != 30 else 50), flat("steel", -1.6)).nochip = True
    b.box((30, 43, 54), (34, 56, 57), stay)
    for z in (12, 28, 44):
        for x in (5, 56):
            b.box((x, 14, z), (x + 3, 56, z + 4), stay)
        b.box((7, 54, z + 1), (57, 55, z + 2), flat("steel", -1.8)).nochip = True
    for y in (28, 40):                                                                                      # waling irons
        b.box((55, y, 9), (57, y + 2, 52), flat("cast", .6)).nochip = True
        b.box((7, y, 9), (9, y + 2, 52), flat("cast", .6)).nochip = True
    # stack, banded with iron, black at the lip
    st = brick(0, 7) + soot(0, 0, 18, 30, -2.6)
    b.box((13, 48, 11), (33, 58, 31), brick(0, 6))
    b.box((14, 58, 12), (32, 106, 30), st, up=flat("brick", -3))
    for y in (62, 78, 94):
        b.box((13, y, 11), (33, y + 2, 31), flat("cast", .3), up=flat("cast", .6))
    flue = Paint(lambda f: [f.set(x, y, (("ember", 0, 1) if 7 < x < 12 and 7 < y < 12 else ("ink", 0)) if 3 < x < 16 and 3 < y < 16 else T("brick", -1.2 - (hash_(x // 4, y // 4, 6) % 3) * .5)) for y in range(f.h) for x in range(f.w)] and None)
    b.box((13, 104, 11), (33, 108, 31), brick(-1.8, 8), up=flue)
    # charging hatch in the crown, painted; the tier bar is on it
    b.box((36, 53, 22), (52, 56, 40), red, up=red + bars(1, None, 4) + boltrow(1, 1, 5, 3, 0) + boltrow(1, -3, 5, 3, 0), side=red)
    b.box((42, 56, 36), (46, 58, 37), iron)
    # east: firebox door, blower and its trunking
    b.box((57, 22, 18), (59, 38, 34), iron, east=red + boltline(0, 5, 1) + panel(2, 2, 12, 12, 0, "r"))
    drum(b, (56, 12, 48), 6, 5, red, axis="x", sides=12, cap=red + px(None, None, "ink", 0, 5, 5) + px(None, None, "steel", 0, 2, 2))      # fan casing
    b.box((56, 14, 36), (61, 20, 48), red)
    motor(b, (52, 5, 57), 3, 9, "x", "cast", .4)
    b.box((3, 14, 50), (9, 17, 60), flat("cast", .3))                                                          # iron bench, poker, tongs
    b.box((5, 17, 53), (6, 18, 60), rubbed("steel", -1))
    with b.rotated("x", -12, (10, 0, 61)):
        b.box((12, 2, 60), (13, 40, 61), flat("steel", -1.6)).nochip = True
        b.box((15, 2, 60), (16, 36, 61), flat("steel", -2)).nochip = True
    return m


def electric_furnace():
    m = machine("electric-furnace", pose={"work": .3})
    b = m.part("body")
    red, dark, iron = flat("oxide"), flat("charcoal"), flat("cast")
    cx, cz = 46, 54
    b.box((0, 0, 0), (96, 3, 96), flat("concrete", -.6), up=slab(3, [(46, 80, 44, 2.6), (46, 40, 40, 2)]) + seam(xs=(48,), ys=(20,), d=-1))
    # tilting platform on its rockers
    for z in (30, 72):
        b.box((14, 3, z), (78, 8, z + 8), iron, south=ibeam("cast", .2), north=ibeam("cast", .2))
        b.box((22, 8, z + 1), (70, 13, z + 7), flat("cast", .5), up=flat("cast", 1), south=flat("cast", .5) + boltline(1, 6))
    b.box((10, 13, 20), (84, 19, 88), dark, side=ibeam("charcoal", .2, every=14), south=ibeam("charcoal", .2, every=14) + hazard(24, 1, 26, 4), up=chequer("charcoal", -.4))
    # shell: bottom plate, bolted flange, water-cooled panels, top ring
    low = flat("cast", .5) + weld(xs=(1,)) + tone(0, 6, 99, 6, -.6)
    drum(b, (cx, 19, cz), 30, 10, low, cap=flat("cast"))
    drum(b, (cx, 29, cz), 32, 3, red + boltrow(2, 1, 3, 4, 0, 2), cap=red, ends=(2, 1))
    tubes = Paint(lambda f: [f.set(x, y, T("steel", (-.6, -1.4, -3)[y % 3] - (1.2 if x == 0 else 0))) for y in range(f.h) for x in range(f.w)] and None)
    drum(b, (cx, 32, cz), 29, 15, tubes, cap=flat("cast"))
    ring = lambda q, x, y: (.8 if q > 28 else -.9 if int(q) in (27, 20) else 0) + (-1.2 if abs(math.atan2(y, x) * 8 / math.pi % 1 - .5) > .46 and 20 < q < 27 else 0)     # noqa: E731
    drum(b, (cx, 47, cz), 31, 4, flat("oxide", .4) + px(3, 1, "steel", -.8, 2, 2), cap=disc("oxide", 0, 31, ring), ends=(2, 1))
    drum(b, (cx, 51, cz), 22, 4, tubes, cap=disc("oxide", .2, 22, lambda q, x, y: -1.1 if int(q) % 4 == 0 else .2))
    hot = lambda q, x, y: -.6 if int(q) % 3 == 0 else 0           # noqa: E731
    drum(b, (cx, 55, cz), 13, 3, flat("brick", .3), sides=12, cap=disc("brick", .4, 13, hot) + Paint(lambda f: [f.set(x, y, ("ember", 1 if hash_(x, y) % 3 else 2, 1)) for a, c in ((13, 6), (6, 17), (19, 17)) for y in range(26) for x in range(26) if 3.6 < math.hypot(x + .5 - a, y + .5 - c) < 5.4] and None))
    # slag door to the south with the bath showing, spout and slag bib
    b.box((34, 19, 84), (39, 44, 89), red, south=red + boltrow(2, 3, 5, 0, 5)), b.box((53, 19, 84), (58, 44, 89), red, south=red + boltrow(2, 3, 5, 0, 5))
    b.box((34, 40, 84), (58, 48, 89), red, south=red + text("E-3", None, 1, d=-1))
    b.box((39, 19, 84), (53, 40, 85), fire(.2), only=("south",))
    b.box((39, 30, 87), (53, 40, 88), iron, south=iron + stiff((3, 9)) + soot(0, 0, 14, 10, -1.5))                    # door, half up
    b.box((45, 40, 88), (47, 52, 89), flat("steel", -1.2))
    b.box((38, 17, 86), (54, 21, 95), iron, up=Paint(lambda f: [f.set(x, y, ("ember", 1 + (hash_(x, y // 2) % 2), 1) if 5 <= x < 11 else T("cast", -.6)) for y in range(f.h) for x in range(f.w)] and None))
    b.box((40, 3, 90), (52, 5, 96), flat("cast", -1), up=Paint(lambda f: [f.set(x, y, ("ember", 0, 1) if hash_(x // 2, y // 2, 3) % 3 == 0 else T("cast", -1)) for y in range(f.h) for x in range(f.w)] and None))
    # operator's deck along the east with rail, stair and panel
    b.box((78, 17, 44), (94, 19, 94), dark, up=grating("galv", -1.2), side=ibeam("charcoal", .3))
    for z in (46, 89):
        b.box((90, 3, z), (93, 17, z + 3), dark)
    rail(b, (93, 19, 44), (94, 36, 94), "safety", -.8), rail(b, (80, 19, 93), (94, 36, 94), "safety", -.8)
    b.box((84, 19, 47), (92, 42, 53), flat("charcoal", 1), west=flat("charcoal", 1) + panel(1, 2, 5, 18), south=flat("charcoal", 1) + gauge(2, 2, 4) + lamp(2, 9, "amber") + lamp(5, 9, "go") + px(2, 12, "stencil", -1, 5, 2))
    for i in range(3):
        b.box((58 + i * 5, 3, 90), (63 + i * 5, 6 + i * 4, 95), dark, up=grating("galv", -1.2))
    # mast frame and transformer vault behind
    b.box((30, 3, 4), (66, 9, 18), iron)
    for x in (32, 44, 56):
        b.box((x, 9, 7), (x + 7, 72, 15), dark, side=dark + seam(ys=(20, 42), d=-1) + stiff((2,), 2))
    b.box((30, 62, 5), (65, 68, 17), dark, side=ibeam("charcoal", .4))
    vault = flat("oxide", -.4)
    vs = vault + panel(2, 14, 11, 36, 0, "r") + panel(13, 14, 11, 36, 0) + louvre(3, 40, 8, 7) + louvre(15, 40, 8, 7) + warning(5, 19) + bars(3, 4, 3)
    b.box((70, 3, 2), (95, 58, 30), vault, south=vs, east=vault + stiff((7, 18), 2) + louvre(10, 30, 7, 18) + bars(3, 9, 3), up=vault + bars(3, 4, 5) + seam(ys=(22,)))
    for x in (74, 81, 88):
        drum(b, (x, 58, 14), 2, 8, Paint(lambda f: [f.set(i, y, T("porcelain", (1.4, -.4, -2)[y % 3])) for y in range(f.h) for i in range(f.w)] and None), sides=8, cap=flat("copper", .5))
    # fume elbow: fourth hole, up, back over the masts and down
    duct = spangle(-1.2) + seam(ys=(8, 30, 52), d=-1.2)
    drum(b, (24, 53, 44), 8, 30, duct, sides=12, cap=flat("cast"))
    drum(b, (24, 58, 44), 9, 2, flat("cast", .5), sides=12, cap=flat("cast", .5))
    drum(b, (24, 86, 10), 8, 42, spangle(-1.2) + Paint(lambda f: [f.step(x, y, -1.4) for y in (6, 20, 34) for x in range(f.w)] and None), axis="z", sides=12, cap=flat("galv", -2) + boltrow(3, 3, 3, 5, 0))
    drum(b, (14, 3, 12), 8, 78, duct, sides=12, cap=flat("cast"))
    drum(b, (14, 24, 12), 9, 2, flat("cast", .5), sides=12, cap=flat("cast", .5))
    b.box((8, 80, 6), (30, 94, 18), spangle(-1.4), side=spangle(-1.4) + stiff((5, 16), 2))
    pipe(b, [(66, 5, 20), (80, 5, 20), (80, 5, 34)], "galv", 1, -.8)
    pipe(b, [(80, 14, 40), (80, 34, 40), (76, 34, 40)], "galv", 1, -.6)
    # three electrodes, each on its own arm
    for i, (ex, ez, mx) in enumerate(((cx, cz - 7, 48), (cx - 7, cz + 4, 36), (cx + 6, cz + 4, 60))):
        e = m.part("electrode%d" % i, anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=5, rate=2 + i, offset=-2, wave="tri"))
        drum(e, (ex, 48, ez), 4, 58, flat("rubber", 1.4) + seam(ys=(18, 38), d=-1.6) + Paint(lambda f: [f.set(x, f.h - 12 + k, ("ember", 2 - k // 3, 1)) for k in range(6) for x in range(f.w) if hash_(x, k, 2) % 4] and None), sides=8, cap=flat("rubber", 2) + px(None, None, "rubber", -.4, 4, 4), gloss=.8)
        lo = min(mx - 2, ex - 2)
        b2 = e
        b2.box((mx - 3, 72, 8), (mx + 3, 90, 14), rubbed("steel", -.8, True))                                 # mast head riding in its sleeve
        b2.box((ex - 6, 81, ez - 6), (ex + 6, 88, ez + 6), flat("charcoal", .4), up=flat("charcoal", .6) + boltrow(1, 1, 2, 9, 0), side=flat("charcoal", .3) + boltline(2, 4, 1))
        x0, x1 = (mx - 2, mx + 2)
        b2.box((x0, 84, 8), (x1, 90, ez - 5 if abs(mx - ex) < 7 else ez), rubbed("copper", -.4))
        if abs(mx - ex) >= 7:
            b2.box((min(x0, ex), 84, ez - 3), (max(x1, ex), 88, ez + 1), rubbed("copper", -.4))
    # water-cooled cables sagging from vault to arms
    hose = flat("rubber", 1.2)
    for i, x in enumerate((74, 81, 88)):
        tx, y = (60, 48, 36)[i], (72, 76, 80)[i]
        b.box((x - 1, 66, 13), (x + 1, y + 2, 15), hose).nochip = True
        b.box((x - 1, y, 5), (x + 1, y + 2, 13), hose).nochip = True
        b.box((tx - 1, y, 5), (x - 1, y + 2, 7), hose).nochip = True
        b.box((tx - 1, y + 2, 5), (tx + 1, 86, 8), hose).nochip = True
    return m


def models():
    return [stone_furnace(), electric_furnace()]

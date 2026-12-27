"""Furnaces: a masonry-based shaft kiln, then an electric arc furnace.
Dominant mass: the round oxide vessel; its mouth is to the south."""
from kit import Model, anim
from kit.paint import Paint, emit, hash_, rect
from fit import (ALL5, EW, NS, climb, deckplate, drum, floodlight, handwheel, jbox, lug, motor, rail, slab, tray, valve)
from painters import (T, at, bars, beam, boltrow, brushed, chequer, concrete, conduit, disc, door, finned, firebrick, flat, gauge, grating,
                      hazard, lamp, louvre, noise, plateplate, px, rivetrow, rows, sign, stonework, weld, words)


def soot(depth, cx=None):
    """Smoke staining below a top edge, thinning as it falls."""
    def fn(f):
        for y in range(min(f.h, depth)):
            for x in range(f.w):
                k = noise(x + 50, y / 3 + 9, 4, 12) + .9 * (1 - y / depth)
                if k > .95:
                    f.step(x, y, -2 if k > 1.3 else -1)
    return Paint(fn)


def bands(*ys):
    """Riveted strap bands round a shell."""
    def fn(f):
        for y in ys:
            for x in range(f.w):
                f.step(x, y, 1), f.step(x, y + 1, 1), f.step(x, y + 2, -1)
                if x % 3 == 1:
                    f.step(x, y, 1)
    return Paint(fn)


def stone():
    m = Model("stone-furnace", (2, 2), "none", pose={"work": .3}, res=32, contact=0)
    b = m.part("body")
    S = stonework()
    cope = flat("stone", 1) + Paint(lambda f: [f.step(x, y, -2) for y in range(f.h) for x in range(f.w) if (x + 4) % 14 == 0 or (y + 6) % 14 == 0])
    b.box((1, 0, 1), (63, 2, 63), flat("stone", -1), up=cope + px(20, 50, "dirt", -1, 24, 9) + px(26, 52, "graphite", 0, 13, 6))
    ox, iron = flat("oxide"), flat("cast")
    fire = firebrick(-1) + emit(rect(16, 9, 16, 7, "fire", 0) + rect(18, 12, 12, 4, "fire", 1) + rect(21, 14, 6, 2, "fire", 2))
    # hearth block built round the mouth, tied with iron
    b.box((6, 2, 6), (58, 28, 47), S, up=cope, south=S + at(18, 6, 16, 14, firebrick(-2) + emit(rect(0, 7, 16, 7, "fire", 0) + rect(1, 9, 14, 5, "fire", 1) + rect(4, 11, 8, 3, "fire", 2))))
    b.box((6, 2, 47), (24, 28, 56), S, up=cope, east=firebrick(0))
    b.box((40, 2, 47), (58, 28, 56), S, up=cope, west=firebrick(0))
    b.box((24, 2, 47), (40, 8, 56), S, up=firebrick(-1) + emit(rect(2, 1, 12, 2, "ember", 1)))
    b.box((24, 22, 47), (40, 28, 56), S, up=cope, down=firebrick(-1))
    b.box((22, 21, 56), (42, 24, 57), flat("cast", 1) + boltrow(1, 1, 4, 6))                                 # lintel
    for x in (10, 52):
        b.box((x, 2, 56), (x + 2, 28, 57), iron)                                                            # buckstays
    b.box((58, 14, 9), (59, 16, 53), iron)
    b.box((21, 2, 57), (43, 5, 62), flat("stone", 0), up=flat("stone", 1) + px(4, 1, "dirt", -1, 13, 3))     # hearth lip
    dr = iron + px(0, 3, "cast", 2, 99, 1) + px(0, 10, "cast", 2, 99, 1) + px(9, 6, "steel", 0, 2, 2)
    b.box((43, 6, 57), (44, 20, 62), iron, side=dr)                                                         # fire door, swung open
    b.box((49, 2, 57), (61, 9, 62), flat("timber"), up=flat("graphite", 0) + Paint(lambda f: [f.step(x, y, 1) for y in range(f.h) for x in range(f.w) if hash_(x, y, 3) % 3 == 0]))      # coal box
    b.box((15, 2, 59), (16, 30, 60), flat("steel", -1), rot=("z", 9, (15, 2, 59)), only=NS + EW, solid=False)   # rake
    # shaft: riveted iron shell in rings, drawn in to the stack
    shell = ox + bands(3, 19)
    drum(b, (32, 28, 30), 22, 26, shell, cap=disc("oxide", 1, rim=2))
    drum(b, (32, 54, 30), 17, 5, ox + bands(1), cap=disc("oxide", 1, rim=2))
    drum(b, (32, 59, 30), 12, 5, ox, cap=disc("cast", 0, rim=1))
    b.box((26, 33, 51), (38, 45, 54), iron, south=iron + bars(1, x=1, y=1, w=3, h=9) + plateplate(5, 2, 6, 4) + gauge(6, 7, 4))      # front plate with the tier bar
    drum(b, (32, 64, 30), 6, 30, flat("oxide", -1) + soot(20), cap=disc("cast", -2, rim=1), n=8)
    drum(b, (32, 86, 30), 8, 2, iron, cap=disc("cast", 0, rim=1), cap2=disc("cast", -1), n=8, core=False)
    b.box((30, 94, 28), (34, 95, 32), flat("ember", 0), up=emit(flat("ember", 0)), only=("up",))
    b.box((28, 60, 13), (36, 64, 14), flat("stencil", -1), solid=False, only=())
    # charging floor to the north, its ladder on the east, a hopper through the shell
    deckplate(b, (12, 46, 2), (61, 48, 18), "galv", "cast")
    for x in (14, 57):
        b.box((x, 28, 4), (x + 2, 46, 6), iron)
        b.box((x, 34, 5), (x + 2, 47, 7), iron, rot=("x", -30, (x + 1, 46, 6)))
    for q in (((12, 2), (61, 2)), ((12, 3), (12, 18))):
        rail(b, *q, 48, "charcoal", d=2, kick="cast")
    climb(b, 60, 7, 2, 48, "east", "charcoal")
    b.box((26, 48, 6), (38, 58, 15), iron, up=flat("graphite", 0) + Paint(lambda f: f.rect(0, 0, f.w, 1, T("cast", 1))))      # charging hopper
    # blast: fan and duct on the west, into a tuyere
    motor(b, (1, 6, 8), (6, 14, 20), "z", "cast", 1)
    b.box((1, 2, 9), (6, 6, 19), iron)
    drum(b, (1, 12, 28), 6, 5, flat("galv", -1), axis="x", cap2=disc("galv", -1, rim=1, inner=(3, "ink", 0)), n=8)
    b.box((2, 18, 25), (5, 34, 30), flat("galv", -1), only=ALL5), b.box((2, 34, 25), (12, 37, 30), flat("galv", -1), only=ALL5 + ("down",))
    return m


def electric():
    m = Model("electric-furnace", (3, 3), "none", pose={"work": .3}, res=32, contact=0)
    b = m.part("body")
    ox, dark = flat("oxide"), flat("charcoal")
    slab(b, 2, 2, 94, 94, 3, [(6, 8), (89, 50), (6, 60), (89, 88)])
    b.box((26, 3, 76), (70, 4, 94), flat("concrete", -1), up=concrete(-1) + px(6, 3, "graphite", 1, 32, 12) + hazard(0, 0, 44, 2) + hazard(0, 15, 44, 3))         # tap floor
    # tilting platform on rockers
    for x in (16, 72):
        b.box((x, 3, 28), (x + 8, 10, 82), beam("cast", 1), up=flat("cast", 0))
    b.box((14, 10, 24), (82, 15, 84), dark, side=beam("charcoal", 1), up=chequer("charcoal", 0))
    # vessel: riveted lower shell, water-cooled panels above, roof ring, delta
    c = (48, 0, 54)
    lower = ox + weld("h", 5) + weld("v", -1) + px(0, 11, "oxide", -1, 99, 1)
    drum(b, (48, 15, 54), 28, 15, lower)
    panels = Paint(lambda f: [f.set(x, y, T("charcoal", (1, 0, -2)[y % 3])) for y in range(f.h) for x in range(f.w)]) + px(0, 0, "oxide", 1, 1, 99) + px(-1, 0, "oxide", -1, 1, 99)
    drum(b, (48, 30, 54), 27, 12, panels)
    drum(b, (48, 42, 54), 28, 3, flat("oxide", 1) + boltrow(1, 1, 4, 3), cap=disc("oxide", 1, rim=2, bolts=24))
    drum(b, (48, 45, 54), 21, 3, flat("oxide", 0), cap=disc("oxide", 1, rim=2, bolts=16))
    delta = Paint(lambda f: None) + disc("firebrick", 0, rim=2) + Paint(lambda f: [f.set(x, y, ("ember", hash_(x // 2, y // 2) % 2, 1)) for y in range(f.h) for x in range(f.w) if (x - 11.5) ** 2 + (y - 11.5) ** 2 < 42 and hash_(x // 2, y // 2, 8) % 5 < 2])
    drum(b, (48, 48, 54), 12, 3, firebrick(-1), cap=delta)
    # spout, slag door, ladle
    b.box((42, 24, 80), (54, 30, 90), flat("oxide", -1), up=flat("firebrick", -2) + emit(rect(4, 0, 4, 10, "fire", 0) + rect(5, 0, 2, 10, "fire", 1)), south=flat("firebrick", -1) + emit(rect(5, 0, 2, 5, "fire", 1)))
    drum(b, (48, 4, 84), 9, 12, flat("cast", 1) + px(0, 3, "cast", 2, 99, 1), cap=disc("cast", 1, rim=1, inner=(6.5, "ember", 1)), n=8)
    b.box((38, 11, 83), (58, 13, 85), flat("steel", -1), only=ALL5)                                              # trunnions
    b.box((74, 22, 46), (79, 38, 60), dark, east=dark + px(2, 4, "cast", -1, 10, 10) + emit(rect(3, 11, 8, 2, "ember", 1)), up=flat("charcoal", 1))      # slag door on the east
    # mast and crosshead, north; three arms
    for x in (24, 64):
        b.box((x, 3, 5), (x + 8, 78, 17), ox + weld("h", 12) + weld("h", 40), south=ox + weld("h", 12) + px(3, 14, "steel", 0, 2, 56))
    b.box((22, 78, 4), (74, 88, 18), ox, south=ox + words("ARC 3", 4, 3, d=0) + weld("v", 34) + boltrow(37, 2, 4, 4) + boltrow(37, 7, 4, 4), up=ox + weld("v", 26) + boltrow(2, 2, 8, 7) + boltrow(2, -3, 8, 7))
    b.box((32, 40, 8), (64, 44, 14), dark)
    lug(b, 28, 88, 10), lug(b, 64, 88, 10)
    # transformer vault, north-east
    v = ox + weld("v", 12)
    b.box((74, 3, 3), (94, 44, 25), ox, south=v + door(3, 13, 14, 26, vent=2, sign="safety") + bars(3, x=2, y=2, w=3, h=9),
          east=ox + louvre(3, 6, 16, 12) + weld("h", 22) + words("30 T", 3, 26), up=flat("oxide", 1) + bars(3, x=4, y=-3, w=4, h=9))
    for x in (76, 82, 88):
        b.box((x, 44, 7), (x + 4, 52, 11), rows("porcelain", (1, -1)), up=flat("copper", 1))
    for x, deg, top in ((77, 14, 82), (83, 27, 84)):                                                              # slung cables to the crosshead
        q = b.box((x, 52, 8), (x + 2, top, 10), flat("rubber", 1), rot=("z", deg, (x + 1, 52, 9)), only=NS + EW, solid=False)
    # fume off-take: fourth-hole elbow, galvanised main to the north-west
    drum(b, (24, 45, 46), 6, 17, flat("galv", 0) + px(0, 3, "galv", 1, 99, 1) + px(0, 12, "galv", 1, 99, 1), n=8, cap=disc("galv", 0))
    drum(b, (12, 3, 12), 7, 68, flat("galv", 0) + Paint(lambda f: [f.step(x, y, -1) for y in range(12, f.h, 14) for x in range(f.w)]), n=8, cap=disc("galv", 1, rim=1))
    b.box((9, 56, 15), (15, 62, 49), flat("galv", 0), up=flat("galv", 1), only=ALL5 + ("down",))
    b.box((15, 56, 43), (20, 62, 49), flat("galv", 0), up=flat("galv", 1), only=ALL5 + ("down",))
    # working platform west and north-east walkway: grating, rails, stair ladder
    deckplate(b, (4, 26, 30), (19, 28, 78), "galv")
    for z in (32, 74):
        b.box((6, 3, z), (8, 26, z + 2), dark)
    rail(b, (4, 30), (4, 78), 28), rail(b, (4, 77), (19, 77), 28)
    climb(b, 8, 79, 3, 28, "south")
    # services: control cabinet with isolators, cable tray, cooling manifold with valves
    b.box((78, 3, 70), (92, 36, 84), flat("charcoal", 1), up=flat("charcoal", 2), south=flat("charcoal", 1) + door(1, 1, 12, 30, vent=1) + gauge(4, 10, 4) + lamp(4, 16, "go") + lamp(6, 16, "amber"),
          east=flat("charcoal", 1) + door(1, 1, 12, 30) + px(5, 9, "signal", 0, 3, 4))
    b.box((86, 32, 25), (90, 34, 70), flat("galv", -1), up=Paint(lambda f: [f.set(x, y, T("galv") if x in (0, 3) else T("rubber", x % 2)) for y in range(f.h) for x in range(f.w)]), only=ALL5 + ("down",))
    b.box((87, 3, 46), (89, 32, 48), dark)
    b.box((78, 16, 34), (80, 18, 66), flat("galv", 0), only=ALL5), b.box((76, 38, 38), (78, 40, 66), flat("galv", 0), only=ALL5)
    for z in (40, 62):
        b.box((78, 18, z), (80, 38, z + 2), flat("galv", 0), only=NS + EW)
        handwheel(b, (81, 28, z + 1), "east", 3)
    floodlight(b, 44, 84, 18)
    for i, (x, z) in enumerate(((41, 58), (55, 58), (48, 46))):
        e = m.part("electrode%d" % i, anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=4, rate=.7 + .2 * i, wave="tri"))
        rod = flat("graphite", 1) + Paint(lambda f: [f.step(x, y, -1) for y in range(6, f.h, 11) for x in range(f.w)]) + emit(rect(0, -1, 9, 5, "fire", 0) + rect(0, -1, 9, 2, "fire", 1))
        drum(e, (x, 49, z), 3, 38, rod, n=8, cap=disc("graphite", 2), core=False)
        e.box((x - 5, 76, z - 5), (x + 5, 82, z + 5), dark, side=dark + px(0, 2, "copper", 0, 99, 2), up=flat("charcoal", 1) + px(2, 2, "copper", 0, 6, 6))
        e.box((x - 2, 76, 18), (x + 2, 81, z - 5), flat("oxide", 0), up=flat("copper", 0) + px(0, 0, "oxide", 0, 1, 99) + px(-1, 0, "oxide", 0, 1, 99))
    return m


def models():
    return [stone(), electric()]

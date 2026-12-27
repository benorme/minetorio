"""Mining: a rotary blast-hole rig set down on its jacks. Lattice mast over a
drill floor, machinery house to the west, cab looking at the string from the
south, a short belt carrying the cuttings out to the north."""
from kit import anim
from kit.paint import Paint, hash_
from painters import (T, bars, boltline, boltrow, brushed, chequer, corr, disc, fins, flat, gauge, grating, hazard, ibeam, lamp, lattice, louvre, mesh, pane,
                      panel, plate, px, recess, rotor, rubbed, seam, slab, spangle, stiff, text, tone, warning, wheel)
from parts import climb, drum, machine, motor, pipe, rail


def ore(d=0):
    """Broken rock on a belt."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                h = hash_(x // 2, y // 2, 6)
                f.set(x, y, T(("stone", "timber", "stone", "cast")[h % 4], d + (h // 4 % 5 - 2) * .6 + (.6 if (x + y) % 3 == 0 else 0)))
    return Paint(fn)


def drill():
    m = machine("electric-mining-drill", pose={"work": .3})
    b = m.part("body")
    yel, dark, iron = flat("yellow"), flat("charcoal"), flat("cast")
    muck = Paint(lambda f: [f.set(x, y, T("stone", -1.6 + (hash_(x // 6, y // 5, 2) % 5 - 2) * .3 + (hash_(x // 3, y // 2, 8) % 5 - 2) * .35)) for y in range(f.h) for x in range(f.w)] and None)
    b.box((2, 0, 2), (94, 2, 94), muck)                                                                  # levelled, spoiled ground
    # jacks, chassis beams, deck
    for x in (6, 78):
        for z in (8, 76):
            b.box((x - 1, 2, z - 1), (x + 13, 4, z + 13), iron)
            drum(b, (x + 6, 4, z + 6), 4, 9, rubbed("steel", -1, True), sides=8)
    for x in (8, 80):
        b.box((x, 9, 4), (x + 8, 17, 92), dark, side=ibeam("charcoal", .2, every=16), up=dark)
    for z in (10, 44, 80):
        b.box((16, 10, z), (80, 16, z + 6), dark, side=ibeam("charcoal", 0))
    fl = chequer("charcoal", -.2)
    for lo, hi in (((4, 17, 4), (52, 19, 92)), ((78, 17, 4), (92, 19, 92)), ((52, 17, 44), (78, 19, 92)), ((52, 17, 4), (78, 19, 14))):
        b.box(lo, hi, dark, up=fl, side=flat("charcoal", .6))
    # drill floor: dust curtain below, steel table with the bushing in it
    b.box((52, 3, 14), (78, 17, 44), flat("rubber", .4), side=Paint(lambda f: [f.set(x, y, T("rubber", (.9, .2, -.9)[x % 3])) for y in range(f.h) for x in range(f.w)] and None))
    b.box((52, 17, 14), (78, 20, 44), iron, up=iron + px(None, None, "ink", 0, 10, 10) + px(None, None, "steel", -1, 8, 8) + hazard(0, 0, 26, 2) + hazard(0, 28, 26, 2), south=iron + hazard(0, 0, 26, 3))
    # mast: four chords, laced; seen from inside as well
    lace = lattice("yellow", 0, 18)
    for lo, hi, f in (((56, 20, 20), (74, 126, 21), ("north", "south")), ((56, 20, 37), (74, 126, 38), ("north", "south")),
                      ((56, 20, 20), (57, 126, 38), ("east", "west")), ((73, 20, 20), (74, 126, 38), ("east", "west"))):
        b.box(lo, hi, lace, only=f, solid=False).nochip = True
    for y in (20, 70):
        b.box((55, y, 19), (75, y + 4, 21), yel), b.box((55, y, 37), (75, y + 4, 39), yel)
        b.box((55, y, 21), (57, y + 4, 37), yel), b.box((73, y, 21), (75, y + 4, 37), yel)
    b.box((54, 124, 18), (76, 131, 40), yel, side=yel + boltline(1, 4) + px(8, 4, "charcoal", 0, 6, 2), south=yel + bars(2, 3, 0, 2, 7) + boltline(1, 4, 12), up=dark)     # crown
    b.box((58, 131, 23), (61, 135, 35), dark), b.box((69, 131, 23), (72, 135, 35), dark)
    b.box((60, 119, 38), (70, 124, 41), dark, south=dark + lamp(1, 1, "lamp", 1, 8, 3), down=flat("charcoal", -1))
    for x in (56, 72):                                                                                    # backstays to the deck behind the cab
        with b.rotated("x", -21, (x + 1, 104, 38)):
            b.box((x, 18, 37), (x + 2, 104, 39), flat("yellow", -.4)).nochip = True
    climb(b, 75, 24, 25, 76, 124, 33, "galv", -.4)
    # machinery house: corrugated steel on a frame, a man-door, louvre banks
    wall = corr("yellow", 0, True, 6)
    es = wall + tone(0, 0, 60, 2, .8) + panel(6, 8, 15, 30, .2, "r") + louvre(26, 8, 14, 18) + louvre(43, 8, 12, 18) + px(9, 13, "glass", 0, 9, 6) + bars(2, 28, 28)
    b.box((8, 19, 8), (44, 59, 68), yel, south=wall + louvre(6, 10, 24, 14) + tone(0, 0, 60, 2, .8) + text("D-2", None, 28), north=wall + louvre(6, 10, 24, 14), east=es, west=wall + louvre(8, 10, 18, 14) + louvre(34, 10, 18, 14))
    b.box((6, 59, 6), (46, 61, 70), flat("yellow", -.4), up=corr("yellow", 0, False, 6) + bars(2, 3, -4))
    b.box((12, 61, 12), (38, 68, 36), dark, side=dark + louvre(1, 1, 24, 5), up=dark + px(1, 1, "ink", 0, 24, 22))        # radiator cowl
    drum(b, (17, 61, 52), 3, 16, flat("rust", .4), sides=8, cap=flat("ink", 0))                         # exhaust
    b.box((25, 61, 46), (39, 69, 62), flat("yellow", -.6), east=flat("yellow", -.6) + louvre(2, 2, 12, 5), south=flat("yellow", -.6) + louvre(2, 2, 10, 5))
    # cab: big raked glass towards the string and the south-east
    cab = yel + seam(ys=(17,), d=-1)
    g = lambda *r: Paint(lambda f: [f.set(x, y, T("glass", (1.7 - (y - r[1]) * .13) + (.9 if (x + y) % 15 < 4 else 0)) if x not in (r[0], r[0] + r[2] - 1) and y not in (r[1], r[1] + r[3] - 1) else T("rubber", .4))     # noqa: E731
                                    for y in range(r[1], r[1] + r[3]) for x in range(r[0], r[0] + r[2])] and None)
    b.box((50, 19, 64), (74, 54, 90), yel, south=cab + g(2, 3, 20, 14) + louvre(5, 22, 14, 8), east=cab + g(2, 3, 10, 14) + panel(13, 2, 12, 31, 0, "r") + g(15, 4, 8, 13) + warning(4, 23), west=cab + g(2, 3, 22, 14), north=cab + g(2, 3, 20, 18))
    b.box((48, 54, 60), (76, 57, 92), flat("yellow", -.3), up=flat("yellow", .2) + seam(ys=(16,)) + px(8, 8, "charcoal", 0, 12, 10) + px(9, 9, "ink", 1, 10, 8))
    b.box((74, 38, 88), (76, 46, 92), dark)                                                              # mirror
    # cuttings belt out to the north
    b.box((38, 10, 0), (58, 14, 26), dark, side=ibeam("charcoal", .4), up=flat("rubber"), north=dark)
    b.box((42, 14, 1), (54, 17, 26), ore(), up=ore(.4), north=ore())
    b.box((36, 14, 0), (38, 20, 26), flat("yellow", -.8)), b.box((58, 14, 0), (60, 20, 14), flat("yellow", -.8))
    # dust collector at the north-east, its hose, the reel, rails, steps
    b.box((78, 24, 6), (92, 60, 22), spangle(-.4), side=spangle(-.4) + seam(ys=(12, 24), d=-1.2) + stiff((6,), 2), up=spangle(-.2) + px(3, 3, "charcoal", 0, 6, 6))
    for x in (79, 89):
        b.box((x, 19, 7), (x + 2, 24, 9), dark), b.box((x, 19, 19), (x + 2, 24, 21), dark)
    drum(b, (85, 60, 14), 3, 6, spangle(-1), sides=8, cap=flat("ink"))
    b.box((80, 19, 22), (86, 34, 30), flat("rubber", 1), side=Paint(lambda f: [f.set(x, y, T("rubber", 1.6 if y % 3 == 0 else .2)) for y in range(f.h) for x in range(f.w)] and None))
    drum(b, (80, 27, 80), 8, 9, Paint(lambda f: [f.set(x, y, T("rubber", 1.2 if x % 2 else -.4)) for y in range(f.h) for x in range(f.w)] and None), axis="x", sides=12, cap=disc("yellow", -.4, 8, lambda q, x, y: -2 if 3 < q < 6 else 0), ends=(1, 1))
    rail(b, (91, 19, 24), (92, 36, 70), "safety", -.7), rail(b, (4, 19, 4), (5, 36, 92), "safety", -.7), rail(b, (5, 19, 91), (30, 36, 92), "safety", -.7)
    rail(b, (5, 19, 4), (36, 36, 5), "safety", -.7)
    for i in range(3):
        b.box((32, 2, 88 - i), (46, 6 + i * 5, 95 - i * 4 + (i == 2)), dark, up=grating("galv", -1))
    pipe(b, [(46, 22, 40), (46, 50, 40), (46, 50, 30), (56, 50, 30)], "rubber", 1, 1)
    # what moves: rotary head down the mast, drill pipe turning under it
    head = m.part("head", anim=anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=50, rate=.1, wave="tri"))
    head.box((58, 92, 22), (72, 106, 36), dark, side=dark + louvre(2, 6, 10, 5) + boltline(1, 4, 1))
    head.box((61, 106, 25), (69, 116, 33), dark, side=fins("charcoal", .4), up=flat("charcoal", 1))
    head.box((61, 88, 25), (69, 92, 33), rubbed("steel", -1))
    st = m.part("string", parent="head", anim=anim("spin", (65, 0, 29), (0, 1, 0), "work", scale=180))
    drum(st, (65, 56, 29), 3, 32, rubbed("steel", -.4, True) + px(0, 14, "steel", -2, 9, 1), sides=8, proxy=False)
    low = m.part("string_low", anim=anim("spin", (65, 0, 29), (0, 1, 0), "work", scale=180))
    drum(low, (65, 20, 29), 2, 37, rubbed("steel", -.6, True), sides=8, proxy=False)
    return m


def models():
    return [drill()]

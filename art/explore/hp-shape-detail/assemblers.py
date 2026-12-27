"""Assemblers: a straight-side power press. Dominant mass: the blue crown over
its two uprights and dark bed. Everything else hangs off it at real size."""
from kit import Model, anim
from kit.paint import Paint, emit, rect
from fit import (ALL5, EW, NS, climb, deckplate, drum, floodlight, handwheel, jbox, lug, motor, rail, slab, tray, valve)
from painters import (T, at, bars, beam, boltrow, brushed, chequer, concrete, conduit, disc, door, finned, flat, gauge, glass, grating, hazard,
                      lamp, louvre, mesh, plateplate, px, rivetrow, rollers, rows, shift, sign, slots, weld, words)


def stroke(depth, rate=1, offset=0):
    return anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=depth, rate=rate, offset=offset, wave="tri")


def table(b, x0, x1, z0, z1, top, m="charcoal", south=True):
    """A roller feed table: framed top, two trestles, a low tie."""
    b.box((x0, top - 5, z0), (x1, top, z1), beam(m, 0), up=rollers(0))
    z = z1 - 5 if south else z0 + 2
    for x in (x0 + 1, x1 - 4):
        b.box((x, 3, z), (x + 3, top - 5, z + 3), flat(m, 0))
    b.box((x0 + 4, 7, z + 1), (x1 - 4, 9, z + 2), flat(m, -1), only=("up", "south" if south else "north"))


def am1():
    import math
    m = Model("assembling-machine-1", (3, 3), "none", pose={"work": .3}, res=32, contact=0)
    b = m.part("body")
    blue, iron = flat("blue"), flat("cast")
    slab(b, 2, 4, 94, 92, 3, [(x, z) for x in (6, 89) for z in (8, 48, 87)])
    b.box((8, 3, 22), (80, 7, 74), flat("cast", 1), up=flat("cast", 1) + boltrow(3, 2, 9, 8) + boltrow(3, -3, 9, 8))     # bed flange
    front = iron + weld("h", 3) + plateplate(28, 7, 12, 6) + px(5, 5, "cast", 1, 12, 11) + boltrow(6, 6, 2, 9) + boltrow(6, 14, 2, 9) + px(47, 5, "cast", 1, 12, 11) + boltrow(48, 6, 2, 9) + boltrow(48, 14, 2, 9)
    b.box((12, 7, 26), (76, 28, 70), iron, south=front, east=iron + px(8, 5, "cast", -1, 12, 10) + px(24, 5, "cast", -1, 12, 10))
    for z0, z1, s in ((70, 90, 1), (6, 26, 0)):                                                         # cast feed tables on brackets
        b.box((26, 21, z0), (62, 25, z1), iron, up=slots(-1, "v", 9))
        zz = (z1 - 6, z1 - 2) if s else (z0 + 2, z0 + 6)
        for x in (28, 56):
            b.box((x, 3, zz[0]), (x + 4, 21, zz[1]), iron)
        b.box((32, 8, zz[0] + 1), (56, 10, zz[0] + 3), flat("cast", -1), only=("up", "south", "north"))
    b.box((24, 28, 30), (64, 32, 66), flat("steel", -2), up=slots(-2))                                  # bolster
    b.box((32, 32, 38), (56, 36, 58), flat("steel", -1), up=slots(0, "v", 8))
    riv = blue + rivetrow("v", 1) + rivetrow("v", -2) + rivetrow("h", 6) + rivetrow("h", -4)
    pillar = riv + conduit([(4, 0), (4, 30)], "copper", -1)
    b.box((12, 28, 32), (28, 62, 64), riv, south=pillar)                                                 # uprights
    b.box((60, 28, 32), (76, 62, 64), riv, south=riv + px(4, 12, "cast", 0, 8, 11) + gauge(6, 14, 4) + px(6, 20, "copper", 0, 4, 1))
    band = blue + rivetrow("h", 1) + rivetrow("h", -3) + rivetrow("v", 24) + rivetrow("v", 48)
    crown = band + bars(1, x=5, y=5, w=4, h=9) + words("P1", 12, 8) + px(30, 5, "cast", 1, 14, 10) + boltrow(31, 6, 4, 4) + boltrow(31, 13, 4, 4) + plateplate(53, 6, 10, 6)
    b.box((8, 62, 26), (80, 81, 70), blue, south=crown, side=band, up=flat("blue", 1) + rivetrow("h", 2) + rivetrow("h", -3) + rivetrow("v", 2) + rivetrow("v", -3) + weld("v", 36) + bars(1, x=6, y=-6, w=5, h=11))
    b.box((6, 60, 24), (82, 62, 72), flat("cast", 1))                                                     # crown foot flange
    for x in (11, 71):
        for z in (30, 60):
            b.box((x, 81, z), (x + 6, 83, z + 6), flat("cast", 1))                                         # tie rods: plate and nut
            b.box((x + 1, 83, z + 1), (x + 5, 87, z + 5), flat("steel", -1), up=flat("steel", 0) + px(1, 1, "steel", 2, 2, 2))
    b.box((30, 81, 38), (58, 86, 58), flat("cast", 1), up=flat("cast", 1) + boltrow(2, 2, 7, 4) + boltrow(2, -3, 7, 4), side=flat("cast", 1) + boltrow(2, 1, 9, 3))     # gear case
    b.box((36, 86, 42), (52, 89, 54), flat("cast", 2), up=chequer("cast", 1))
    for i in range(3):                                                                                     # sight-feed oilers and their manifold
        b.box((34 + 7 * i, 89, 47), (36 + 7 * i, 93, 49), flat("copper"), side=flat("copper", -1) + px(0, 1, "glass", 4, 2, 2))
    b.box((78, 58, 41), (84, 74, 55), flat("cast", 1), side=flat("cast", 1) + boltrow(2, 2, 3, 5) + boltrow(2, -3, 3, 5))                      # crank bearing
    # drive: open flywheel, flat belt, floor motor behind a mesh screen
    motor(b, (68, 6, 76), (84, 17, 88), "x", "cast", 1)
    b.box((66, 3, 77), (86, 6, 87), flat("cast", -1))
    drum(b, (85, 12, 82), 4, 5, flat("steel", -1), axis="x", cap=disc("cast", 1, inner=(1.5, "steel", 1)), n=8, core=False)
    for th, sg in ((15.3, 1), (47.3, -1)):
        c, s = math.cos(math.radians(th)), math.sin(math.radians(th))
        z, y = 82 + sg * 4 * c, 12 + sg * 4 * s
        q = b.box((85, round(y), round(z)), (89, round(y) + 60, round(z) + 1), flat("rubber", 1), rot=("x", -th, (87, y, z + .5)), solid=False)
        q.dim = .4
    b.box((93, 3, 30), (94, 26, 92), mesh("charcoal", 1), only=EW, solid=False)
    b.box((87, 3, 91), (94, 26, 92), mesh("charcoal", 1), only=NS, solid=False)
    # west: a plain iron ladder; south-west: operator's step, clutch lever, treadle
    climb(b, 5, 44, 3, 81, "west", "charcoal")
    for y in (34, 66):
        b.box((6, y, 45), (12, y + 1, 51), flat("charcoal", 1), only=("up", "down", "north", "south"))
    b.box((6, 3, 76), (24, 9, 90), flat("timber", 0), up=Paint(lambda f: [f.set(x, y, T("timber", -2 if y % 5 == 4 else 0)) for y in range(f.h) for x in range(f.w)]))
    b.box((20, 9, 72), (22, 44, 74), flat("steel", 0), rot=("z", 6, (21, 9, 73)))
    b.box((16, 43, 71), (20, 46, 75), flat("signal", 0))
    b.box((40, 56, 70), (47, 60, 74), flat("cast", 0), south=flat("cast", 0) + lamp(1, 1, "lamp", 0, 5, 2))  # work light
    b.box((64, 3, 6), (84, 15, 20), flat("timber", 0) + weld("h", 5), up=flat("cast", -1) + px(2, 2, "steel", 0, 4, 9) + px(9, 3, "rust", 0, 7, 4))    # scrap box
    ram = m.part("ram", anim=stroke(9))
    ram.box((29, 47, 34), (59, 60, 62), flat("cast", 1), south=flat("cast", 1) + px(0, 0, "steel", 1, 2, 99) + px(-2, 0, "steel", 1, 2, 99) + boltrow(6, 3, 5, 4))
    ram.box((35, 43, 39), (53, 47, 57), flat("steel", 0))
    w = m.part("flywheel", anim=anim("spin", (87, 66, 48), (1, 0, 0), "work", scale=120))
    for k in range(16):                                                                                    # a true rim: sixteen segments
        q = w.box((85, 83, 43), (90, 88, 53), flat("cast", 1), up=flat("steel", 0), only=("up", "down", "east", "west"), rot=("x", k * 22.5, (87, 66, 48)), solid=False)
        q.ends = ("east", "west")
    w.box((87, 48, 30), (88, 84, 66), disc("cast", 0, rim=0, spokes=6, hub=5), only=EW, solid=False)
    drum(w, (84, 66, 48), 4, 8, flat("steel", -1), axis="x", cap=disc("steel", 0, inner=(2, "steel", 2)), n=8, core=False)
    return m


def am2():
    m = Model("assembling-machine-2", (3, 3), "none", pose={"work": .3}, res=32, contact=0)
    b = m.part("body")
    blue = flat("blue")
    slab(b, 2, 2, 94, 94, 3, [(x, z) for x in (5, 90) for z in (6, 48, 89)])
    b.box((7, 3, 23), (81, 6, 73), flat("charcoal", 1), up=flat("charcoal", 1) + boltrow(2, 1, 9, 9) + boltrow(2, -2, 9, 9))   # sole plate, anchored
    front = (flat("charcoal") + weld("h", 5) + door(5, 5, 14, 15, vent=2) + plateplate(24, 8, 8, 5) + gauge(37, 8, 4) + gauge(43, 8, 4)
             + hazard(17, 0, 34, 3) + conduit([(35, 15), (62, 15), (62, 21)]) + px(52, 6, "charcoal", 1, 9, 9) + boltrow(53, 7, 2, 7) + boltrow(53, 13, 2, 7))
    b.box((10, 6, 26), (78, 28, 70), flat("charcoal") + weld("h", 5), south=front)                     # bed
    table(b, 25, 63, 70, 93, 25)
    table(b, 25, 63, 3, 26, 25, south=False)
    b.box((25, 28, 30), (63, 31, 66), flat("steel", -1), up=slots(-1))                                 # bolster
    b.box((33, 31, 38), (55, 35, 58), flat("steel", 0), up=slots(1, "v", 8))                           # lower die
    up1 = blue + weld("h", 11) + conduit([(3, 0), (3, 35)]) + px(6, 18, "blue", 1, 6, 8) + boltrow(6, 18, 2, 5) + boltrow(6, 25, 2, 5)
    up2 = blue + weld("h", 11) + door(3, 14, 10, 14, vent=1)
    b.box((11, 28, 32), (27, 64, 64), blue + weld("h", 11), south=up1)                                 # uprights
    b.box((61, 28, 32), (77, 64, 64), blue + weld("h", 11), south=up2)
    # crown: one big plated box; stiffeners, a cover, louvres, and the plant number
    crown = (blue + weld("v", 25) + weld("v", 55) + weld("h", -4) + louvre(4, 5, 14, 12) + px(29, 4, "blue", 1, 22, 12) + boltrow(30, 5, 6, 4) + boltrow(30, 14, 6, 4)
             + words("PRESS", 56, 13, d=-1) + bars(2, x=56, y=3, w=3, h=8))
    side = blue + weld("v", 16) + weld("v", 32) + weld("h", -4)
    b.box((4, 64, 24), (84, 86, 72), blue, side=side, south=crown, up=chequer("blue", 1) + bars(2, x=4, y=-4, w=4, h=11))
    floodlight(b, 40, 60, 69)
    rail(b, (4, 24), (84, 24), 86, "charcoal", d=2)
    rail(b, (4, 71), (84, 71), 86, "charcoal", d=2)
    rail(b, (4, 25), (4, 71), 86, "charcoal", d=2)
    rail(b, (83, 25), (83, 38), 86)
    rail(b, (83, 50), (83, 71), 86)
    # on the crown: main cylinder, oil tank, pump set, accumulators
    drum(b, (44, 86, 48), 13, 5, flat("charcoal", 1), cap=disc("charcoal", 1, rim=1, bolts=16))
    drum(b, (44, 91, 48), 10, 9, flat("charcoal", 0) + px(0, 2, "steel", 1, 9, 1), cap=disc("charcoal", 1, inner=(4, "steel", 1), bolts=8))
    b.box((9, 88, 30), (25, 100, 62), blue, south=blue + px(12, 2, "glass", 2, 2, 8), east=blue + weld("v", 16) + gauge(4, 3), up=flat("blue", 1) + px(3, 4, "steel", 1, 4, 4) + px(9, 20, "blue", -1, 5, 8))
    b.box((10, 86, 33), (24, 88, 36), flat("charcoal", -1)), b.box((10, 86, 56), (24, 88, 59), flat("charcoal", -1))
    motor(b, (62, 88, 29), (79, 98, 39), "x")
    b.box((56, 88, 31), (62, 95, 37), flat("steel", -1))
    b.box((56, 86, 29), (79, 88, 39), flat("charcoal", -1))
    for z in (57, 65):
        drum(b, (74, 86, z), 3, 20, flat("charcoal", 1) + px(0, 5, "steel", 1, 3, 1), cap=disc("steel", 0), n=8)
    pipe = flat("galv", 1)
    b.box((25, 90, 46), (32, 93, 49), pipe), b.box((57, 91, 37), (59, 93, 46), pipe), b.box((54, 91, 46), (72, 93, 48), pipe)
    b.box((70, 88, 48), (72, 91, 66), pipe)
    # service side, east: caged ladder, cabinet, cable tray
    climb(b, 84, 40, 3, 86, "east", caged=True)
    b.box((77, 44, 41), (84, 46, 43), flat("steel", -1), only=NS + ("up", "down"))
    cab = flat("charcoal", 1)
    b.box((79, 3, 77), (93, 5, 91), flat("charcoal", -1))
    b.box((79, 5, 77), (93, 36, 91), cab, up=flat("charcoal", 2), south=cab + door(1, 1, 12, 29, vent=2) + px(4, 12, "signal", 0, 2, 3) + lamp(8, 12, "go") + sign(4, 18),
          east=cab + louvre(3, 5, 8, 6) + weld("v", 7))
    b.box((80, 36, 78), (85, 38, 82), flat("galv"))                                                     # gland box; tray up to the crown
    b.box((80, 38, 74), (84, 70, 76), flat("galv", -1), south=Paint(lambda f: [f.set(x, y, T("galv", 1) if x in (0, 3) else T("rubber", 1 + x % 2) if y % 9 else T("galv")) for y in range(f.h) for x in range(f.w)]))
    b.box((80, 36, 74), (84, 38, 78), flat("galv"))
    # operator's side, south-west: a pedestal desk; coolant tank and pump behind
    b.box((9, 3, 79), (17, 19, 85), cab, south=cab + louvre(2, 5, 4, 6))
    with b.rotated("x", 28, (13, 19, 85)):
        b.box((7, 19, 77), (19, 21, 86), flat("steel", -1), up=flat("steel", -1) + lamp(2, 2, "amber") + lamp(4, 2, "go") + px(8, 2, "signal", 1, 2, 2) + px(2, 5, "ink", 1, 5, 2) + gauge(8, 5))
    tank = flat("charcoal", 1) + weld("h", 4)
    b.box((6, 3, 5), (22, 20, 21), tank, up=chequer("charcoal", 1) + px(3, 3, "steel", 0, 4, 4), west=tank + px(8, 3, "glass", 2, 1, 11))
    b.box((7, 20, 9), (10, 78, 12), flat("galv", 1), only=ALL5)                                         # riser to the tank on the crown
    b.box((7, 78, 12), (10, 81, 24), flat("galv", 1))
    for y in (34, 56):
        b.box((6, y, 9), (11, y + 1, 32), flat("charcoal", 1))
    valve(b, (19, 20, 13))
    jbox(b, (27, 40, 60), (29, 48, 65), lampm="amber")
    # moving: slide with gibs, upper die, guard
    ram = m.part("ram", anim=stroke(9))
    slide = flat("charcoal", 1) + weld("h", 5) + px(0, 0, "steel", 1, 2, 99) + px(-2, 0, "steel", 1, 2, 99)
    ram.box((28, 47, 34), (60, 66, 62), slide, up=flat("charcoal"))
    ram.box((34, 43, 39), (54, 47, 57), flat("steel", 1))
    b.box((27, 46, 64), (61, 64, 65), mesh(), only=NS, solid=False)
    return m


def panel(m, *seams, d=-2):
    """Moulded housing: shadow gaps at the given columns, a lit edge beside each."""
    return flat(m) + Paint(lambda f: [(f.step(x, y, d), f.step(x + 1, y, 1)) for x in seams for y in range(f.h)])


def am3():
    m = Model("assembling-machine-3", (3, 3), "none", pose={"work": .3}, res=32, contact=0)
    b = m.part("body")
    blue, dark = flat("blue"), flat("charcoal")
    b.box((3, 0, 3), (93, 2, 93), flat("charcoal", -2))                                                    # shadow kick
    b.box((2, 2, 2), (94, 4, 94), flat("concrete", 0), up=flat("concrete", 1) + Paint(lambda f: [f.step(x, y, -1) for x in range(f.w) for y in range(f.h) if x in (30, 61) or y in (30, 61)]))
    b.box((8, 4, 24), (80, 28, 72), dark, side=panel("charcoal", 18, 36, 54) + px(0, 0, "stainless", 1, 99, 2) + louvre(4, 8, 11, 9) + sign(41, 9) + gauge(58, 9, 4) + gauge(58, 15, 4), up=brushed(-1))    # bed
    for z0, z1 in ((72, 92), (4, 24)):                                                                     # powered roller tables, skirted
        b.box((24, 6, z0), (64, 20, z1), dark, side=panel("charcoal", 13, 26))
        b.box((22, 20, z0), (66, 25, z1), brushed(0, True), up=rollers(1) + px(0, 0, "stainless", 2, 2, 99) + px(-2, 0, "stainless", 2, 2, 99))
    b.box((26, 28, 32), (62, 32, 64), flat("steel", 0), up=slots(0))
    b.box((33, 32, 38), (55, 35, 58), flat("steel", 1), up=slots(1, "v", 8))
    led = emit(rect(-3, 3, 2, 30, "led", 0))
    ledw = emit(rect(2, 3, 2, 30, "led", 0))
    b.box((10, 28, 30), (26, 66, 66), panel("blue", 11, 23), south=blue + px(4, 12, "stainless", 0, 8, 12) + px(5, 13, "charcoal", 0, 6, 10), east=flat("blue", -1) + led)     # uprights
    b.box((62, 28, 30), (78, 66, 66), panel("blue", 11, 23), south=blue + door(2, 6, 12, 26), west=flat("blue", -1) + ledw)
    b.box((3, 66, 22), (85, 69, 74), brushed(0, True))                                                     # stainless ledge
    crown = panel("blue", 27, 54) + words("PRESS", 31, 7) + bars(3, x=5, y=4, w=3, h=11) + emit(rect(58, 9, 19, 1, "led", 0))
    b.box((4, 69, 23), (84, 87, 73), panel("blue", 16, 33), south=crown, up=Paint(lambda f: panel("blue", 27, 54)(f)) + shift(1) + bars(3, x=5, y=-5, w=4, h=11))
    # roof: twin servo drives under hoods, chiller with two fans, stainless rail
    for x in (30, 58):
        drum(b, (x, 87, 46), 11, 3, brushed(0), cap=disc("stainless", 0, rim=1, bolts=12))
        drum(b, (x, 90, 46), 9, 13, flat("graphite", 0) + px(0, 2, "stainless", 1, 9, 1) + px(0, -3, "stainless", 0, 9, 1), cap=disc("graphite", 1, rim=1, inner=(3, "stainless", 1)))
    b.box((32, 87, 60), (76, 95, 70), flat("graphite", 1), side=flat("graphite", 1) + louvre(2, 2, 40, 5), up=flat("graphite", 1) + px(3, 1, "ink", 0, 8, 8) + px(33, 1, "ink", 0, 8, 8))
    b.box((40, 90, 45), (48, 93, 48), brushed(0, True))
    for lo, hi in (((4, 23), (84, 23)), ((4, 24), (4, 73)), ((83, 24), (83, 36)), ((83, 48), (83, 73))):
        rail(b, lo, hi, 87, "stainless", 20, "stainless", d=1)
    climb(b, 85, 38, 4, 87, "east", "stainless", True)
    for x in (18, 68):                                                                                     # light-curtain posts
        b.box((x, 4, 88), (x + 3, 52, 91), brushed(1), **{("east" if x < 40 else "west"): flat("safety", 1) + lamp(1, 3, "amber", 0, 1, 2)})
    b.box((82, 4, 78), (92, 38, 90), flat("graphite", 1), south=flat("graphite", 1) + door(0, 0, 10, 33, vent=1) + lamp(2, 3, "go"), east=flat("graphite", 1) + louvre(3, 4, 6, 9))     # drive cabinet
    b.box((85, 38, 74), (89, 72, 77), brushed(0)), b.box((85, 38, 77), (89, 40, 82), brushed(0))
    b.box((9, 4, 82), (12, 26, 85), brushed(0))                                                            # HMI on a post
    with b.rotated("x", 15, (10, 30, 84)):
        b.box((4, 24, 82), (18, 35, 85), flat("graphite", 1), south=flat("graphite", 0) + emit(rect(2, 2, 10, 6, "screen", 0) + rect(3, 3, 4, 1, "screen", 1) + rect(3, 5, 7, 1, "screen", 1)) + px(10, 9, "signal", 1, 2, 2))
    b.box((78, 87, 26), (80, 97, 28), brushed(0))
    m.part("status").box((77, 97, 25), (81, 101, 29), flat("go"), glow=True)
    b.box((6, 4, 6), (18, 26, 20), flat("graphite", 1), side=flat("graphite", 1) + louvre(2, 4, 8, 12), up=flat("graphite", 1) + px(2, 3, "ink", 0, 8, 8))        # chilled-water skid
    b.box((10, 26, 11), (13, 80, 14), brushed(0)), b.box((10, 77, 14), (13, 80, 23), brushed(0))
    for i, x in enumerate((28, 45)):
        ram = m.part("ram%d" % i, anim=stroke(9, 2, 0 if i == 0 else -3))
        ram.box((x, 48, 34), (x + 15, 65, 62), brushed(0), south=brushed(1) + px(0, 4, "ink", 0, 99, 1))
        ram.box((x + 2, 44, 39), (x + 13, 48, 57), flat("steel", 2))
    return m


def models():
    return [am1(), am2(), am3()]

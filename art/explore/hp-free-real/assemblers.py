"""Assemblers: straight-side presses. One solid gate frame, bed to crown, that a
man can walk up to: the opening is two metres wide and the tables are at waist
height. 1 is a cast mechanical press with a bare flywheel, 2 a welded hydraulic
press with decks and guards, 3 a modern enclosed servo line with glazed doors."""
from kit import anim
from kit.paint import Paint
from painters import (T, NOTHING, at, bars, boltline, boltrow, brushed, chequer, corr, disc, fins, flat, gauge, grating, hazard, ibeam, lamp, louvre, mesh, pane,
                      panel, plate, px, recess, rubbed, seam, slab, spangle, stiff, text, tone, warning, weld, wheel, rotor)
from parts import WALLS, climb, conduit, drum, machine, motor, pipe, rail


def stroke(depth, rate=1, offset=0):
    return anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=depth, rate=rate, offset=offset, wave="tri")


def rollers(d=0, axis="x"):
    """Conveyor rollers from above: bright crown, dark gap."""
    w = (.9, .3, -1.2, -3)
    return Paint(lambda f: [f.set(x, y, T("steel", d + w[(y if axis == "x" else x) % 4] + (-1 if (x if axis == "x" else y) in (0, (f.w if axis == "x" else f.h) - 1) else 0)))
                            for y in range(f.h) for x in range(f.w)] and None)


def tslots(d=-1):
    return rubbed("steel", d) + Paint(lambda f: [(f.step(x, y, -2.4), f.step(x, y + 1, .8)) for y in range(4, f.h - 1, 8) for x in range(f.w)] and None)


def am1():
    m = machine("assembling-machine-1", pose={"work": .3})
    b = m.part("body")
    blue, iron = flat("blue"), flat("cast")
    b.box((0, 0, 0), (96, 3, 96), flat("concrete", -.4), up=slab(1, [(78, 82, 22, 2.2), (48, 82, 26, 1.2), (30, 60, 34, 1.4)]) + seam(ys=(12,), d=-1))
    b.box((12, 3, 20), (84, 6, 76), iron, up=iron + boltline(2, 9, 4, 2) + boltline(-3, 9, 4, 2))                     # sole plate, grouted down
    b.box((16, 6, 24), (80, 26, 72), iron, south=iron + recess(4, 5, 10, 11) + recess(50, 5, 10, 11), north=iron + recess(4, 5, 10, 11) + recess(50, 5, 10, 11),
          east=iron + recess(5, 4, 17, 12) + recess(26, 4, 17, 12), west=iron + recess(5, 4, 17, 12) + recess(26, 4, 17, 12))   # bed, cored casting
    # side frames: heavy flanged castings
    web = blue + recess(7, 5, 26, 30, -1.1) + tone(18, 5, 3, 30, 1.6) + boltrow(3, 3, 5, 0, 8, 1.4) + boltrow(-4, 3, 5, 0, 8, 1.4)
    face = blue + seam(xs=(10,), d=-.9)
    for x0, x1 in ((16, 31), (65, 80)):
        b.box((x0, 26, 28), (x1, 64, 68), blue, east=web, west=web, south=face, north=face)
        b.box((x0 - 1, 26, 26), (x1 + 1, 29, 70), blue, side=blue + boltline(1, 5, 2, 1.8))                            # feet of the frames
        gx = x1 if x0 < 40 else x0 - 3
        b.box((gx, 32, 34), (gx + 3, 62, 62), rubbed("steel", -1.2, True))                                                # gibs
    front = (blue + recess(20, 5, 26, 8, -.9) + text("P-01", 25, 7) + bars(1, 4, 4) + boltrow(3, -3, 11, 6, 0, 1.3) + plate(50, 6, 7, 5, "copper", -.5))
    b.box((14, 64, 25), (82, 84, 71), blue, south=front, north=blue + recess(8, 5, 52, 9, -1), up=flat("blue", 1) + bars(1, 4, -5) + seam(ys=(15, 31), d=-1.2),
          west=blue + recess(6, 5, 34, 9, -1), east=blue + recess(6, 5, 12, 9, -1) + recess(28, 5, 12, 9, -1))         # crown
    for x in (18, 70):
        for z in (28, 61):
            b.box((x, 84, z), (x + 8, 86, z + 8), iron)
            b.box((x + 1, 86, z + 1), (x + 7, 89, z + 7), flat("steel", -1.6)), b.box((x + 3, 89, z + 3), (x + 5, 91, z + 5), flat("steel", -.4))      # tie rod nuts
    for x in (32, 58):                                                                                                     # crankshaft bearing caps
        b.box((x, 84, 41), (x + 7, 90, 55), blue, up=blue + boltrow(1, 2, 2, 4, 0) + boltrow(1, -3, 2, 4, 0))
    b.box((39, 84, 44), (58, 87, 52), rubbed("steel", -1.4))
    b.box((42, 84, 58), (54, 91, 66), flat("cast", .6), up=flat("cast", .8) + px(5, 3, "copper", 0, 2, 2), south=flat("cast", .6) + px(2, 2, "glass", 1, 2, 4))      # force-feed lubricator
    for x in (44, 48, 52):
        b.box((x, 84, 54), (x + 1, 86, 58), flat("copper", -.6))
    # tables, waist high, with stock guides
    for z0, z1 in ((72, 92), (4, 24)):
        b.box((34, 22, z0), (62, 26, z1), iron, up=rollers(-.4), side=iron + boltline(1, 7))
        for x in (35, 58):
            b.box((x, 3, z0 + 3), (x + 3, 22, z0 + 6), iron), b.box((x, 3, z1 - 6), (x + 3, 22, z1 - 3), iron)
        b.box((36, 9, z0 + 4), (60, 11, z1 - 4), iron)
    b.box((31, 26, 32), (65, 30, 64), rubbed("steel", -1), up=tslots(-1), side=rubbed("steel", -1.4) + boltline(1, 8))      # bolster
    b.box((39, 30, 40), (57, 34, 56), rubbed("steel", -.4))                                                            # die shoe
    b.box((43, 34, 44), (53, 36, 52), rubbed("steel", .6))
    # crank end to the east: shaft, wheel, belt, motor
    drum(b, (80, 68, 48), 6, 4, iron, axis="x", sides=8, cap=iron + boltrow(2, 2, 2, 7, 0) + boltrow(2, 9, 2, 7, 0))
    b.box((82, 3, 72), (95, 6, 94), iron, up=iron + boltline(1, 9, 1, 2))
    motor(b, (82, 13, 84), 6, 9, "x", "cast", .4)
    drum(b, (91, 13, 84), 4, 4, rubbed("steel", -1), axis="x", sides=8, cap=flat("steel", -.6) + px(3, 3, "steel", 1, 2, 2))
    with b.rotated("x", -31, (92, 13, 84)):                                                                                # the flat belt, both runs
        b.box((91, 13, 79), (94, 66, 80), flat("rubber", .8)).nochip = True
    with b.rotated("x", -20, (92, 13, 84)):
        b.box((91, 13, 87), (94, 70, 88), flat("rubber", 1.2)).nochip = True
    b.box((14, 6, 74), (22, 40, 80), flat("cast", .5), south=flat("cast", .5) + panel(1, 2, 6, 14, .2, "r") + px(2, 19, "stencil", -1, 4, 3) + px(3, 25, "valve", 0, 2, 2))    # starter cabinet
    b.box((17, 40, 76), (18, 52, 77), flat("cast", -.5)).nochip = True
    b.box((17, 51, 68), (18, 52, 76), flat("cast", -.5)).nochip = True
    climb(b, 12, 6, 44, 13, 92, 52, "cast", .6)
    for y in (20, 60, 82):
        b.box((13, y, 44), (16, y + 1, 45), iron), b.box((13, y, 51), (16, y + 1, 52), iron)
    ram = m.part("ram", anim=stroke(9))
    slide = flat("cast", .3) + recess(10, 4, 12, 7, -1) + boltline(-3, 6, 3) + px(0, 0, "steel", 0, 2, 16) + px(-1, 0, "steel", 0, 2, 16)
    ram.box((34, 48, 35), (62, 64, 61), flat("cast", .3), south=slide, north=slide)
    ram.box((40, 44, 41), (56, 48, 55), rubbed("steel", -.4))
    for x in (38, 52):
        ram.box((x, 64, 44), (x + 6, 72, 52), rubbed("steel", -1.2))
    w = m.part("flywheel", anim=anim("spin", (87, 68, 48), (1, 0, 0), "work", scale=120))
    drum(w, (86, 68, 48), 22, 5, flat("cast", .2) + Paint(lambda f: [f.step(x, y, 1.2) for y in range(f.h) for x in (1, 2, 3)] and None), axis="x", sides=16, cap=wheel("cast", .3, 4, 5, 6), ends=(1, 1), proxy=False)
    drum(w, (84, 68, 48), 3, 9, rubbed("steel", -1), axis="x", sides=8, cap=flat("steel", .4), proxy=False)
    return m


def am2():
    m = machine("assembling-machine-2", pose={"work": .3})
    b = m.part("body")
    blue, dark = flat("blue"), flat("charcoal")
    b.box((0, 0, 0), (96, 3, 96), flat("concrete", -.4), up=slab(2, [(48, 84, 26, 1.6), (90, 80, 14, 1.4), (20, 70, 20, 1)]) + seam(ys=(12,), d=-1) + hazard(22, 92, 50, 2))
    for z0 in (26, 62):
        b.box((4, 3, z0), (88, 7, z0 + 8), ibeam("charcoal"), up=dark)                                            # skid beams
    bed = dark + seam(xs=(16, 56), d=-1.4)
    b.box((10, 7, 24), (82, 28, 72), dark, south=bed + panel(20, 4, 15, 14, .1, "r") + panel(37, 4, 15, 14, .1) + plate(60, 5, 8, 5) + boltline(-3, 8, 60), north=bed + louvre(20, 6, 32, 9),
          east=dark + louvre(6, 5, 18, 9) + panel(28, 3, 16, 15, .2, "r"), west=dark + stiff((12, 24, 36)))
    # fabricated side frames
    side = blue + seam(ys=(20,), d=-1) + stiff((10, 36), 3) + panel(17, 24, 15, 14, .15, "r") + weld(ys=(38,))
    face = blue + seam(ys=(20,), d=-1.2)
    for x0, x1 in ((12, 27), (65, 80)):
        b.box((x0, 28, 26), (x1, 72, 70), blue, east=side, west=side, south=face + (text("2-07", None, 12, d=-1) if x0 > 40 else warning(5, 26)), north=face)
        gx = x1 if x0 < 40 else x0 - 3
        b.box((gx, 32, 34), (gx + 3, 72, 62), rubbed("steel", -1.4, True))
    front = blue + seam(xs=(17, 55), d=-1.4) + louvre(22, 5, 28, 9) + bars(2, 4, 4) + boltline(-3, 6, 3, 1.4) + plate(60, 5, 8, 5)
    roof = chequer("blue", 1) + bars(2, 4, -5) + seam(xs=(36,), d=-1)
    b.box((10, 72, 22), (82, 92, 74), blue, south=front, north=front, up=roof, east=blue + seam(xs=(14, 38), d=-1.4) + stiff((25,), 2) + boltline(-3, 6, 3, 1.4),
          west=blue + seam(xs=(14, 38), d=-1.4) + louvre(18, 5, 16, 9) + boltline(-3, 6, 3, 1.4))
    # on the crown: main cylinder, tank, pumps, valve block, pipework
    drum(b, (46, 92, 46), 11, 4, dark, sides=16, cap=flat("charcoal", .3) + Paint(lambda f: [f.step(x, y, 2) for x, y in ((3, 7), (7, 3), (14, 3), (18, 7), (18, 14), (14, 18), (7, 18), (3, 14))] and None))
    drum(b, (46, 96, 46), 8, 11, blue + seam(ys=(5,), d=-1), sides=12, cap=flat("blue") + px(None, None, "steel", -.5, 6, 6), gloss=.6)
    b.box((13, 92, 28), (28, 106, 64), blue, side=blue + seam(xs=(12, 24), d=-1), south=blue + px(4, 3, "glass", 2, 2, 8) + px(9, 4, "valve", 0, 3, 3),
          up=flat("blue", 1) + px(4, 6, "steel", 0, 4, 4) + panel(3, 16, 9, 14, .3))                                                                 # oil tank
    for z in (30, 48):
        b.box((60, 92, z), (80, 94, z + 13), dark)
        motor(b, (61, 100, z + 6), 5, 14, "x", "charcoal", .3)
    pipe(b, [(28, 97, 52), (38, 97, 52)], "galv", 1), pipe(b, [(54, 98, 42), (60, 98, 42)], "galv", 1)
    pipe(b, [(33, 93, 35), (33, 101, 35), (57, 101, 35), (57, 96, 35)], "steel", 1, -.8)
    for lo, hi in (((10, 92, 73), (82, 109, 74)), ((10, 92, 22), (82, 109, 23)), ((10, 92, 23), (11, 109, 73)), ((81, 92, 36), (82, 109, 73))):
        rail(b, lo, hi, "safety", -.6)
    climb(b, 85, 3, 25, 86, 104, 34, "safety", -.8)
    for y in (24, 48, 72, 90):
        b.box((80, y, 25), (85, y + 1, 26), dark), b.box((80, y, 33), (85, y + 1, 34), dark)
    # switchgear down the east side, conduit up to the pumps
    cab = flat("charcoal", 1.2)
    b.box((83, 3, 38), (95, 8, 70), dark)
    b.box((83, 8, 38), (95, 40, 70), cab, east=cab + panel(1, 1, 15, 28, .2, "r") + panel(17, 1, 14, 28, .2, "r") + louvre(4, 22, 9, 6) + louvre(20, 22, 8, 6) + warning(21, 5) + px(5, 5, "stencil", 0, 6, 2) + lamp(4, 10, "go") + px(7, 10, "valve", 0, 2, 2),
          south=cab + louvre(2, 6, 8, 9), up=flat("charcoal", 1.2))
    for z in (44, 47, 50):
        b.box((82, 40, z), (83, 92, z + 1), flat("galv", -.6)).nochip = True
        b.box((82, 40, z), (86, 41, z + 1), flat("galv", -.6)).nochip = True
    # roller tables, work lamps under the crown, hinged mesh guard, desk
    for z0, z1 in ((72, 94), (2, 24)):
        b.box((30, 20, z0), (62, 27, z1), dark, up=rollers(-.6), side=ibeam("charcoal", .3), south=ibeam("charcoal", .3) + hazard(0, 0, 32, 3, 3))
        for x in (31, 57):
            b.box((x, 3, z0 + 2), (x + 4, 20, z0 + 6), dark), b.box((x, 3, z1 - 6), (x + 4, 20, z1 - 2), dark)
    b.box((27, 28, 32), (65, 32, 64), rubbed("steel", -1), up=tslots(-1), side=rubbed("steel", -1.4) + boltline(1, 8))
    b.box((36, 32, 38), (56, 37, 58), rubbed("steel", -.5))
    b.box((27, 53, 72), (65, 72, 73), mesh("safety", -.6), only=("north", "south", "up"), solid=False).nochip = True
    b.box((34, 71, 66), (58, 72, 69), flat("lamp"), glow=True)
    desk = flat("charcoal", 1)
    b.box((10, 3, 80), (24, 17, 90), desk, south=desk + panel(2, 3, 10, 9, .2, "r"))
    with b.rotated("x", 24, (17, 17, 90)):
        b.box((10, 17, 79), (24, 19, 90), desk, up=flat("steel", -1.4) + lamp(2, 2, "amber") + lamp(5, 2, "go") + px(9, 2, "valve", 1, 2, 2) + px(2, 5, "ink", 1, 6, 4) + px(9, 6, "stencil", -1, 3, 2))
    pipe(b, [(17, 4, 80), (17, 4, 73)], "galv", 1, -.6)
    ram = m.part("ram", anim=stroke(9))
    f = dark + seam(xs=(12, 24), d=-1) + boltline(-3, 5, 2) + hazard(0, 17, 36, 3, 3)
    ram.box((28, 50, 36), (64, 70, 60), flat("charcoal", .6), south=f, north=f)
    ram.box((38, 45, 40), (54, 50, 56), rubbed("steel", -.6))
    for x in (34, 53):
        ram.box((x, 70, 44), (x + 5, 78, 52), rubbed("steel", .3, True))
    return m


def am3():
    m = machine("assembling-machine-3", pose={"work": .3})
    b = m.part("body")
    blue, white, dark = flat("blue"), flat("white"), flat("charcoal")
    b.box((0, 0, 0), (96, 2, 96), flat("concrete"), up=flat("concrete", .4) + seam(xs=(48,), ys=(48,), d=-.8) + px(15, 91, "safety", 0, 66, 1) + px(15, 4, "safety", 0, 66, 1))
    b.box((7, 2, 17), (89, 7, 79), flat("charcoal", -1.4))                                                              # shadow plinth
    # enclosure: back half solid, front halves hollow behind the doors
    wall = white + seam(xs=(20, 41), d=-1.6) + Paint(lambda f: f.rect(0, 0, f.w, 14, T("blue"))) + seam(ys=(14,), d=-2)
    b.box((5, 7, 15), (20, 78, 81), white, west=wall + louvre(4, 50, 13, 12) + louvre(45, 50, 13, 12) + panel(23, 22, 16, 44, .2, "r"), east=flat("white", -2))
    b.box((76, 7, 15), (91, 78, 81), white, east=wall + louvre(4, 50, 13, 12) + panel(23, 22, 16, 44, .2, "r") + panel(44, 22, 18, 44, .2, "r") + px(48, 28, "stencil", -1, 8, 3) + text("3-12", 46, 4), west=flat("white", -2))
    for x in (5, 76):                                                                                                    # corner modules, seen from front and back
        e = Paint(lambda f: (f.rect(0, 0, f.w, f.h, T("white")), f.rect(0, 0, f.w, 14, T("blue")))) + seam(ys=(14, 50), d=-1.8)
        b.box((x, 7, 81), (x + 15, 78, 82), e, up=white, only=("south", "east", "west", "up"))
        b.box((x, 7, 14), (x + 15, 78, 15), e, up=white, only=("north", "east", "west", "up"))
    lintel = blue + seam(xs=(28,), d=-1.4) + lamp(8, 11, "led", 0, 40, 1)
    b.box((20, 64, 15), (76, 78, 81), blue, south=lintel + text("ASM", 4, 3), north=lintel, down=flat("white", -1))
    b.box((26, 63, 30), (70, 64, 33), flat("led", 1), glow=True), b.box((26, 63, 63), (70, 64, 66), flat("led", 1), glow=True)
    b.box((20, 7, 15), (76, 22, 81), white, south=white + seam(xs=(28,), d=-1.6) + louvre(6, 5, 16, 6) + louvre(34, 5, 16, 6), north=white + seam(xs=(28,), d=-1.6), up=brushed("stainless", -1))
    inner = flat("white", -1.4) + seam(xs=(14, 28, 42), d=-1) + px(3, 6, "charcoal", .5, 8, 16) + px(5, 8, "stainless", 0, 4, 2) + px(45, 8, "charcoal", .5, 8, 20) + px(47, 24, "copper", 0, 4, 1)
    b.box((20, 22, 46), (76, 64, 50), inner)                                                                             # bulkhead across the middle of the cell
    doors = Paint(lambda f: [f.set(x, y, T("blue", .6 if y == 0 or x in (0, 29) else 0) if x < 3 or x >= f.w - 3 or 26 <= x < 30 or y < 2 or y >= f.h - 3 else T("window", 1 if (x + y) % 41 < 7 else 0)) for y in range(f.h) for x in range(f.w)]
                  and [f.set(x, y, T("stainless", 1)) for x in (24, 31) for y in range(16, 28)] and None)
    for z, d in ((80, "south"), (15, "north")):                                                                          # sliding doors, glazed
        b.box((20, 22, z), (76, 64, z + 1), doors, only=(d,), solid=False)
    # roof: panels, servo drives, extraction, cable tray
    roof = blue + seam(xs=(28, 58), ys=(33,), d=-1.4)
    b.box((8, 78, 18), (88, 81, 78), blue, up=roof + bars(3, 4, -4), side=flat("blue", -1.2))
    for x in (30, 58):
        b.box((x - 11, 81, 36), (x + 11, 84, 60), dark)
        drum(b, (x, 84, 48), 9, 13, flat("charcoal", .4) + seam(ys=(3, 10), d=-1.2), sides=16, cap=flat("charcoal", .8) + px(None, None, "charcoal", -1.6, 8, 8) + px(None, None, "blue", 0, 4, 4), gloss=1)
        drum(b, (x, 97, 48), 7, 2, brushed(), sides=16, cap=brushed("stainless", 0) + px(None, None, "charcoal", 0, 6, 6))
    fan = flat("white")
    b.box((70, 81, 22), (86, 96, 44), fan, east=fan + louvre(3, 3, 16, 9), south=fan + seam(ys=(8,)), up=fan + px(3, 5, "ink", 1, 10, 10))
    b.box((44, 88, 26), (70, 94, 32), brushed("stainless", -.4, True)), b.box((44, 81, 26), (50, 88, 32), brushed("stainless", -.6))
    b.box((10, 81, 22), (14, 84, 74), spangle(-.6), up=flat("rubber", 1) + Paint(lambda f: [f.step(1, y, 1.4) for y in range(f.h)] and None))
    b.box((14, 81, 64), (50, 84, 68), spangle(-.6), up=flat("rubber", 1))
    b.box((82, 81, 68), (84, 90, 70), brushed("stainless", -1))
    for y, c in ((90, "go"), (93, "amber"), (96, "red")):
        b.box((82, y, 68), (84, y + 3, 70), flat(c if c == "go" else "valve" if c == "red" else "safety", 0), glow=(c == "go"))
    # infeed and outfeed: driven roller modules with light curtains
    for z0, z1, d in ((81, 94, "south"), (2, 15, "north")):
        st = brushed("stainless", -.8, True)
        b.box((28, 18, z0), (68, 26, z1), st, up=rollers(.6), side=st + px(0, 3, "charcoal", 0, 60, 2))
        for x in (30, 62):
            b.box((x, 2, z0 + 4), (x + 4, 18, z0 + 9), flat("stainless", -1.8))
        for x in (24, 69):
            z = z1 - 4 if d == "south" else z0 + 1
            b.box((x, 2, z), (x + 3, 50, z + 3), flat("safety", 0), **{("east" if x < 40 else "west"): flat("ink", 1) + px(1, 6, "valve", 1, 1, 36)}).nochip = True
    b.box((78, 24, 82), (80, 44, 85), dark)
    b.box((74, 40, 85), (88, 54, 87), flat("charcoal", .6), south=flat("charcoal", .6) + lamp(1, 1, "screen", 0, 12, 8) + lamp(2, 2, "screen", 1, 5, 3) + lamp(8, 2, "screen", 2, 4, 1) + lamp(8, 5, "screen", 1, 4, 3) + px(2, 11, "valve", 1, 2, 2) + lamp(6, 11, "go") + px(9, 11, "stainless", 0, 3, 1))
    for i, z in enumerate((54, 34)):
        ram = m.part("ram%d" % i, anim=stroke(9, 2, 0 if i == 0 else -4))
        ram.box((36, 48, z), (60, 58, z + 12), flat("charcoal", 1), south=flat("charcoal", 1) + px(2, 3, "stainless", 0, 20, 2), north=flat("charcoal", 1) + px(2, 3, "stainless", 0, 20, 2))
        ram.box((40, 44, z + 2), (56, 48, z + 10), brushed("stainless", 0))
        for x in (39, 53):
            ram.box((x, 58, z + 4), (x + 4, 68, z + 8), brushed("stainless", .6))
    b.box((36, 22, 53), (60, 30, 69), brushed("stainless", -.6)), b.box((36, 22, 27), (60, 30, 43), brushed("stainless", -.6))
    b.box((42, 30, 57), (54, 33, 65), rubbed("copper", .2))
    return m


def models():
    return [am1(), am2(), am3()]

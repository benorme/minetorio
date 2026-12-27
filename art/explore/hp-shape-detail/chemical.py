"""Chemical: a skid-mounted reactor and column. Dominant mass: the green
reactor; dominant line: the clad column with its two platforms."""
from kit import Model, anim
from kit.paint import Paint, emit, rect
from fit import (ALL5, EW, NS, climb, deckplate, drum, floodlight, handwheel, jbox, lug, motor, rail, slab, tray, valve)
from painters import (T, bars, beam, boltrow, chequer, conduit, disc, door, finned, flat, gauge, glass, grating, hazard, lamp, louvre, plateplate,
                      px, rows, sign, weld, words)


def plant():
    m = Model("chemical-plant", (3, 3), "none", pose={"work": .3}, res=32, contact=0)
    b = m.part("body")
    green, dark, clad = flat("green"), flat("charcoal"), flat("alu")
    slab(b, 1, 1, 95, 95, 2)
    deck = chequer("green", -2)
    walk = Paint(lambda f: [f.set(x, y, T("galv", 0) if x in (40, 53) else T("galv", -1) if x % 2 == 0 or y % 8 == 0 else T("charcoal", -1)) for y in range(f.h) for x in range(40, 54)])
    b.box((3, 2, 3), (93, 6, 93), beam("green", -1), up=deck + walk)
    # column: clad, strapped, with a skirt, two platforms and a caged ladder
    drum(b, (24, 6, 24), 12, 8, flat("charcoal", 1) + px(2, 3, "ink", 0, 2, 4), cap=disc("charcoal", 1, rim=2, bolts=16))
    strap = clad + Paint(lambda f: [(f.step(x, y, 1), f.step(x, y + 1, -1)) for y in range(5, f.h, 13) for x in range(f.w)])
    drum(b, (24, 14, 24), 10, 96, strap, cap=disc("alu", 1, rim=2))
    drum(b, (24, 110, 24), 6, 4, flat("alu", -1), cap=disc("alu", 1, rim=1, bolts=8), n=8)
    m.part("toplamp").box((23, 114, 23), (25, 117, 25), flat("red"), glow=True)
    deckplate(b, (6, 58, 6), (42, 60, 42)), deckplate(b, (10, 92, 10), (38, 94, 38))
    for q in (((6, 6), (42, 6)), ((6, 7), (6, 42)), ((6, 41), (28, 41)), ((41, 7), (41, 42))):
        rail(b, *q, 60)
    for q in (((10, 10), (38, 10)), ((10, 11), (10, 38)), ((10, 37), (38, 37))):
        rail(b, *q, 94, h=15)
    climb(b, 28, 42, 6, 60, "south", caged=True), climb(b, 34, 30, 60, 94, "east")
    b.box((22, 74, 33), (26, 78, 37), flat("alu", 1), south=disc("alu", 1, bolts=4)), handwheel(b, (24, 72, 38), "south", 3)
    # reactor on four legs: jacket, flanged head, agitator drive, manway
    for x in (48, 74):
        for z in (48, 74):
            b.box((x, 6, z), (x + 5, 26, z + 5), dark, up=None)
    vessel = green + weld("h", 6) + weld("h", -7) + weld("v", -1)
    drum(b, (63, 20, 63), 20, 40, vessel)
    drum(b, (63, 15, 63), 13, 5, flat("green", -1), core=False), drum(b, (63, 11, 63), 3, 4, clad, n=8, core=False)
    drum(b, (63, 60, 63), 21, 3, flat("green", 1) + boltrow(1, 1, 3, 3), cap=disc("green", 0, rim=2, bolts=28))
    drum(b, (63, 63, 63), 15, 4, green, cap=disc("green", 0, rim=1))
    b.box((57, 67, 57), (69, 73, 69), flat("green", 1), side=flat("green", 1) + boltrow(2, 1, 3, 4) + boltrow(2, 4, 3, 4))      # gearbox stool
    motor(b, (58, 75, 58), (68, 90, 68), "y")
    b.box((56, 73, 56), (70, 75, 70), flat("charcoal", 1)), b.box((68, 79, 61), (71, 85, 66), flat("charcoal", 1))
    drum(b, (49, 63, 72), 4, 5, clad, cap=disc("alu", 1, bolts=6), n=8), drum(b, (76, 63, 54), 3, 7, clad, cap=disc("alu", 1), n=8)
    b.box((57, 28, 83), (70, 41, 85), flat("green", 1), south=disc("green", 1, rim=1, bolts=8))                              # manway
    b.box((54, 45, 82), (72, 55, 84), green, south=flat("green", 0) + words("R-101", 0, 3, d=0))
    b.box((83, 34, 56), (84, 40, 62), clad, east=clad + gauge(1, 1, 4))
    # receiver drum on saddles, south-west
    drum(b, (7, 20, 75), 9, 34, green + weld("v", 10) + weld("v", 24), axis="x", cap=disc("green", 1, rim=2, bolts=10), cap2=disc("green", 1, rim=2, bolts=10))
    for x in (12, 32):
        b.box((x, 6, 68), (x + 4, 14, 82), dark)
    b.box((21, 28, 73), (25, 33, 77), clad), handwheel(b, (23, 34, 75), "up", 4)
    b.box((41, 14, 73), (42, 26, 74), flat("glass", 3)), b.box((42, 13, 72), (44, 27, 75), flat("steel", 0), east=flat("steel", 0) + px(1, 2, "glass", 3, 1, 10))
    # pipework: overhead vapour line, transfer line, pump pair, cooling supply
    P = clad + Paint(lambda f: [f.step(x, y, -1) for y in range(f.h) for x in range(f.w) if (y if f.h > f.w else x) % 13 == 12])
    b.box((22, 104, 34), (26, 108, 48), P), b.box((45, 104, 21), (49, 108, 25), P)
    b.box((34, 104, 21), (45, 108, 25), P), b.box((45, 10, 21), (49, 104, 25), P, only=NS + EW)
    b.box((45, 10, 25), (49, 14, 73), P), b.box((42, 14, 69), (49, 18, 73), P)
    b.box((23, 33, 74), (25, 46, 76), P, only=NS + EW), b.box((25, 44, 74), (45, 46, 76), P), 
    for x in (56, 72):                                                                                    # pumps, their motors, isolating valves
        motor(b, (x + 1, 6, 9), (x + 9, 15, 20), "z", "charcoal", 0)
        b.box((x + 1, 6, 21), (x + 9, 18, 28), flat("green", 1), south=disc("green", 1, bolts=6))
        b.box((x + 3, 18, 23), (x + 6, 32, 26), P, only=NS + EW)
        handwheel(b, (x + 5, 25, 28), "south", 3), b.box((x + 4, 24, 26), (x + 5, 25, 28), flat("steel", 1))
    b.box((49, 32, 23), (86, 35, 26), P), b.box((83, 12, 26), (86, 35, 29), P, only=NS + EW)
    # control cabinet, tray, desk
    c = green
    b.box((80, 6, 32), (92, 38, 46), c, up=flat("green", 1), south=c + louvre(2, 5, 8, 9), east=c + door(1, 1, 12, 29) + gauge(5, 7, 4) + lamp(4, 13, "amber") + lamp(7, 13, "go") + sign(5, 18))
    tray(b, (52, 36, 36), (80, 38, 40), "x")
    rail(b, (92, 48), (92, 74), 6, "green", d=1), rail(b, (48, 92), (74, 92), 6, "green", d=1), rail(b, (3, 30), (3, 64), 6, "green", d=1)
    # ports: flanged stubs with a valve on each
    for x in (16, 80):
        for z0, z1, zf in ((0, 6, 0), (88, 96, 94)):
            drum(b, (x, 12, z0), 6, z1 - z0, clad, axis="z", n=8, core=False)
            drum(b, (x, 12, zf), 8, 2, rim=False, side=flat("steel", 0), axis="z", n=8, core=False, **{"cap": disc("steel", 0, bolts=8, inner=(5, "ink", 0)), "cap2": disc("steel", 0, bolts=8, inner=(5, "ink", 0))})
            b.box((x - 5, 6, 3 if z0 == 0 else 84), (x + 5, 18, 8 if z0 == 0 else 89), dark, side=flat("cast", 1) + boltrow(1, 1, 3, 3))
        handwheel(b, (x, 23, 86), "up", 4), b.box((x, 18, 86), (x + 1, 23, 87), flat("steel", 1), only=NS + EW)
    d = m.part("coupling", anim=anim("spin", (63, 0, 63), (0, 1, 0), "work", scale=240))
    drum(d, (63, 90, 63), 3, 2, flat("steel", 1), n=8, cap=disc("steel", 2), core=False)
    return m


def models():
    return [plant()]

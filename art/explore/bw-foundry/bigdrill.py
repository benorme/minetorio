"""Big mining drill: the blind-shaft borer. The electric drill's idea twenty years
on and four times the weight: a welded ring crown on four box columns, four motors
turning one table, a cutterhead three metres across the arms, a gallery for the ore."""
from kit import Model, anim
from kit.paint import Paint
from mining import conveyor, cutter, rock
from painters import (T, add, bars, bead, bolts, box, brushed, chequer, cored, door, fill, grate, hazard, hseam, light, louvre, maker, noise, ore, ribs, run,
                      shade, slots, smudge, turntable, vseam, win)
from shapes import handrail, hcyl, ladder_at, lamp, lathe, nuts, pipe, ring, strut, vcyl

C = (80, 86)


def drill():
    m = Model("big-mining-drill", (5, 5), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    y_ = fill("yellow", .1)
    gr = fill("graphite", 1)
    for x in (2, 134):
        b.box((x, 0, 2), (x + 24, 10, 158), gr + hseam(3) + ribs(26, 3, .8), up=gr + chequer() + hseam(26, 134))
    b.box((26, 0, 136), (134, 10, 158), gr + hseam(3) + ribs(26, 3, .8), up=gr + chequer())
    nuts(b, [(14, 12), (146, 12), (14, 150), (146, 150)], 10, 4, 4)
    # the pit
    lathe(b, C, [(56, 1), (54, 7), (50, 7)], 16, [Paint(rock), ore()], core=False)
    lathe(b, C, [(49, 1), (50, 7)], 16, Paint(rock), inward=True, core=False)
    ring(b, C, 49, 0, 1, fill("oil", -1))
    # box columns, plated knees, the machinery cells between them
    for x in (4, 134):
        for z in (30, 122):
            c = y_ + bead(.6, 2) + hseam(48) + cored(6, 8, 10, 26, 3) + bolts(y=50, pitch=5) + bolts(y=46, pitch=5)
            b.box((x, 10, z), (x + 22, 104, z + 22), c, south=c + (bars(3, 5, 52, 3, 12) if z > 60 else shade(0, 0, 1, 1, 0)), north=c + bars(3, 5, 52, 3, 12) if z < 60 else c, up=y_ + bead(.5, 2) + bolts(y=4, pitch=5))
            b.box((x - 1, 10, z - 1), (x + 23, 16, z + 23), brushed(-.8, "h"))
        out = "west" if x == 4 else "east"
        cell = y_ + vseam(18, 36, 54) + hseam(4) + bolts(y=2, pitch=6)
        b.box((x + 2, 10, 52), (x + 20, 62, 122), cell, up=y_ + bolts(y=2, pitch=6) + slots((0,) * 11 + (-1,)),
              **{out: cell + door(1, 10, 16, 32) + louvre(21, 9, 13, 21) + louvre(39, 9, 13, 21) + door(55, 10, 14, 32) + light(22, 36, 4, 2, "cold", 5) + light(28, 36, 4, 2, "cold", 5) + maker("M3", 24, 40)})
        for z0, z1 in ((66, 52), (108, 122)):
            strut(b, "x", (x + 5, x + 17), (62, z0), (100, z1), y_ + bead(.6, 1), 10)
    # crown: a round box girder, open down the middle
    rm = y_ + hseam(3, -5) + ribs(28, 2, .7, start=12) + bolts(y=1, pitch=5) + bolts(y=-3, pitch=5)
    lathe(b, C, [(74, 100), (74, 120)], 16, rm + sum_([bars(3, 16 + 112 * k, 6, 3, 9) + maker("M3", 70 + 112 * k, 6) for k in range(4)]), core=False)
    lathe(b, C, [(52, 100), (52, 120)], 16, fill("yellow", -.6) + hseam(3), inward=True, core=False)
    top = y_ + bolts(y=6, pitch=12) + vseam(74) + hseam(74)
    ring(b, C, 74, 51.5, 120, fill("yellow", .1) + Paint(lambda f: [add(f, x, y, -1) for y in range(f.h) for x in range(f.w) if abs(((x - 73.5) ** 2 + (y - 73.5) ** 2) ** .5 - 63) < .6] and None))
    ring(b, C, 74, 51.5, 100, fill("yellow", -.8), end=0)
    b.box((30, 100, 80), (130, 108, 92), gr + hseam(2), up=gr), b.box((74, 100, 36), (86, 108, 136), gr + hseam(2), up=gr)
    # four drives, sealed, one light each
    for x, z in ((36, 42), (124, 42), (36, 130), (124, 130)):
        vcyl(b, (x, z), 12, 120, 126, brushed(-.4, "h"), n=8)
        vcyl(b, (x, z), 10, 126, 144, gr + slots((.8, .8, -1.4)) + box(0, 5, 200, 1, "cold", 0), n=8)
        vcyl(b, (x, z), 10, 144, 148, brushed(.2, "h"), fill("graphite", 1.6) + slots((.6, .6, -1.2)), n=8)
    # winder house and driver's cabin across the back
    h = y_ + hseam(4)
    b.box((30, 10, 132), (102, 50, 156), h, south=h + vseam(24, 48) + door(4, 8, 16, 32) + louvre(28, 10, 16, 21) + louvre(52, 10, 16, 21) + light(9, 5, 5, 2, "go", 0), up=y_ + bolts(y=2, pitch=6) + bars(3, 6, -4, 3, 8) + vseam(24, 48))
    cb = y_ + hseam(30, 34) + bolts(y=36, pitch=5) + louvre(5, 38, 12, 6) + bolts(y=46, pitch=5)
    b.box((102, 10, 130), (132, 58, 156), cb, south=cb + win(3, 8, 24, 20) + light(5, 9, 20, 2, "cold", 5) + light(6, 23, 9, 4, "cold", 3) + light(18, 25, 7, 2, "amber", 0), east=cb + win(3, 8, 20, 20) + light(5, 9, 16, 2, "cold", 5), north=cb + win(3, 8, 24, 20), up=gr)
    b.box((100, 58, 128), (134, 62, 158), brushed(-.3, "h"), up=y_ + bolts(y=2, pitch=6), down=gr)
    b.box((104, 28, 156), (130, 29, 158), brushed(0)), lamp(b, (106, 55, 156), (128, 57, 158), "cold", 6)
    ladder_at(b, (108, 62, 146), (118, 130, 147), "safety", -.2)
    # the ore gallery, north
    conveyor(b, 56, 104, 10, 40, 38, 13)
    for x in (50, 102):
        b.box((x, 0, 1), (x + 8, 44, 24), y_ + hseam(3) + bead(.6, 2), up=y_)
    b.box((50, 44, 0), (110, 56, 26), y_ + hseam(3), up=y_ + bolts(y=2, pitch=6) + bars(3, None, 8, 3, 9), north=hazard(0, 0, 60, 12, 5), down=fill("yellow", -1) + light(None, 6, 34, 3, "cold", 6))
    # what turns
    a = m.part("cutter", anim=anim("spin", (C[0], 0, C[1]), (0, 1, 0), "work", scale=90))
    cutter(m, a, C, 46, 4, 26)
    lathe(a, C, [(26, 26), (12, 48)], 16, y_ + bolts(y=2, pitch=5) + hseam(12))
    vcyl(a, C, 10, 47, 112, brushed(-.3) + hseam(20, 42) + shade(0, 0, 200, 10, -1), n=16)
    lathe(a, C, [(49, 108), (49, 116)], 16, gr + slots((.9, .9, -1.2), "v"), core=False)
    ring(a, C, 49, 0, 116, turntable("graphite", 6, "yellow", 16, 1.2, 7)), ring(a, C, 49, 0, 108, fill("graphite", 0), end=0)
    vcyl(a, C, 15, 116, 126, brushed(-.2, "h") + bolts(y=3, pitch=6), brushed(-.4), n=16)
    vcyl(a, C, 7, 126, 134, brushed(-.6), brushed(.4), n=8)
    return m


def sum_(ps):
    out = ps[0]
    for p in ps[1:]:
        out = out + p
    return out


def models():
    return [drill()]

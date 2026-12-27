"""Chemical plant: one big jacketed reactor on a green deck. A slim lagged
column, a receiver and an overhead main serve it; nothing competes with it."""
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, bolts, box, chequer, dial, door, fill, grate, hseam, lagged, lagging, light, louvre, run, shade, slots, text, vseam)
from shapes import FACES, cone, fence, hcyl, ladder_at, lamp, pipe, strut, swanneck, vcyl


def plant():
    m = Model("chemical-plant", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    g = lambda d=.4: fill("green", d)                            # noqa: E731
    b.box((2, 0, 2), (94, 7, 94), fill("char", 0) + shade(0, 1, 92, 5, -1) + bolts(y=3, pitch=12, d=1.8),
          up=fill("char", .4) + grate() + box(0, 0, 92, 8, "green", .3) + box(0, -1, 92, 8, "green", .3) + box(0, 0, 8, 92, "green", .3) + box(-1, 0, 8, 92, "green", .3) + box(30, 0, 5, 92, "green", .3) + box(0, 38, 92, 5, "green", .3))
    # reactor: unrolled 160 wide, south at 80
    R = (58, 54)
    for x, z in ((40, 36), (72, 36), (40, 68), (72, 68)):
        b.box((x, 7, z), (x + 5, 24, z + 5), fill("char", .3))
    cone(b, R, 12, 25, 12, 20, g(-.3))
    sh = (g(.5) + vseam(20, 60, 100, 140) + hseam(7, 34) + box(0, 20, 160, 4, "steel", -.4) + bolts(y=21, pitch=6) + text("R2", 66, 11) + bars(2, 78, 9, 3, 9) + run(94, 8, 16) + run(112, 8, 22) + run(50, 8, 15))
    vcyl(b, R, 25, 19, 60, sh)
    vcyl(b, R, 27, 58, 63, fill("char", .5) + bolts(y=1, pitch=4, d=1.6), fill("char", .5) + bolts(y=2, pitch=5), down=("char", -1.5), rim=False)
    cone(b, R, 25, 13, 63, 71, g(.7) + hseam(2))
    vcyl(b, R, 13, 70, 74, fill("char", .5) + bolts(y=1, pitch=4), g(.8) + bolts(y=3, pitch=5), n=8, rim=False)
    b.box((52, 74, 48), (64, 80, 60), fill("char", .4) + hseam(3))
    vcyl(b, R, 6, 82, 97, g(.4) + slots((.4, -1.1), "v"), fill("char", .8), n=8, rim=False)
    # column with one platform
    C = (18, 20)
    vcyl(b, C, 10, 7, 20, g(.1) + bolts(y=9, pitch=4), n=16)
    vcyl(b, C, 10, 20, 108, lagging(.1, 13, "alu", 21) + run(30, 21, 16) + run(38, 45, 20))
    vcyl(b, C, 11, 106, 112, g(.5) + bolts(y=2, pitch=4), n=16, down=("green", -1))
    cone(b, C, 10, 4, 111, 116, g(.7), n=8)
    vcyl(b, C, 4, 115, 119, g(.5), g(.8), n=8, rim=False)
    lamp(b, (16, 119, 18), (20, 122, 22), "red", 0)
    b.box((3, 78, 5), (36, 81, 38), g(.4), up=fill("char", .6) + grate() + box(0, 0, 33, 3, "green", .5) + box(0, -1, 33, 3, "green", .5) + box(0, 0, 3, 33, "green", .5) + box(-1, 0, 3, 33, "green", .5), down=fill("char", -.5))
    fence(b, 3, 5, 36, 38, 81)
    ladder_at(b, (14, 7, 32), (22, 96, 33))
    lamp(b, (32, 75, 34), (35, 78, 37))
    # receiver along the west
    hcyl(b, "z", (28, 17), 10, 48, 90, lambda a: ("char", .4) if a in (9, 10, 31, 32) else ("green", .5), (g(.3), g(.3) + bolts(y=9, pitch=3) + box(6, 6, 8, 8, "steel", -.5)), n=8)
    for z in (55, 77):
        b.box((9, 7, z), (25, 20, z + 5), fill("char", .2))
    # overhead main: one lagged line from the column to the reactor, one return
    pipe(b, [(28, 100, 20), (44, 100, 20), (44, 68, 20), (44, 68, 40)], 5, "alu", .1)
    pipe(b, [(17, 38, 62), (17, 46, 62), (33, 46, 62)], 4, "alu", -.1)
    # connections at the plot edge
    pipe(b, [(80, 12, 8), (80, 12, 30)], 5, "alu", -.2), pipe(b, [(80, 12, 88), (80, 12, 76)], 5, "alu", -.2), pipe(b, [(16, 12, 88), (16, 20, 88)], 5, "alu", -.2)
    for x, z0, z1 in ((16, 1, 9), (80, 1, 9), (16, 87, 95), (80, 87, 95)):
        hcyl(b, "z", (12, x), 6, z0, z1, lambda a: ("steel", -.5), n=8, under=False)
        z = 0 if z0 == 1 else 94
        b.box((x - 8, 4, z), (x + 8, 20, z + 2), fill("steel", -.6) + bolts(y=1, pitch=6, d=1.5) + bolts(y=-3, pitch=6, d=1.5))
    # pump and gauge board
    hcyl(b, "x", (14, 20), 5, 50, 68, lambda a: ("green", (.6, -.8)[a % 2] if 2 < a < 13 else .3), (g(), g()), n=8)
    b.box((44, 7, 14), (51, 21, 26), fill("iron", .4) + bolts(y=2, pitch=3))
    cab = fill("char", .6)
    b.box((84, 7, 40), (93, 38, 66), cab, east=cab + dial(3, 3, 3, 1) + dial(11, 3, 2, 2) + dial(18, 3, 2, 3) + light(12, 10, 2, 1, "go", 0) + louvre(3, 14, 20, 12), south=cab + louvre(1, 4, 7, 9), up=g(.5))
    swanneck(b, 88, 7, 88, 40, (-1, 0))
    s = m.part("agitator", anim=anim("spin", (R[0], 0, R[1]), (0, 1, 0), "work", scale=360))
    s.box((R[0] - 3, 80, R[1] - 3), (R[0] + 3, 82, R[1] + 3), fill("steel", .8))
    return m


def models():
    return [plant()]

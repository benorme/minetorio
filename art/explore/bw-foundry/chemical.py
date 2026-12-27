"""Chemical plant: a riveted absorption column, a cast reaction kettle on four legs
and a receiver, tied by a few heavy lines. The refinery's small relative."""
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, bead, bolts, box, chequer, cored, door, fill, flange, grate, hazard, hseam, light, louvre, maker, ribs, run, shade,
                      slots, smudge, vseam)
from refinery import G, courses
from shapes import handrail, hcyl, hoop, ladder_at, lamp, lathe, pipe, ring, slab, strut, vcyl


def handwheel(p, x, y, z):
    p.box((x - 1, y, z - 1), (x + 1, y + 4, z + 1), fill("steel", 0), only=("east", "south", "west", "north"))
    p.box((x - 3, y + 4, z - 3), (x + 3, y + 5, z + 3), fill("valve", 0), up=Paint(lambda f: [f.set(i, j, T("valve", 1)) if (i in (0, 5)) != (j in (0, 5)) or i in (2, 3) or j in (2, 3) else f.set(i, j, None if i in (0, 5) and j in (0, 5) else T("oil", 0)) for j in range(6) for i in range(6)] and None))


def plant():
    m = Model("chemical-plant", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    slab(b, 1, 1, 95, 95, 4, 1)
    b.box((5, 4, 5), (91, 5, 91), None, only=("up",), up=G(-.3) + chequer() + box(3, 3, 80, 80, "char", 0) + grate() + smudge(56, 58, 34, 30, -1))
    b.box((3, 4, 3), (93, 7, 6), G(.2), up=G(.3)), b.box((3, 4, 90), (93, 7, 93), G(.2), up=G(.3)), b.box((3, 4, 6), (6, 7, 90), G(.2), up=G(.3)), b.box((90, 4, 6), (93, 7, 90), G(.2), up=G(.3))
    # column
    C = (26, 27)
    lathe(b, C, [(17, 4), (15, 7), (15, 18)], 8, [fill("iron", .2), fill("iron", .2) + ribs(8, 2, .7) + bolts(y=1, pitch=5)])
    lathe(b, C, [(13, 18), (13, 114), (9, 120)], 16, [courses(1, 4, (20, 44, 68)) + run(20, 20, 18) + run(44, 44, 22) + bars(2, 36, 50, 3, 9), G(.3) + bolts(y=1, pitch=4)], cap=G(.4) + bolts(y=3, pitch=5))
    for y in (18, 60, 110):
        hoop(b, C, 12, 15, y, y + 4, fill("char", .4) + bolts(y=1, pitch=4, d=1.6), fill("char", .6), fill("char", -1), n=16 if y == 110 else 8)
    lamp(b, (25, 120, 26), (28, 123, 29), "red", 0)
    b.box((7, 78, 8), (45, 81, 46), fill("char", .3), up=fill("char", .6) + grate(), down=fill("char", -.5))
    handrail(b, (7, 81, 45), (34, 98, 46)), handrail(b, (44, 81, 8), (45, 98, 46)), handrail(b, (7, 81, 8), (8, 98, 46)), handrail(b, (7, 81, 8), (45, 98, 9))
    ladder_at(b, (35, 5, 46), (43, 98, 47))
    for x in (10, 38):
        strut(b, "x", (x, x + 3), (62, 36), (79, 44), fill("char", .2), 3)
    # kettle: cast jacket, a dished lid with ribs, its drive on top
    R = (64, 60)
    for x in (45, 76):
        for z in (41, 72):
            b.box((x, 5, z), (x + 7, 26, z + 7), fill("iron", .3) + bead(.5, 1), up=fill("iron", .4))
    lathe(b, R, [(15, 13), (22, 21), (22, 52)], 16, [G(-.6), G() + vseam(18, 54, 90, 126) + bolts(y=2, pitch=4) + box(0, 14, 200, 4, "char", .3) + bolts(y=15, pitch=5) + maker("C2", None, 3) + run(90, 4, 9) + run(50, 18, 12) + run(104, 18, 12)])
    hoop(b, R, 20, 25, 52, 58, fill("iron", .5) + bolts(y=2, pitch=4, d=1.8), fill("iron", .6) + bolts(y=2, pitch=5), fill("iron", -1.3))
    lathe(b, R, [(21, 58), (17, 64), (9, 67)], 16, [G(.2) + ribs(8, 2, .7, start=3), G(.3) + ribs(4, 1, .5, start=1)], cap=G(.3))
    vcyl(b, R, 7, 66, 76, fill("iron", .5) + bolts(y=1, pitch=4), fill("iron", .3), n=8)
    vcyl(b, R, 7, 79, 96, fill("char", .4) + slots((.7, -1.2), "v"), fill("char", .8), n=8)
    # receiver on cast saddles
    hcyl(b, "z", (30, 17), 11, 52, 88, lambda a: ("char", .5) if a in (8, 9, 27, 28) else ("green", -1.2 if a == 18 else .1), (G() + bead(.5, 1), G() + bolts(y=10, pitch=3, start=3) + box(7, 7, 8, 6, "iron", .4)), n=16)
    for z in (57, 77):
        b.box((8, 5, z), (26, 24, z + 6), fill("iron", .2) + bead(.5, 1))
    # lines
    A = ("alu", -.6)
    pipe(b, [(38, 104, 27), (64, 104, 27), (64, 62, 27), (64, 62, 44)], 6, *A)
    pipe(b, [(17, 40, 58), (17, 52, 58), (17, 52, 38)], 5, *A)
    pipe(b, [(27, 24, 68), (44, 24, 68)], 5, "iron", .8)
    pipe(b, [(80, 12, 9), (80, 12, 22), (80, 38, 22), (80, 38, 50)], 5, "iron", .8)
    handwheel(b, 80, 41, 34), handwheel(b, 36, 27, 68)
    cab = fill("char", .5)
    b.box((84, 7, 48), (91, 40, 68), cab, up=cab, east=cab + door(2, 3, 16, 28) + light(5, 6, 3, 1, "go", 0) + light(10, 6, 3, 1, "amber", 0) + box(5, 11, 9, 4, "glass", 0))
    for x, z0, z1 in ((16, 1, 9), (80, 1, 9), (16, 87, 95), (80, 87, 95)):
        hcyl(b, "z", (12, x), 6, z0, z1, lambda a: ("steel", -.5), n=8, under=False)
        z = 0 if z0 == 1 else 94
        b.box((x - 8, 4, z), (x + 8, 20, z + 2), fill("steel", -.7), **{"north" if z == 0 else "south": flange(6)})
    for x in (7, 42):
        lamp(b, (x, 95, 43), (x + 3, 98, 46))
    s = m.part("agitator", anim=anim("spin", (R[0], 0, R[1]), (0, 1, 0), "work", scale=360))
    s.box((R[0] - 4, 76, R[1] - 4), (R[0] + 4, 79, R[1] + 4), fill("steel", .4))
    return m


def models():
    return [plant()]

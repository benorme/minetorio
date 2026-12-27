"""Oil refinery: one crude unit. A tall fractionating column stands through a
steel structure that carries everything else: the fired heater that feeds it,
the exchangers under the pipe rack and the fan coolers along its roof."""
from kit import Model, anim
from kit.paint import Paint
from painters import (bars, bolts, box, door, fan, fill, grate, h01, hseam, light, louvre, ribs, run, shade, slots,
                      smudge, text, vseam)
from shapes import handrail, hcyl, ladder_at, lamp, pipe, slope, strut, vcyl
from forms import cone, flat_ring
from chemical import valve

C = (52, 54)


def g(d=.1):
    return fill("green", d)


def gallery(b, y, r, sides="nesw"):
    """A square working platform round the column, with rails and brackets."""
    x0, x1, z0, z1 = C[0] - r, C[0] + r, C[1] - r, C[1] + r
    b.box((x0, y, z0), (x1, y + 3, z1), g(.3) + shade(0, 2, 2 * r, 1, -1), up=fill("char", .6) + grate() + box(0, 0, 2 * r, 3, "green", .3) + box(0, -1, 2 * r, 3, "green", .3) + box(0, 0, 3, 2 * r, "green", .3) + box(-1, 0, 3, 2 * r, "green", .3), down=fill("char", -.5))
    for k, lo, hi in (("n", (x0, z0), (x1, z0 + 1)), ("s", (x0, z1 - 1), (x1, z1)), ("w", (x0, z0), (x0 + 1, z1)), ("e", (x1 - 1, z0), (x1, z1))):
        if k in sides:
            handrail(b, (lo[0], y + 3, lo[1]), (hi[0], y + 20, hi[1]))


def refinery():
    m = Model("oil-refinery", (5, 5), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    dk = lambda d=.2: fill("char", d)                             # noqa: E731
    beams = sum((box(x, 0, 5, 156, "green") for x in (0, 74, 151)), sum((box(0, y, 156, 5, "green") for y in (84, 151)), box(0, 0, 156, 5, "green")))
    b.box((2, 0, 2), (158, 6, 158), dk(0) + shade(0, 1, 156, 4, -1) + bolts(y=3, pitch=12, d=1.8), up=fill("char", .5) + grate() + beams)
    # main column: green skirt, lagged shell in two diameters, green head
    b.box((C[0] - 24, 6, C[1] - 24), (C[0] + 24, 9, C[1] + 24), fill("concrete", 0))
    vcyl(b, C, 20, 9, 34, g() + bolts(y=2, pitch=4) + bolts(y=21, pitch=4) + vseam(20, 84) + box(60, 6, 8, 12, "char", -1) + text("C1", 72, 9) + run(92, 3, 16))
    lag = lambda n, h, runs: fill("alu", 0) + hseam(*range(12, h, 14)) + slots((0,) * 15 + (-.8,), "v") + shade(0, 0, n, 1, 1) + sum((run(x, y, q) for x, y, q in runs[1:]), run(*runs[0]))    # noqa: E731
    vcyl(b, C, 20, 34, 118, lag(128, 84, ((30, 26, 24), (70, 12, 30), (84, 54, 24), (12, 40, 30), (110, 26, 18))))
    cone(b, C, 20, 15, 118, 128, g(.3) + bolts(y=1, pitch=4) + bolts(y=-3, pitch=4))
    vcyl(b, C, 15, 128, 186, lag(96, 58, ((20, 12, 26), (52, 26, 24), (66, 0, 20))))
    vcyl(b, C, 15, 186, 202, g(.3) + hseam(3) + bolts(y=13, pitch=4) + bars(2, 49, 5, 3, 8) + bars(2, 73, 5, 3, 8), g(.4))
    cone(b, C, 15, 6, 202, 208, g(.4), 16)
    vcyl(b, C, 5, 207, 212, dk(.5), dk(.7), n=8, rim=False)
    lamp(b, (51, 212, 53), (54, 216, 56), "red", 0)
    for y, r in ((62, 32), (112, 30), (176, 25)):
        gallery(b, y, r)
        for x in (C[0] - 16, C[0] + 13) if r > 25 else ():
            strut(b, "x", (x, x + 3), (y - 14, C[1] + 16), (y + 1, C[1] + r - 3), dk(.2), 3)
    ladder_at(b, (68, 6, 82), (76, 79, 83)), ladder_at(b, (36, 62, 80), (44, 129, 81)), ladder_at(b, (60, 112, 75), (68, 193, 76))
    for y, r in ((82, 32), (132, 30)):
        lamp(b, (C[0] + r - 3, y - 2, C[1] + r - 3), (C[0] + r, y + 1, C[1] + r))
    # side stripper, fed from the column at two levels
    S = (112, 40)
    vcyl(b, S, 12, 6, 20, g() + bolts(y=2, pitch=4) + bolts(y=11, pitch=4), g(0), n=8)
    vcyl(b, S, 10, 20, 92, g(.1) + hseam(18, 36, 54) + bolts(y=20, pitch=4) + text("C2", 34, 24) + run(20, 19, 20) + run(50, 37, 14, w=2))
    vcyl(b, S, 10, 92, 100, g(.3) + bolts(y=2, pitch=4), g(.4) + bolts(y=3, pitch=5))
    pipe(b, [(70, 96, 40), (112, 96, 40)][:2], 5, "alu", -.4), pipe(b, [(70, 50, 34), (102, 50, 34)], 5, "alu", -.4)
    # pipe rack along the south: steel bents, exchangers below, two decks of pipe, coolers on top
    for x in (8, 48, 88):
        for z in (108, 150):
            b.box((x, 6, z), (x + 5, 78, z + 5), dk(.3) + bolts(x=2, pitch=9))
        b.box((x, 46, 113), (x + 5, 51, 150), g(.1))
    for y in (46, 73):
        for z in (108, 150):
            b.box((6, y, z), (95, y + 5, z + 5), g(.2) + bolts(y=2, pitch=8))
    for i, z in enumerate((117, 124, 132, 141)):
        r = (5, 4, 6, 4)[i]
        b.box((4, 51, z), (98, 51 + r, z + r), fill(("alu", "steel", "alu", "rust")[i], (0, -.6, -.3, -.2)[i]) + slots((0,) * 23 + (-1.6,), "v"))
    for i, z in enumerate((120, 140)):
        hcyl(b, "x", (20, z), 10, 12, 92, lambda a: ("char", .5) if a in (10, 11, 68, 69) else ("green", -1.2 if a in (3, 38, 76) else .1), (g() + bolts(y=9, pitch=3, start=3), g() + bolts(y=9, pitch=3, start=3) + box(6, 5, 8, 6, "steel", -.4)))
        for x in (24, 72):
            b.box((x, 6, z - 8), (x + 5, 13, z + 8), dk(.2))
    cl = g(.2)
    b.box((6, 78, 106), (96, 92, 156), cl, south=cl + ribs(15, 2, .6) + shade(0, 11, 90, 3, -1), north=cl + ribs(15, 2, .6), east=cl + ribs(12, 2, .6), west=cl + ribs(12, 2, .6), down=fill("alu", -1.4) + slots((.5, -1)),
          up=g(.3) + box(4, 6, 38, 38, "char", -1.6) + box(48, 6, 38, 38, "char", -1.6) + vseam(44))
    for i, x in enumerate((29, 73)):
        cone(b, (x, 131), 19, 19, 92, 96, g(.4), core=False), flat_ring(b, (x, 131), 19, 17, 96, up=g(.6)), cone(b, (x, 131), 17, 17, 92, 96, dk(-1), inside=True)
        m.part("fan%d" % i, anim=anim("spin", (x, 0, 131), (0, 1, 0), "work", scale=300 * (1 - 2 * i))).box((x - 16, 94, 115), (x + 16, 95, 147), fan("steel", .2, 6), only=("up", "down"), solid=False)
    # overhead vapour line: column head down to the coolers, the line that ties it together
    pipe(b, [(52, 194, 60), (52, 194, 92), (52, 98, 92), (52, 86, 92), (52, 86, 108)][:3], 8, "alu", .2)
    b.box((48, 84, 88), (56, 98, 106), fill("alu", .2) + hseam(3))
    pipe(b, [(18, 66, 108), (18, 66, 54), (34, 66, 54)], 5, "alu", -.3)
    # fired heater: a black box on legs with its burners lit, a sloped shoulder, one stack
    hx = dk(.5) + ribs(17, 2, .7, start=8) + hseam(18)
    for x in (108, 146):
        for z in (100, 146):
            b.box((x, 6, z), (x + 6, 20, z + 6), dk(.3))
    glow = Paint(lambda f: [f.set(x, y, ("fire", 3 if h01(x // 2, 1) > .5 and y > 1 else 2 if y > 0 else 1, 1)) for y in range(f.h) for x in range(f.w) if x % 9 < 6] and None)
    sight = sum((light(x, 26, 5, 3, "fire", 3) for x in (17, 30)), light(4, 26, 5, 3, "fire", 3))
    b.box((106, 20, 98), (154, 62, 154), hx, south=hx + sight + text("H1", 4, 5) + bars(2, -4, 4, 3, 8), east=hx + sight + light(43, 26, 5, 3, "fire", 3), north=hx + sight, west=hx, down=fill("brick", -1), up=dk(.4))
    b.box((112, 14, 104), (148, 20, 148), None, side=fill("oil", 0) + glow, only=("north", "south", "east", "west"), solid=False)
    b.box((104, 60, 96), (156, 64, 156), g(.2) + bolts(y=1, pitch=6), up=g(.2))
    slope(b, (110, 104), (150, 148), 64, 16, (10, 12), dk(.6) + hseam(8))
    b.box((120, 78, 116), (140, 84, 136), g(.2) + bolts(y=2, pitch=4), up=g(.3))
    vcyl(b, (130, 126), 7, 84, 156, fill("steel", -.7) + hseam(18, 38) + smudge(24, 0, 60, 22, -2) + box(0, 3, 60, 5, "safety", 0) + run(20, 20, 20) + run(33, 40, 20), None, n=8)
    vcyl(b, (130, 126), 8, 153, 157, dk(.4), fill("oil", 0) + Paint(lambda f: [f.set(x, y, ("fire", int(h01(x, y, 6) > .5), 1)) for y in range(5, f.h - 5) for x in range(5, f.w - 5)] and None), n=8, down=("char", -1.4))
    pipe(b, [(106, 40, 108), (90, 40, 108), (90, 40, 66), (72, 40, 66)], 7, "alu", 0)                    # transfer line into the column
    pipe(b, [(130, 50, 98), (130, 50, 80), (130, 12, 80), (84, 12, 80)], 5, "steel", -.6)
    # feed pumps and panel in the clear bay on the east
    for z in (66, 84):
        hcyl(b, "x", (14, z), 5, 134, 150, lambda a: ("green", (.6, -1)[a % 2] if 2 < a < 13 else 0), (g(), g()), n=8, under=False)
    b.box((132, 6, 60), (152, 9, 90), dk(0))
    cab = dk(.5)
    b.box((138, 6, 28), (154, 40, 48), cab, east=cab + door(2, 2, 16, 30) + light(5, 5, 3, 1, "go", 0) + light(11, 5, 3, 1, "amber", 0) + box(5, 9, 10, 4, "glass", 0), south=cab + louvre(3, 5, 10, 12))
    # connections: three in on the north, two out on the south
    for x, z in ((16, 0), (80, 0), (144, 0), (48, 1), (112, 1)):
        z0, z1, f = (1, 10, 0) if not z else (150, 159, 158)
        hcyl(b, "z", (12, x), 6, z0, z1, lambda a: ("steel", -.5), n=8, under=False)
        b.box((x - 8, 4, f), (x + 8, 20, f + 2), fill("steel", -.7) + bolts(y=1, pitch=6, d=1.5) + bolts(y=-3, pitch=6, d=1.5))
    pipe(b, [(16, 12, 10), (16, 12, 44), (32, 12, 44)], 5, "steel", -.6), pipe(b, [(80, 12, 10), (80, 12, 40), (100, 12, 40)], 5, "steel", -.6), pipe(b, [(144, 12, 10), (144, 12, 22), (112, 12, 22), (112, 12, 30)], 5, "steel", -.6)
    valve(b, 16, 15, 26), valve(b, 80, 15, 24), valve(b, 126, 15, 22)
    return m


def models():
    return [refinery()]

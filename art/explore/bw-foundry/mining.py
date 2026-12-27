"""Electric mining drill: a rotary shaft borer. Two cast A-frames carry a crown;
the bull wheel on it turns a kelly and the cutterhead in the open pit below. The
cut goes up a stub conveyor and out over the north edge. Always: north is ore."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, bead, bolts, box, chequer, cored, door, fill, turntable, h01, hazard, hseam, light, louvre, machined, maker, noise, ore,
                      ribs, riveted, run, shade, slots, smudge, vseam)
from shapes import hcyl, hoop, ladder_at, lamp, lathe, nuts, pipe, ring, strut, vcyl

C = (48, 54)


def rock(f):
    """The wall of the pit: beds of broken rock, wet and dark going down."""
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("dirt" if noise(x, y, 5, 3) > .4 else "stone", 2.2 * (noise(x, y * 2, 4, 9) - .5) - .6 * y / f.h + .4 * (h01(x, y, 2) - .5)))


def picks(rows, pitch, m="iron"):
    """A cutter drum's side: raking rows of tungsten picks in black pockets."""
    def fn(f):
        fill(m, -.3)(f)
        for y in range(f.h):
            for x in range(f.w):
                k = (x + y * 2) % pitch
                if k < 2:
                    f.set(x, y, T("steel", 1.7 if k == 0 and y % 4 < 2 else .2))
                elif k < 4:
                    add(f, x, y, -1.6)
    return Paint(fn)


def cutter(m, a, c, r, y0, y1, tone=0):
    """The cutterhead: a dished steel wheel with picks round the rim and four arms of disc cutters."""
    n = 16
    lathe(a, c, [(r - 3, y0), (r, y0 + 3), (r, y1 - 2), (r - 3, y1)], n, [picks(3, 8), picks(3, 8), fill("iron", .8)])

    def top(f):
        fill("iron", -.2)(f)
        k = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x + .5 - k, y + .5 - k
                q = math.hypot(dx, dy)
                t = min(abs(dx), abs(dy))
                if t < k * .16 and q > 5:
                    f.set(x, y, T("yellow", .5 if t < k * .16 - 1.5 else -.8))
                elif q > k - 3:
                    add(f, x, y, .9 if q > k - 1.5 else -.6)
                elif int(math.degrees(math.atan2(dy, dx)) // 15) % 2 and q > k * .55:
                    f.set(x, y, T("oil", .6))
    ring(a, c, r - 2.6, 0, y1, Paint(top), n=n)


def conveyor(b, x0, x1, y0, z0, L, rise, load=True):
    """The discharge: a troughed belt climbing north between deep side plates."""
    pivot = ((x0 + x1) // 2, y0, z0)
    ang = math.degrees(math.asin(rise / L))
    with b.rotated("x", ang, pivot):
        side = fill("yellow", .1) + bolts(y=2, pitch=7) + hseam(-3)
        for x in (x0, x1 - 3):
            b.box((x, y0 - 5, z0 - L), (x + 3, y0 + 8, z0), side, up=fill("yellow", .5), down=fill("yellow", -1))
        b.box((x0 + 3, y0 - 4, z0 - L), (x1 - 3, y0, z0), fill("rubber", .5), up=fill("rubber", .6), down=fill("rubber", -1))
        if load:
            b.box((x0 + 5, y0, z0 - L + 1), (x1 - 5, y0 + 4, z0), ore(), only=("up", "north", "east", "west"))


def drill():
    m = Model("electric-mining-drill", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    y_ = fill("yellow", .1)
    # two cast sole plates and a back girder; the ground is open between them
    for x in (2, 78):
        cs = fill("iron", .2) + hseam(3) + ribs(15, 3, .6, start=6)
        b.box((x, 0, 2), (x + 16, 10, 94), cs, up=fill("iron", .3) + machined(None, 22, 10, 14) + machined(None, 62, 10, 14))
    b.box((18, 0, 82), (78, 8, 94), fill("iron", .1) + hseam(3) + ribs(15, 3, .6), up=fill("iron", .2) + chequer())
    nuts(b, [(10, 12), (10, 52), (86, 12), (86, 52)], 10)
    # the pit: a bank of spoil, a throat of rock, black at the bottom
    lathe(b, C, [(31, 1), (29, 5), (25, 5)], 16, [Paint(rock), ore()], core=False)
    lathe(b, C, [(24, 1), (25, 5)], 16, Paint(rock), inward=True, core=False)
    ring(b, C, 24, 0, 1, fill("oil", -1))
    # cast A-frames: heavy legs, a cored web between them
    leg = y_ + bead(.7, 2)
    for x, face in ((4, "west"), (80, "east")):
        for z, top in ((30, 44), (78, 64)):
            strut(b, "x", (x, x + 12), (10, z), (84, top), leg + run(4 + z % 5, 12, 22), 14)
        b.box((x + 1, 38, 38), (x + 11, 50, 70), y_ + hseam(2, -3), **{face: y_ + cored(5, 3, 9, 6) + cored(18, 3, 9, 6)})
        b.box((x - 1, 82, 34), (x + 13, 94, 74), y_ + hseam(3) + bolts(y=7, pitch=6), up=fill("yellow", .2) + bolts(y=2, pitch=8),
              **{face: y_ + hseam(3) + maker("M2", None, 2) + bolts(y=7, pitch=8)})
    # crown: two girders across, the wheel bearing between
    for z in (34, 64):
        b.box((17, 82, z), (79, 93, z + 10), y_ + hseam(2, -3), up=fill("yellow", .1) + bolts(y=2, pitch=8) + bolts(y=-3, pitch=8),
              south=y_ + hseam(2, -3) + (bars(2, 5, 3, 3, 5) + run(30, 3, 7) if z == 64 else shade(0, 0, 1, 1, 0)), down=fill("yellow", -1) + light(None, 4, 30, 2, "sodium", 1))
    vcyl(b, C, 12, 70, 95, fill("iron", .3) + hseam(8) + bolts(y=3, pitch=5) + bolts(y=20, pitch=5), fill("iron", .2), n=8)
    lathe(b, C, [(31, 93), (31, 103)], 16, y_ + hseam(-2) + bolts(y=2, pitch=6), core=False), lathe(b, C, [(28, 95), (28, 103)], 16, fill("yellow", -1), inward=True, core=False)
    ring(b, C, 31, 27, 103, fill("yellow", .5)), ring(b, C, 31, 12, 93, fill("iron", -1), end=0)       # guard round the bull wheel
    # drive motor on the crown's back edge, its pinion in mesh with the wheel
    b.box((36, 74, 74), (60, 94, 92), fill("iron", .3) + bead(.6, 2), up=fill("iron", .4) + bolts(y=2, pitch=5))
    vcyl(b, (48, 83), 8, 94, 114, fill("char", .5) + slots((.7, -1.3), "v") + box(0, 0, 80, 3, "char", .8) + box(0, 17, 80, 3, "char", .8), fill("char", .9) + slots((.5, -1)), n=8)
    # switch house at the back, low between the frames
    h = y_ + hseam(3)
    b.box((24, 8, 80), (72, 38, 93), h, south=h + vseam(24) + door(4, 5, 14, 24) + louvre(28, 7, 15, 12) + light(29, 23, 3, 1, "go", 0) + light(34, 23, 3, 1, "amber", 0) + run(24, 4, 16),
          up=fill("yellow", .2) + bars(2, 5, 3, 3, 6) + hseam(-3))
    pipe(b, [(66, 38, 86), (66, 84, 86), (58, 84, 86)][:2], 3, "iron", .8)
    lamp(b, (30, 38, 92), (42, 41, 94))
    # discharge to the north
    conveyor(b, 34, 62, 7, 32, 28, 9)
    b.box((30, 0, 1), (35, 26, 6), fill("iron", .4) + bolts(x=1, pitch=5)), b.box((61, 0, 1), (66, 26, 6), fill("iron", .4) + bolts(x=1, pitch=5))
    b.box((29, 26, 0), (67, 33, 7), y_, up=y_ + bolts(y=2, pitch=6), north=hazard(0, 0, 38, 7), south=y_, down=fill("yellow", -1) + light(None, 3, 20, 2, "sodium", 1))
    # what turns
    a = m.part("cutter", anim=anim("spin", (C[0], 0, C[1]), (0, 1, 0), "work", scale=180))
    cutter(m, a, C, 22, 4, 18)
    lathe(a, C, [(11, 18), (6, 28)], 8, fill("iron", .4) + bolts(y=2, pitch=4))
    vcyl(a, C, 5, 27, 71, fill("steel", -.3) + hseam(14, 30) + smudge(20, 46, 60, 26, -1.2), n=8)
    ring(a, C, 26, 0, 100, turntable(), n=16), ring(a, C, 26, 12, 96, fill("iron", -1), end=0)
    vcyl(a, C, 7, 95, 106, fill("iron", .5) + bolts(y=2, pitch=4), fill("iron", .8), n=8)
    a.box((44, 106, 50), (52, 116, 58), fill("steel", -.2), up=fill("steel", .6))
    return m


def models():
    return [drill()]

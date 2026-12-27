"""Rail: a rod-coupled diesel shunter, a riveted gondola on cast bogies, and track.
Crimson lake over black running gear, one cream line. The locomotive faces north."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, bead, bolts, box, chequer, cored, door, fill, grate, h01, hazard, hseam, light, louvre, machined, maker, noise, rail,
                      ribs, riveted, run, shade, slots, smudge, timber, vseam, win)
from shapes import hcyl, ladder_at, lamp, lathe, pipe, ring, slope, strut, vcyl

TOP = 12                                                        # rail head above the ground
AX = (18, 43)                                                   # rail heads, 3 wide
WN = lambda d=.1: fill("wine", d)                                # noqa: E731


def track():
    m = Model("straight-rail", (2, 2), "none", res=32, contact=0)
    p = m.part("track")

    def bed(f):
        """Broken stone, darker between the rails where the oil drips."""
        for y in range(f.h):
            for x in range(f.w):
                k = 3.4 * (noise(x, y, 2.6, 4, 0) - .5) + .9 * (h01(x, y, 5) - .5)
                k -= 1.0 * max(0, 1 - abs(x - 25) / 9) if f.w > 40 else .3
                f.set(x, y, T("stone" if h01(x // 2, y // 2, 8) > .3 else "concrete", k - .2))
    B = Paint(bed)
    p.box((7, 0, 0), (57, 4, 64), B, only=("up", "north", "south"))
    for x, a, lo, hi in ((7, 32, (1, 3), (8, 4)), (57, -32, (56, 3), (63, 4))):
        p.box((lo[0], lo[1], 0), (hi[0], hi[1], 64), B, only=("up",), solid=False, rot=("z", a, (x, 4, 0))).facet = "lrtb"
    for z in range(4, 64, 16):
        sl = timber("h") + Paint(lambda f: [f.set(x, y, T("rust", -.3)) for x in (6, 13, 31, 38) for y in (2, 5)] and None)
        p.box((10, 3, z), (54, 6, z + 8), timber("h"), only=("up", "north", "south"), up=sl)
    for x in AX:
        p.box((x - 2, 6, 0), (x + 5, 7, 64), fill("rust", -.6), only=("up",)).facet = "lrtb"
        web = Paint(lambda f: [f.set(i, j, T("rust", (.3, -1.6, -1.2, -.9, -.6)[j])) for j in range(f.h) for i in range(f.w)] and None)
        p.box((x, 7, 0), (x + 3, TOP, 64), web, only=("up", "east", "west"), up=fill("steel", 1.2) + shade(0, 0, 1, 64, -1.2) + shade(-1, 0, 1, 64, -.8)).facet = "lrtb"
    return m


def wheel(r, crank=False):
    """A cast disc wheel from the side: bright tyre, webbed plate, axle end, crank boss."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x + .5 - c, y + .5 - c
                q = math.hypot(dx, dy)
                a = (math.atan2(dy, dx) / math.tau * 8) % 1
                k = 1.6 if q > c - 1.4 else -.6 if q > c - 2.6 else -1.5 if q > 3.4 and .3 < a < .7 and q < c - 3 else .1 if q > 2 else 1.3
                f.set(x, y, T("steel" if q > c - 2 or q <= 2 else "iron", k))
    return Paint(fn)


def axle(m, name, z, r, y, crank=0, n=12):
    a = m.part(name, anim=anim("spin", (32, y, z), (1, 0, 0), "travel", scale=-360))
    for x, face in ((AX[0], "west"), (AX[1], "east")):
        lathe(a, (x, y, z), [(r, 0), (r, 3)], n, fill("steel", .4), axis="x", core=False)
        a.box((x if face == "west" else x + 2, y - r, z - r), (x + (1 if face == "west" else 3), y + r, z + r), None, solid=False, **{face: cut_round(wheel(r), r)}).facet = "lrtb"
        if crank:                                                # crank pin and boss outside the wheel
            x0, x1 = (AX[0] - 5, AX[0]) if face == "west" else (AX[1] + 3, AX[1] + 8)
            q = (0, -crank) if face == "west" else (crank, 0)
            a.box((x0, y + q[1] - 2, z + q[0] - 2), (x1, y + q[1] + 2, z + q[0] + 2), fill("steel", -.5))
    return a


def cut_round(paint, r):
    from shapes import round_cap
    return round_cap(paint, r, 12)


def ends(b, z0, z1, w=None):
    """Buffer beams with a cast knuckle coupler standing out to meet the next wagon's half way."""
    w = w or WN()
    for z, s, d in ((z0, -1, "north"), (z1 - 5, 1, "south")):
        face = w + bead(.5, 1) + bolts(y=3, pitch=7) + hazard(1, 1, 10, 10, 3) + hazard(-2, 1, 10, 10, 3)
        b.box((7, 24, z), (57, 36, z + 5), fill("char", .1), **{d: face})
        c0, c1 = (z - 7, z) if s < 0 else (z + 5, z + 12)
        b.box((29, 24, c0), (35, 31, c1), fill("iron", .3))
        k0, k1 = (z - 10, z - 5) if s < 0 else (z + 10, z + 15)
        b.box((27, 22, k0), (37, 33, k1), fill("iron", .5) + bolts(y=1, pitch=6), up=fill("iron", .7))
        b.box((14, 25, c0 + 2), (16, 33, c1 - 1) if s < 0 else (16, 33, c1 - 2), fill("rubber", 1.4))


def loco():
    m = Model("locomotive", (2, 6), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    dk = fill("char", .1)
    Z0, Z1, Y = -6, 198, 40
    AZ, AY = (46, 76, 106, 136), 22
    # frame between the wheels, running plate with a valance
    b.box((22, 16, 24), (42, 36, 182), fill("char", -.6), side=fill("char", -.6) + slots((0,) * 14 + (-1,), "v"))
    val = fill("char", .3) + shade(0, 0, 210, 1, 1) + bolts(y=3, pitch=9, d=1.2)
    b.box((5, 36, Z0), (59, Y, Z1), val, up=fill("char", .3) + chequer(), down=fill("char", -1))
    ends(b, Z0, Z1)
    for x0, x1, d in ((8, 16, "west"), (48, 56, "east")):         # sand boxes, air tank and battery box under the plate
        for z in (8, 162):
            b.box((x0, 18, z), (x1, 36, z + 18), fill("iron", .2) + bead(.5, 1) + bolts(y=2, pitch=6))
            b.box((x0, 13, z + 1), (x1, 15, z + 17), fill("char", .8))
            h0 = x0 if d == "west" else x1 - 2
            b.box((h0, 13, z + 1), (h0 + 2, 18, z + 3), fill("char", .3)), b.box((h0, 13, z + 15), (h0 + 2, 18, z + 17), fill("char", .3)), b.box((x0 + 2, 15, z + 2), (x1 - 2, 18, z + 16), fill("char", -1.4))
        for z in AZ:                                             # leaf springs
            b.box((x0 + (3 if d == "west" else 0), 32, z - 9), (x1 - (0 if d == "west" else 3), 36, z + 9), fill("steel", -1.4) + slots((.6, -1.2)))
    # long hood: riveted casing, shoulders, engine doors, a cast radiator at the nose
    w = WN()
    H0, H1 = 10, 122
    line = Paint(lambda f: [f.set(x, f.h - 5, T("enamel", -.4)) for x in range(f.w) if h01(x, 3, 12) > .06] and None)
    doors = w + bolts(y=2, pitch=5) + line
    for k in range(5):
        doors = doors + door(26 + 16 * k, 5, 15, 17, False) + (louvre(29 + 16 * k, 9, 9, 9) if k % 2 == 0 else box(37 + 16 * k, 13, 1, 3, "steel", .6))
    doorsW = w + bolts(y=2, pitch=5) + line
    for k in range(5):
        doorsW = doorsW + door(6 + 16 * k, 5, 15, 17, False) + (louvre(9 + 16 * k, 9, 9, 9) if k % 2 == 0 else box(17 + 16 * k, 13, 1, 3, "steel", .6))
    b.box((14, Y, H0), (50, 68, H1), w, east=doorsW + maker("D8", 91, 6) + run(40, 5, 12), west=doors + maker("D8", 8, 6) + run(60, 5, 12))
    slope(b, (14, H0), (50, H1), 68, 6, (7, 0), w + bolts(y=6, pitch=5), sides=("east", "west"))
    b.box((21, 68, H0), (43, 74, H1), w, north=w, up=WN(.1) + bolts(x=1, pitch=5) + bolts(x=-2, pitch=5) + hseam(26, 52, 82) + box(3, 5, 16, 16, "oil", 0))
    core = Paint(lambda f: [add(f, x, y, (.9 if x % 3 == 0 else -1.2) + (.3 if y % 4 == 0 else 0)) for y in range(4, f.h - 5) for x in range(4, f.w - 4)] and None)
    b.box((12, Y, H0 - 5), (52, 70, H0), fill("iron", .5), north=fill("iron", .5) + bead(.6, 3) + core + shade(18, 4, 4, 30, 1.6) + maker("BW", None, 11), up=fill("iron", .8) + bolts(y=2, pitch=7))
    b.box((25, 70, H0 - 4), (39, 82, H0 + 6), fill("char", .5), north=fill("char", .5) + light(3, 2, 8, 8, "sodium", 1) + light(5, 4, 4, 4, "sodium", 2), up=fill("char", .7))
    b.box((26, 74, 46), (38, 78, 76), fill("char", .3) + bolts(y=1, pitch=5), up=fill("char", .4) + smudge(6, 15, 9, 16, -1.6) + box(3, 4, 6, 9, "oil", -.5) + box(3, 17, 6, 9, "oil", -.5))    # exhaust box, two flat ports
    b.box((25, 74, 92), (39, 79, 114), fill("char", .4) + louvre(2, 1, 18, 3), up=WN(.3) + hseam(11))
    # cab: deep plate sides, rolled roof
    C0, C1, R = 122, 168, 82
    side = w + win(5, 5, 15, 14) + win(26, 5, 15, 14) + bolts(y=22, pitch=5) + line + maker("D8", None, 25)
    b.box((7, Y, C0), (57, R, C1), w, east=side, west=side, north=w + win(2, 4, 9, 9) + win(-3, 4, 9, 9) + bolts(y=2, pitch=6), south=w + win(3, 5, 12, 12) + win(-4, 5, 12, 12) + door(None, 5, 14, 34))
    slope(b, (4, C0 - 5), (60, C1 + 5), R + 2, 5, (14, 0), fill("char", .3), sides=("east", "west"))
    b.box((4, R, C0 - 5), (60, R + 2, C1 + 5), fill("char", .4))
    b.box((18, R + 2, C0 - 5), (46, R + 7, C1 + 5), fill("char", .3), up=fill("char", .3) + hseam(18, 38) + bars(2, 5, 22, 3, 8))
    # short hood
    b.box((14, Y, C1), (50, 64, 192), w, south=w + louvre(9, 5, 18, 10) + line + light(3, 3, 3, 3, "red", 0) + light(30, 3, 3, 3, "red", 0), up=WN(.1) + bolts(y=2, pitch=5) + door(8, 5, 20, 14, False), east=w + door(4, 4, 15, 15) + line, west=w + door(4, 4, 15, 15) + line)
    # rails and steps
    for x in (5, 58):
        b.box((x, Y, H0), (x + 1, Y + 17, C0), rail("safety", -.3, 28), only=("east", "west"), solid=False)
    b.box((5, Y, Z0 + 1), (59, Y + 17, Z0 + 2), rail("safety", -.3, 18), only=("north", "south"), solid=False), b.box((5, Y, Z1 - 2), (59, Y + 17, Z1 - 1), rail("safety", -.3, 18), only=("north", "south"), solid=False)
    # wheels, jackshaft and rods
    for i, z in enumerate(AZ):
        axle(m, "axle%d" % i, z, 10, AY, 5)
    j = m.part("jackshaft", anim=anim("spin", (32, AY, 162), (1, 0, 0), "travel", scale=-360))
    lathe(j, (12, AY, 162), [(7, 0), (7, 40)], 8, fill("iron", .4), axis="x", core=False)
    for x, d in ((12, "west"), (51, "east")):
        ring(j, (x, AY, 162), 7, 0, 0 if d == "west" else 1, fill("iron", .6) + bead(.4, 1), "x", 0 if d == "west" else 1, n=8)
    rod = fill("steel", .1) + shade(0, 1, 200, 1, -1.4)
    for side_, x, q in (("w", 12, (0, -5)), ("e", 50, (5, 0))):
        r = m.part("rod_" + side_, parent="axle0", anim=anim("spin", (32, AY + q[1], AZ[0] + q[0]), (1, 0, 0), "travel", scale=360))
        r.box((x, AY + q[1] - 2, AZ[0] + q[0] - 4), (x + 2, AY + q[1] + 2, 162 + q[0] + 4), rod)
        for z in (*AZ, 162):
            r.box((x - 1, AY + q[1] - 3, z + q[0] - 3), (x + 3, AY + q[1] + 3, z + q[0] + 3), fill("steel", -.3) + box(2, 2, 2, 2, "char", 0))
    return m


def wagon():
    m = Model("cargo-wagon", (2, 5), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    w = WN()
    Z0, Z1 = -6, 166
    for k, z in enumerate((30, 130)):
        for i, q in enumerate((z - 14, z + 14)):
            axle(m, "axle%d%d" % (k, i), q, 8, 20)
        for x0, x1, d in ((11, 15, "west"), (49, 53, "east")):     # cast side frames: bowed top, cored windows, axle boxes
            sf = fill("iron", .3) + bead(.5, 1) + cored(9, 4, 8, 6) + cored(27, 4, 8, 6)
            b.box((x0, 17, z - 22), (x1, 31, z + 22), fill("iron", .2), **{d: sf + slots((0,) * 100)})
            for q in (z - 14, z + 14):
                b.box((x0 - 1, 15, q - 4), (x1 + 1, 25, q + 4), fill("iron", .5) + bead(.5, 1), **{d: fill("iron", .5) + bead(.6, 1) + box(3, 4, 2, 2, "steel", .6)})
            b.box((x0 - 1, 14, z - 5), (x1 + 1, 26, z + 5), fill("steel", -1.2) + slots((.8, -1.4)))
        b.box((15, 20, z - 5), (49, 30, z + 5), fill("char", -.4))
    b.box((24, 24, 0), (40, 34, 160), fill("char", 0), side=fill("char", 0) + bolts(y=2, pitch=6))
    b.box((44, 18, 72), (50, 30, 90), fill("char", .3)), hcyl(b, "z", (24, 17), 5, 66, 94, lambda a: ("char", .4 if a in (3, 24) else 0), (dkc := fill("char", .2), dkc), n=8)
    ends(b, Z0, Z1)
    # tub: heavy riveted plate between pressed posts
    b.box((6, 34, -4), (58, 38, 164), fill("char", .3) + shade(0, 0, 200, 1, 1), up=fill("rust", -.8) + hseam(42, 84, 126) + smudge(26, 84, 40, 90, -.8))
    sd = w + bolts(y=2, pitch=4) + bolts(y=-4, pitch=4) + run(30, 3, 16) + run(77, 3, 20) + run(119, 3, 12)
    ins = fill("rust", -.5) + shade(0, 16, 200, 20, -.7) + vseam(28, 56, 84, 112, 140)
    b.box((8, 38, -2), (11, 70, 162), w, west=sd + bars(1, 4, 6), east=ins), b.box((53, 38, -2), (56, 70, 162), w, east=sd + bars(1, 4, 6), west=ins)
    en = w + bolts(y=2, pitch=4) + ribs(14, 3, .8, start=9)
    b.box((11, 38, -2), (53, 70, 1), w, north=en, south=ins), b.box((11, 38, 159), (53, 70, 162), w, south=en, north=ins)
    for k, z in enumerate((-2, 26, 52, 78, 104, 130, 158)):
        for x0, x1, d in ((5, 8, "west"), (56, 59, "east")):
            b.box((x0, 34, z), (x1, 71, z + 4), w, only=(d, "north", "south"), **{d: w + bolts(x=1, pitch=5)})
    for x0, x1, d in ((7, 8, "west"), (56, 57, "east")):
        b.box((x0, 47, 86 if d == "east" else 58), (x1, 56, 101 if d == "east" else 73), None, only=(d,), solid=False, **{d: maker("W40", 0, 0)})
    rim = fill("wine", .6)
    b.box((4, 70, -4), (12, 73, 164), rim, up=rim + bolts(x=3, pitch=8)), b.box((52, 70, -4), (60, 73, 164), rim, up=rim + bolts(x=3, pitch=8))
    b.box((12, 70, -4), (52, 73, 2), rim), b.box((12, 70, 158), (52, 73, 164), rim)
    for z in (52, 104):
        b.box((11, 60, z), (53, 64, z + 4), fill("char", .3), up=fill("char", .5))
    for x0, x1, z in ((4, 5, 150), (59, 60, 2)):
        ladder_at(b, (x0, 22, z), (x1, 70, z + 8), "steel", -.4)
    return m


def models():
    return [track(), loco(), wagon()]

"""Rail: a hood-unit diesel, a covered hopper and welded track on concrete
sleepers. Plum over black running gear, one cream line the length of the train.
A coupled pair stands one tile apart, so each end reaches half a tile out."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, bolts, box, brushed, chequer, clad, dial, door, fan, fill, grate, h01, hazard, hseam, light, louvre, mesh, noise, plate, ribbon,
                      run, shade, slots, smudge, text, vseam)
from shapes import FACES, fence, handrail, hcyl, ladder_at, lamp, strut, vcyl

TOP = 12                                            # rail head above the ground
AX = (17, 44)                                       # west edges of the rail heads, 3 wide


def ballast(f):
    """Crushed stone, darker and oily between the rails."""
    for y in range(f.h):
        for x in range(f.w):
            c = h01(x % 64 // 2, y % 64 // 2, 14)
            q = abs(x + .5 - f.w / 2) / (f.w / 2)
            f.set(x, y, T("stone", (.9 if c > .75 else .2 if c > .35 else -.7) - (.6 if f.w > 30 and q < .35 else 0)))


def track():
    m = Model("straight-rail", (2, 2), "none", res=32, contact=0)
    p = m.part("track")
    p.box((9, 0, 0), (55, 4, 64), Paint(ballast), only=("up", "north", "south"))
    for a, lo, hi, d in ((26, (2, 3, 0), (9, 4, 64), 9), (-26, (55, 3, 0), (62, 4, 64), 55)):
        p.box(lo, hi, Paint(ballast), only=("up",), solid=False, rot=("z", a, (d, 4, 0))).facet = "lrtb"
    s = fill("concrete", .5) + Paint(lambda f: [f.rect(x, 1, 2, f.h - 2, T("iron", -.5)) for x in (4, 12, 31, 39)] and None)
    for z in range(4, 64, 16):
        p.box((10, 4, z), (54, 6, z + 8), fill("concrete", -.4), up=s, only=("up", "north", "south")).facet = "lr"
    for x in AX:
        web = fill("iron", -.5) + shade(0, 0, 64, 2, 1.6) + shade(0, 5, 64, 1, 1)
        p.box((x, 6, 0), (x + 3, TOP, 64), web, up=fill("rust", -.6) + box(1, 0, 1, 64, "steel", 2.4) + box(2, 0, 1, 64, "steel", 1.2), only=("up", "east", "west")).facet = "lrtb"
    return m


def bogie(m, b, z, name, wb=30):
    """Two axles in a cast side frame, with springs and axleboxes."""
    for i, q in enumerate((z - wb // 2, z + wb // 2)):
        a = m.part("%s%d" % (name, i), anim=anim("spin", (32, TOP + 7, q), (1, 0, 0), "travel", scale=-360))
        f = fill("steel", -.8) + Paint(lambda f: [add(f, x, y, -1.4) for y in range(14) for x in range(14) if 2.5 < math.hypot(x - 6.5, y - 6.5) < 5 and (x + y) % 5] and None)
        for x, e in ((AX[0] - 1, 0), (AX[1] + 1, 1)):
            hcyl(a, "x", (TOP + 7, q), 7, x, x + 3, lambda k: ("steel", .6), (f if not e else None, f if e else None), n=8)
    dk = fill("char", .4)
    for x, e in ((11, "west"), (50, "east")):
        fr = dk + shade(0, 0, 60, 1, .8) + shade(0, 5, 60, 3, -.9) + bolts(y=3, pitch=7)
        b.box((x, 18, z - wb // 2 - 8), (x + 3, 26, z + wb // 2 + 8), fr, only=("up", "down", "north", "south", e))
        o = x - 2 if e == "west" else x + 3
        for q in (z - wb // 2, z + wb // 2):
            b.box((o, 15, q - 4), (o + 2, 24, q + 4), fill("char", .8) + bolts(y=2, pitch=4), only=("up", "north", "south", e))
        b.box((o, 13, z - 6), (o + 2, 24, z + 6), fill("steel", -.6) + slots((.8, -1.6)), only=("up", "north", "south", e))


def coupler(b, z, out):
    """A knuckle coupler and its hoses, meeting the next vehicle half a tile out."""
    lo, hi = (z - 14, z) if out < 0 else (z, z + 14)
    b.box((29, 20, lo), (35, 27, hi), fill("steel", -.9))
    k = (z - 16, z - 10) if out < 0 else (z + 10, z + 16)
    b.box((26, 18, k[0]), (38, 29, k[1]), fill("steel", -.4) + bolts(y=3, pitch=5))
    b.box((10, 14, z + 1 if out < 0 else z - 5), (54, 25, z + 5 if out < 0 else z - 1), fill("char", .1) + hazard(0, 0, 44, 11) if out < 0 else fill("char", .1) + hazard(0, 0, 44, 11), only=("north", "south", "east", "west"))


CREAM = dict(m="stencil", d=.4)


def loco():
    m = Model("locomotive", (2, 6), "none", overhang=True, res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    p_, dk = fill("plum", .3), fill("char", .1)
    bogie(m, b, 34, "axle_a"), bogie(m, b, 158, "axle_b")
    Z0, Z1 = -4, 196
    coupler(b, Z0, -1), coupler(b, Z1, 1)
    sill = dk + box(0, 1, 200, 2, **CREAM)
    b.box((7, 25, Z0), (57, 32, Z1), dk, east=sill, west=sill, north=dk + hazard(0, 0, 50, 7), south=dk + hazard(0, 0, 50, 7), up=fill("char", .5) + chequer())
    # tank slung between the bogies
    b.box((12, 14, 66), (52, 25, 126), dk + hseam(3), east=dk + vseam(20, 40) + dial(5, 3, 2) + run(28, 0, 9, "oil", 0, 2), west=dk + vseam(20, 40))
    line = lambda w: box(0, 14, w, 4, **CREAM)                   # noqa: E731
    # short hood, cab, long hood
    nose = p_ + box(0, 14, 40, 4, **CREAM) + box(11, 3, 10, 6, "ink", 0) + light(12, 4, 8, 4, "sodium", 2) + box(16, 4, 1, 4, "ink", 0)
    b.box((16, 32, 4), (48, 58, 34), p_, north=nose, east=p_ + line(30) + door(8, 3, 14, 22), west=p_ + line(30) + door(8, 3, 14, 22), up=fill("plum", .9) + vseam(15) + bolts(y=2, pitch=6))
    cb = p_ + box(0, 26, 60, 4, **CREAM)
    win = lambda x, w, s: ribbon(x, 6, w, 13, 13, False, s)      # noqa: E731
    b.box((8, 32, 34), (56, 76, 72), p_, north=cb + win(3, 12, 1) + win(33, 12, 2), south=cb + win(3, 10, 3) + win(35, 10, 4), east=cb + win(4, 28, 5) + text("60 2", 11, 33), west=cb + win(5, 28, 6) + text("60 2", 11, 33))
    b.box((7, 76, 32), (57, 79, 74), fill("plum", .4), up=fill("plum", 1) + vseam(24) + bars(2, 5, 6, 3, 9), down=fill("char", -.5))
    b.box((14, 79, 38), (50, 81, 68), fill("plum", .7), up=fill("plum", 1) + box(12, 10, 12, 10, "char", .5))
    side = p_ + box(0, 18, 130, 4, **CREAM) + vseam(*range(14, 118, 15)) + louvre(4, 4, 32, 10) + louvre(64, 4, 22, 10) + Paint(lambda f: [f.rect(x, 25, 1, 3, T("steel", .6)) for x in range(11, 118, 15)] and None)
    b.box((14, 32, 72), (50, 68, 192), p_, east=side + run(50, 6, 20) + run(81, 14, 14), west=side + run(33, 6, 18), south=p_ + box(0, 18, 40, 4, **CREAM) + light(14, 5, 8, 3, "red", 0) + louvre(6, 8, 24, 8))
    b.box((17, 68, 72), (47, 71, 190), fill("plum", .3), up=fill("plum", .9) + hseam(26, 54, 84) + smudge(15, 16, 9, 12, -1.8) + bars(2, 4, -6, 3, 9))
    # roof: exhaust, brake grids, two fans
    b.box((26, 71, 82), (38, 76, 96), fill("char", .2), up=fill("oil", -1) + box(0, 0, 12, 1, "char", .5) + box(0, 13, 12, 1, "char", .5))
    b.box((10, 56, 104), (54, 70, 124), p_ + louvre(3, 3, 14, 8), north=p_, south=p_, up=fill("plum", .8) + mesh_box(4, 3, 7, 14) + mesh_box(33, 3, 7, 14))
    b.box((20, 71, 106), (44, 74, 122), fill("char", .4), up=fill("char", .4) + slots((.7, -1.3)))
    for i, z in enumerate((144, 170)):
        vcyl(b, (32, z), 12, 71, 74, fill("char", .4), fill("char", -.9), n=8, rim=False)
        r = m.part("fan%d" % i, anim=anim("spin", (32, 0, z), (0, 1, 0), "work", scale=360, rate=2))
        r.box((22, 75, z - 10), (42, 76, z + 10), None, up=fan("steel", 0, 6), solid=False).facet = "lrtb"
    # walkway rails and corner steps
    for x in (8, 55):
        b.box((x, 32, 74), (x + 1, 47, 194), rail_("safety"), only=("east", "west"), solid=False)
        b.box((x, 32, -2), (x + 1, 47, 32), rail_("safety"), only=("east", "west"), solid=False)
    for z in (-2, 193):
        b.box((9, 32, z), (24, 47, z + 1), rail_("safety"), only=("north", "south"), solid=False), b.box((40, 32, z), (55, 47, z + 1), rail_("safety"), only=("north", "south"), solid=False)
    for z in (0, 184):
        for x in (7, 53):
            b.box((x, 15, z), (x + 4, 25, z + 8), dk + slots((.8, -1, -2.5, -2.5, -2.5)))
    return m


def rail_(m):
    from painters import rail
    return rail(m, -.3, 14)


def mesh_box(x, y, w, h):
    return Paint(lambda f: [f.set(x + i, y + j, T("char", .8 if (i + j) % 3 == 0 else -1.5)) for j in range(h) for i in range(w)] and None)


def wagon():
    m = Model("cargo-wagon", (2, 5), "none", overhang=True, res=32, contact=0)
    b = m.part("body")
    p_, dk = fill("plum", .3), fill("char", .1)
    bogie(m, b, 26, "axle_a"), bogie(m, b, 134, "axle_b")
    Z0, Z1 = -4, 164
    coupler(b, Z0, -1), coupler(b, Z1, 1)
    b.box((8, 25, Z0), (56, 30, Z1), dk, north=dk + hazard(0, 0, 48, 5), south=dk + hazard(0, 0, 48, 5), up=fill("char", .3) + grate())
    # body: ribbed welded sides over raked slope sheets; a cream line carries on from the engine
    rib = [6 + 21 * i for i in range(8)]
    ribs = lambda x0, y0: Paint(lambda f: [(add(f, x - 1, y, -.6), add(f, x, y, .8), add(f, x + 1, y, .5), add(f, x + 2, y, -1.4)) for x in (q - x0 for q in rib) if 0 < x < f.w - 2 for y in range(y0, f.h)] and None)      # noqa: E731
    sd = p_ + hseam(3) + ribs(0, 4) + box(0, 16, 170, 4, **CREAM) + text("C 40 T", 32, 7) + text("2207", 96, 7)
    en = p_ + hseam(3) + vseam(16, 33) + box(0, 16, 60, 4, **CREAM)
    b.box((7, 50, 8), (57, 74, 152), p_, east=sd + run(50, 4, 16), west=sd + run(70, 4, 16), north=en, south=en, down=fill("char", -.5))
    lo = p_ + ribs(24, 0) + shade(0, 0, 100, 2, -.5)
    b.box((7, 32, 32), (57, 50, 128), p_, east=lo + run(66, 0, 14), west=lo + run(30, 0, 12), down=fill("char", -.5))
    for q0, q1 in ((31, 9), (129, 151)):
        strut(b, "x", (8, 56), (31, q0), (51, q1), fill("plum", .1) + vseam(16, 32), 2)
        for x in (9, 53):
            z = min(q0, q1) + (2 if q0 < 80 else 18)
            b.box((x, 30, z), (x + 2, 51, z + 2), fill("char", .3), only=FACES[1:])
    b.box((6, 30, 30), (58, 34, 130), dk + bolts(y=1, pitch=7))
    # roof: shallow pitch, eight hatches, a walkway down the middle
    b.box((9, 74, 10), (55, 77, 150), fill("plum", .3), up=fill("plum", .9) + hseam(34, 69, 104) + bars(1, 3, -3, 3, 9))
    b.box((27, 77, 8), (37, 79, 152), fill("galv", -.4), up=fill("galv", .2) + grate())
    for x in (18, 46):
        for z in (28, 63, 98, 133):
            vcyl(b, (x, z), 7, 77, 80, fill("char", .5), fill("char", .8) + box(6, 1, 2, 12, "steel", 0), n=8, rim=False)
    ladder_at(b, (57, 30, 10), (58, 78, 18), "galv", 0), ladder_at(b, (6, 30, 142), (7, 78, 150), "galv", 0)
    return m


def models():
    return [loco(), wagon(), track()]

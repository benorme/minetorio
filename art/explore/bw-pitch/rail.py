"""Rail: ballasted flat-bottom track, a road switcher and a ribbed gondola.
Tarred black with worn buff on the cab roof, sills and rims."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, bolts, box, chequer, coat, door, fan, fill, h01, hazard, hseam, light, louvre, mesh, noise, pool, rail as railing, recess, ribs, run,
                      shade, slots, smudge, text, timber, vseam, worn)
from shapes import beam, handrail, hcyl, ladder_at, lamp, vcyl

TOP = 12                                                         # rail head
HEADS = (18, 43)                                                 # 3 wide


def ballast(f):
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("stone", 1.9 * (h01(x // 2, y // 2 % 32, 4) - .45) + .8 * (h01(x, y % 64, 5) - .5)))


def track():
    m = Model("straight-rail", (2, 2), "none", res=32, contact=0)
    b = m.part("track")
    b.box((8, 0, 0), (56, 4, 64), None, up=Paint(ballast) + smudge(24, 32, 10, 60, -1.2, "oil"), north=Paint(ballast), south=Paint(ballast))
    for s, x, a in ((1, 8, 33), (-1, 56, -33)):
        lo, hi = ((2, 3, 0), (8, 4, 64)) if s > 0 else ((56, 3, 0), (62, 4, 64))
        b.box(lo, hi, None, up=Paint(ballast) + fill_shade(-.4), solid=False, rot=("z", a, (x, 4, 0))).facet = "lrtb"
    for z in range(4, 64, 16):
        b.box((11, 4, z), (53, 6, z + 8), timber("h"), up=timber("h") + box(6, 1, 6, 6, "char", .3) + box(31, 1, 6, 6, "char", .3) + bolts(y=1, pitch=33, start=5), only=("up", "north", "south", "east", "west"))
    for x in HEADS:
        b.box((x, 6, 0), (x + 3, TOP, 64), fill("rust", -.4) + shade(0, 2, 64, 3, -1), up=fill("steel", 1.6) + shade(0, 0, 1, 64, -1), only=("up", "east", "west", "north", "south"))
    return m


def fill_shade(d):
    return Paint(lambda f: [add(f, x, y, d) for y in range(f.h) for x in range(f.w)] and None)


def wheel_face(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            f.set(x, y, T("steel", 1.2 if r > c - 1.4 else -.2 if r > c - 2.6 else -1.8) if r > 2.6 else T("steel", 0))


def bogie(m, b, z, name, wb=30):
    """Two-axle truck: turning wheels inside cast side frames with spring nests."""
    for i, q in enumerate((z - wb // 2, z + wb // 2)):
        a = m.part("%s%d" % (name, i), anim=anim("spin", (32, TOP + 8, q), (1, 0, 0), "travel", scale=-360))
        for x, e in ((HEADS[0] - 1, 0), (HEADS[1], 1)):
            hcyl(a, "x", (TOP + 8, q), 8, x, x + 4, lambda k: ("steel", .8), (Paint(wheel_face), None) if e == 0 else (None, Paint(wheel_face)), n=8)
        a.box((22, TOP + 6, q - 2), (43, TOP + 10, q + 2), fill("char", -1))
    for x0, x1, d in ((10, 15, "west"), (49, 54, "east")):
        s = fill("char", .4) + shade(0, 0, 99, 1, 1.2)
        L = wb + 18
        def frame(f, L=L):                                       # noqa: E306
            fill("char", .4)(f)
            for y in range(f.h):
                for x in range(f.w):
                    u = abs(x + .5 - f.w / 2)
                    if y > 7 and 6 < u < wb / 2 - 5 or y > 10 and u > wb / 2 + 5:
                        f.set(x, y, None)
            f.rect(0, 0, f.w, 1, T("char", 1.8))
            for c in (f.w // 2 - wb // 2, f.w // 2 + wb // 2):
                f.rect(c - 3, 5, 6, 7, T("iron", 1)), f.rect(c - 1, 7, 2, 2, T("steel", .6))
            for j in range(7, f.h):
                f.rect(f.w // 2 - 5, j, 10, 1, T("steel", (.4, -2)[j % 2]))
        b.box((x0, 13, z - L // 2), (x1, 28, z + L // 2), None, solid=False, **{d: Paint(frame)}, up=s, north=fill("char", 0), south=fill("char", 0))


def drawgear(b, L):
    """Coupler, hoses and a pilot plate at both ends; the drawbar bridges half the gap."""
    for z0, z1, d in ((-16, 10, -1), (L - 10, L + 16, 1)):
        b.box((29, 22, z0), (35, 28, z1), fill("iron", .8) + bolts(y=1, pitch=5))
        k = z0 if d < 0 else z1 - 6
        b.box((27, 20, k), (37, 30, k + 6), fill("steel", -1.2))
        p = 8 if d < 0 else L - 11
        s = hazard(0, 0, 44, 12, 5)
        b.box((10, 16, p), (54, 28, p + 3), fill("char", 0), **{"north" if d < 0 else "south": fill("char", .2) + s})


def loco():
    m = Model("locomotive", (2, 6), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    ch = lambda d=.1: fill("char", d)                            # noqa: E731
    bogie(m, b, 42, "axle_a"), bogie(m, b, 150, "axle_b")
    drawgear(b, 192)
    # frame and walkway, a buff line along its edge
    sill = ch(0) + box(0, 0, 192, 2, "buff", .3) + bolts(y=4, pitch=9)
    b.box((7, 28, 10), (57, 34, 182), ch(0), east=sill, west=sill, up=ch(.1) + chequer(), down=ch(-1))
    hcyl(b, "z", (20, 32), 13, 72, 120, lambda a: ("char", -1.2 if a % 23 == 0 else .2), (ch(.2), ch(.2)), n=8)                   # fuel tank
    # long hood
    L0, L1 = 74, 178
    hood = coat("buff", 0, .2, band=(26, 3), ragged=2, seed=3)
    doors = hood + vseam(*range(10, 104, 12)) + hseam(4) + louvre(12, 8, 21, 10) + louvre(36, 8, 21, 10) + louvre(72, 6, 26, 15) + bolts(y=20, pitch=12, start=8, d=1.6) + run(48, 5, 12) + run(84, 5, 14)
    b.box((16, 34, L0), (48, 68, L1), doors, south=hood + vseam(15) + louvre(4, 8, 24, 8) + bars(2, 5, 19, 3, 5))
    b.box((18, 68, L0), (46, 71, L1), ch(.3), up=worn("buff", .2, seed=5, k=.74) + hseam(24, 48, 76) + bolts(x=1, pitch=8) + bolts(x=-2, pitch=8) + pool(14, 10, 26, 1.0))
    for i, z in enumerate((124, 152)):
        vcyl(b, (32, z), 12, 71, 74, ch(.4) + bolts(y=1, pitch=5), ch(-1.4), n=8)
        r = m.part("fan%d" % i, anim=anim("spin", (32, 0, z), (0, 1, 0), "work", scale=360, rate=2))
        r.box((22, 75, z - 10), (42, 76, z + 10), fan("steel", -.2, 6), only=("up",), solid=False)
    b.box((26, 71, 84), (38, 80, 104), fill("rust", -.7) + smudge(6, 0, 30, 8, -2), up=fill("oil", -.4) + box(2, 2, 8, 16, "char", -1.5))       # exhaust
    # cab: black sides, lit windows, buff roof
    C0, C1 = 40, 74

    def windows(spots, h=13):
        def fn(f):
            for x, w in spots:
                f.rect(x - 1, 6, w + 2, h + 2, T("rubber", 0))
                for j in range(h):
                    for i in range(w):
                        f.set(x + i, 7 + j, ("sodium", 0 if j > 3 else 1, 1) if (i + j) % 17 > 2 else ("sodium", 2, 1))
                f.rect(x + 2, 7 + h - 5, 4, 5, T("rubber", 1))
        return Paint(fn)
    cs = ch(.1) + hseam(3) + box(0, 40, 99, 3, "buff", .2)
    side = cs + windows(((3, 12), (18, 12))) + text("41", 12, 27, "buff", .8) + run(4, 23, 16)
    b.box((9, 34, C0), (55, 82, C1), cs, east=side, west=side, north=cs + windows(((4, 12), (30, 12))) + text("T41", None if False else 18, 26, "buff", .8), south=cs + windows(((2, 6), (38, 6))))
    b.box((7, 82, C0 - 3), (57, 85, C1 + 3), fill("buff", -.4), up=worn("buff", .4, seed=2, k=.8) + bolts(y=2, pitch=8))
    b.box((14, 85, C0 - 2), (50, 88, C1 + 2), fill("buff", -.2), up=worn("buff", .5, seed=4, k=.8) + hseam(19) + bars(1, 4, 5, 3, 8) + bolts(x=1, pitch=8) + pool(18, 19, 24, 1.1))
    b.box((28, 88, C0 + 4), (36, 92, C0 + 16), fill("steel", -.8))                                                                         # horn
    # short hood and lamps
    nose = ch(.2) + hazard(0, 16, 32, 12, 6)
    b.box((16, 34, 14), (48, 62, C0), ch(.2) + hseam(4) + box(0, 25, 40, 3, "buff", .2), north=nose, up=worn("buff", .3, seed=7) + bolts(y=2, pitch=7))
    b.box((24, 52, 12), (40, 60, 14), fill("rubber", 0)), lamp(b, (25, 53, 11), (31, 59, 12), "sodium", 2), lamp(b, (33, 53, 11), (39, 59, 12), "sodium", 2)
    b.box((24, 58, L1), (40, 65, L1 + 2), fill("rubber", 0)), lamp(b, (26, 59, L1 + 2), (30, 63, L1 + 3), "red", 0), lamp(b, (34, 59, L1 + 2), (38, 63, L1 + 3), "red", 0)
    # walkway rails, end rails and steps
    hr = dict(m="buff", d=.4)
    for x in (7, 56):
        handrail(b, (x, 34, C1 + 2), (x + 1, 50, 181), **hr), handrail(b, (x, 34, 12), (x + 1, 50, C0 - 2), **hr)
    handrail(b, (7, 34, 11), (57, 50, 12), **hr), handrail(b, (7, 34, 180), (57, 50, 181), **hr)
    for x, d in ((7, "west"), (56, "east")):
        for z in (12, 172):
            b.box((x, 14, z), (x + 1, 28, z + 9), None, solid=False, **{d: Paint(lambda f: [f.set(i, j, T("char", 1.2) if i in (0, f.w - 1) or j % 6 == 5 else None) for j in range(f.h) for i in range(f.w)] and None)})
    return m


def wagon():
    m = Model("cargo-wagon", (2, 5), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    bogie(m, b, 32, "axle_a"), bogie(m, b, 128, "axle_b")
    drawgear(b, 160)
    L = 144
    side = (coat("buff", 0, .2, band=(5, 6), ragged=5, seed=4) + hseam(12) + ribs(16, 3, .9, start=6) + text("W 07".replace(" ", "-"), 60, 17, "buff", .6) + text("40T", 27, 17, "buff", .4)
            + run(24, 12, 18) + run(56, 12, 16) + run(104, 12, 20) + smudge(72, 40, 90, 12, -1.2))
    b.box((8, 28, 8), (56, 32, 152), fill("char", 0), up=fill("rust", -.6) + hseam(36, 72, 108) + smudge(24, 72, 22, 80, -1.2, "oil"), down=fill("char", -1), east=fill("char", .1) + box(0, 0, 144, 1, "buff", .2), west=fill("char", .1) + box(0, 0, 144, 1, "buff", .2))
    inner = fill("rust", -.5) + ribs(16, 1, .8, start=7) + smudge(72, 34, 140, 22, -1.6)
    b.box((8, 32, 8), (11, 68, 152), side, east=inner, west=side), b.box((53, 32, 8), (56, 68, 152), side, west=inner, east=side)
    end = coat("buff", 0, .2, band=(5, 6), ragged=5, seed=6) + hseam(12) + ribs(14, 3, .9, start=4)
    b.box((11, 32, 8), (53, 68, 11), end, north=end, south=inner), b.box((11, 32, 149), (53, 68, 152), end, south=end, north=inner)
    rim = worn("buff", .5, k=.8, size=7)
    b.box((6, 68, 6), (13, 71, 154), fill("buff", 0), up=rim), b.box((51, 68, 6), (58, 71, 154), fill("buff", 0), up=rim)
    b.box((13, 68, 6), (51, 71, 13), fill("buff", 0), up=rim), b.box((13, 68, 147), (51, 71, 154), fill("buff", 0), up=rim)
    for z in (54, 102):
        b.box((11, 60, z), (53, 64, z + 4), fill("char", .5), up=fill("char", .8))
    ladder_at(b, (57, 20, 138), (58, 66, 147), "char", 1.4), ladder_at(b, (6, 20, 13), (7, 66, 22), "char", 1.4)
    for z, d in ((7, "north"), (152, "south")):
        for x in (14, 46):
            lamp(b, (x, 60, z), (x + 4, 63, z + 1), "red", 0)
    for x in (24, 38):
        b.box((x - 5, 18, 66), (x + 5, 28, 94), fill("char", -.4) + ribs(8, 1, .6))
    return m


def models():
    return [track(), loco(), wagon()]

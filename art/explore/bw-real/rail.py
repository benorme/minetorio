"""Rail: a road switcher, a ballast hopper and plain flat-bottom track. Dull
plum over black running gear, with a cream sill: the railway's own paint."""
import math
from kit import anim
from kit.paint import Paint, hash_
from mining import ore
from painters import (T, at, bars, boltline, boltrow, brushed, chequer, corr, disc, fins, flat, gauge, grating, hazard, ibeam, lamp, louvre, mesh, panel, pane, plate, px, recess, rotor,
                      rubbed, seam, stiff, text, timber, tone, warning, weld)
from parts import climb, drum, machine, motor, pipe, rail as handrail
from rounds import bar, cone, core, cut_round, ringplate, strut

TOP = 11                                                            # the rail head above the ground
AX = (17, 44)                                                       # each rail's west side; the heads are 3 wide


def stones(d=0):
    """Crushed stone, oiled down the middle."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = (hash_(x // 2, y // 2, 5) % 5 - 2) * .75 + (hash_(x, y, 6) % 3 - 1) * .5
                if f.w > 40:
                    q -= 1.1 * max(0, 1 - abs(x - f.w / 2) / 8)
                f.set(x, y, T("ballast", d + q))
    return Paint(fn)


def track():
    m = machine("straight-rail", (2, 2))
    p = m.part("track")
    p.box((8, 0, 0), (56, 4, 64), stones(), only=("up", "north", "south")).nochip = True
    for x, a, lo, hi in ((8, 30, (1, 3), (9, 4)), (56, -30, (55, 3), (63, 4))):
        p.box((lo[0], lo[1], 0), (hi[0], hi[1], 64), stones(-.4), only=("up",), solid=False, rot=("z", a, (x, 4, 0)))
    for z in (4, 20, 36, 52):
        tie = Paint(lambda f: [f.set(x, y, T("timber", .6 + (hash_(y, x // 13, z) % 5 - 2) * .6 - (1.6 if x in (0, f.w - 1) else 0))) for y in range(f.h) for x in range(f.w)] and None)
        plates = Paint(lambda f: [(f.rect(x, 1, 9, f.h - 2, T("rust", -.6)), f.set(x + 1, 2, T("steel", -1)), f.set(x + 7, f.h - 3, T("steel", -1))) for x in (4, 31)] and None)
        p.box((10, 3, z), (54, 6, z + 8), tie, only=("up", "north", "south"), up=tie + plates)
    for x in AX:
        web = Paint(lambda f: [f.set(i, y, T("rust", .4 if y < 2 else -1.6 if y < 4 else -.4)) for y in range(f.h) for i in range(f.w)] and None) + px(28, 2, "steel", -1.4, 8, 2)
        p.box((x - 1, 5, 0), (x + 4, 7, 64), flat("rust", 0), only=("up", "north", "south"))
        p.box((x, 7, 0), (x + 3, TOP, 64), flat("rust", 0), side=web, only=("up", "east", "west", "north", "south"), up=Paint(lambda f: [f.set(i, y, T("steel", 1.6 if i == 1 else .4)) for y in range(f.h) for i in range(f.w)] and None)).nochip = True
    return m


def bogie(m, b, z, name, wb=30):
    """Two axles, wheels, equalised side frame with coil springs and axleboxes."""
    for i, q in enumerate((z - wb // 2, z + wb // 2)):
        a = m.part("%s%d" % (name, i), anim=anim("spin", (32, TOP + 7, q), (1, 0, 0), "travel", scale=-360))
        a.box((20, TOP + 5, q - 2), (44, TOP + 9, q + 2), flat("steel", -2.2))
        web = Paint(lambda f: [f.set(x, y, T("steel", .2) if math.hypot(x - 6.5, y - 6.5) > 5.4 else T("cast", .6 if math.hypot(x - 6.5, y - 6.5) < 2.4 else -.6)) for y in range(f.h) for x in range(f.w)] and None)
        for x in AX:
            drum(a, (x, TOP + 7, q), 7, 3, rubbed("steel", .4), axis="x", sides=12, cap=web, proxy=False)
    dk = flat("charcoal", .3)
    for x0, x1, s in ((9, 14, "west"), (50, 55, "east")):
        fr = Paint(lambda f: [f.set(x, y, None if (y > 5 and 14 < abs(x + .5 - f.w / 2) < 99 and False) else T("charcoal", .9 if y == 0 else -.8 if y == f.h - 1 else .2)) for y in range(f.h) for x in range(f.w)] and None)
        b.box((x0 + 1, 18, z - wb // 2 - 8), (x1 - 1, 25, z + wb // 2 + 8), dk, side=fr, only=("east", "west", "north", "south", "up", "down"))
        for q in (z - wb // 2, z + wb // 2):
            b.box((x0, 14, q - 4), (x1, 23, q + 4), flat("cast", .6), side=flat("cast", .6) + boltrow(1, 1, 2, 5, 0) + px(3, 4, "steel", -.4, 2, 2))
        coil = Paint(lambda f: [f.set(x, y, T("steel", (-.6, -3)[y % 2])) for y in range(f.h) for x in range(f.w)] and None)
        b.box((x0, 12, z - 7), (x1, 15, z + 7), dk), b.box((x0, 15, z - 5), (x1, 23, z - 1), flat("steel", -1.6), side=coil), b.box((x0, 15, z + 1), (x1, 23, z + 5), flat("steel", -1.6), side=coil)


def ends(b, z0, z1, paint, chevrons=True):
    """Headstocks, knuckle couplers, hoses, uncoupling levers."""
    for z, o in ((z0, -1), (z1 - 3, 1)):
        f = "north" if o < 0 else "south"
        b.box((6, 17, z), (58, 30, z + 3), paint, **{f: paint + (Paint(lambda f: [f.set(x, y, T("stencil", -1.2) if ((x - y) if x < f.w / 2 else (f.w - 1 - x - y)) // 5 % 2 else T("plum", -.6)) for y in range(f.h) for x in range(f.w)] and None) if chevrons else flat("charcoal", .2))})
        zz = (z - 6, z) if o < 0 else (z + 3, z + 9)
        b.box((29, 19, zz[0]), (35, 27, zz[1]), flat("cast", .8), side=flat("cast", .8) + px(0, 3, "ink", 0, 9, 1), up=flat("steel", -1.4))
        for x in (22, 40):
            y = (z - 2, z) if o < 0 else (z + 3, z + 5)
            b.box((x, 12, y[0]), (x + 2, 24, y[1]), flat("rubber", 1.4))
        for x in (8, 53):
            q = (z - 1, z) if o < 0 else (z + 3, z + 4)
            b.box((x, 25, q[0]), (x + 3, 28, q[1]), flat("lamp") if o < 0 else flat("red"), glow=True)


def locomotive():
    m = machine("locomotive", (2, 6), pose={"work": .3})
    b = m.part("body")
    pl, dk, roof = flat("plum", .3), flat("charcoal"), flat("plum", .5)
    bogie(m, b, 42, "axle_a", 32), bogie(m, b, 150, "axle_b", 32)
    ends(b, 7, 185, pl)
    sill = Paint(lambda f: (f.rect(0, 0, f.w, f.h, T("plum", -.6)), f.rect(0, 0, f.w, 2, T("stencil", -.8)), [f.step(x, f.h - 1, -1) for x in range(f.w)]) and None)
    b.box((6, 26, 10), (58, 31, 182), dk, side=sill, up=chequer("charcoal", .3))
    # fuel tank between the bogies, air reservoirs over its ends, filler caps
    tank = flat("charcoal", .2) + weld(xs=(16, 34)) + tone(0, 12, 99, 4, -1) + px(6, 3, "valve", 0, 3, 3) + px(24, 4, "stencil", -1, 8, 2)
    b.box((10, 13, 74), (54, 26, 118), dk, side=tank), b.box((14, 10, 74), (50, 13, 118), flat("charcoal", -.6))
    for x in (6, 52):
        drum(b, (x + 3, 21, 78), 3, 36, flat("cast", .8) + seam(ys=(4, 31), d=-1), axis="z", sides=8, cap=flat("cast", 1), proxy=False)
    # short hood, cab, long hood
    nose = pl + seam(xs=(16,), d=-.8) + px(14, 3, "graphite", 0, 8, 5) + lamp(15, 4, "lamp", 1, 2, 3) + lamp(19, 4, "lamp", 1, 2, 3) + panel(2, 9, 11, 15, 0) + text("47", 22, 12)
    b.box((14, 31, 13), (50, 58, 40), pl, side=pl + panel(4, 4, 18, 18, 0, "r") + px(0, 25, "stencil", -.8, 99, 2), north=nose + px(0, 25, "stencil", -.8, 99, 2), up=roof + panel(8, 4, 20, 14, .2))
    side = pl + px(4, 6, "graphite", 0, 14, 15) + at(5, 7, 12, 13, pane(.8)) + px(20, 6, "graphite", 0, 11, 15) + at(21, 7, 9, 13, pane(.8)) + px(0, 25, "stencil", -.6, 99, 5) + text("4107", 10, 33)
    end = pl + px(5, 5, "graphite", 0, 15, 13) + at(6, 6, 13, 11, pane(1)) + px(-5, 5, "graphite", 0, 15, 13) + at(-6, 6, 13, 11, pane(1)) + px(23, 3, "graphite", 0, 6, 4)
    b.box((7, 31, 40), (57, 73, 74), pl, east=side, west=side, north=end + lamp(24, 4, "lamp", 1, 4, 2), south=end)
    b.box((5, 73, 37), (59, 75, 77), flat("charcoal", .4), up=flat("charcoal", .6)), b.box((11, 75, 38), (53, 78, 76), flat("charcoal", .4), up=flat("plum", .3) + seam(ys=(19,), d=-1) + bars(1, 4, 4, 3, 9))
    drum(b, (24, 81, 45), 2, 8, rubbed("copper", 0), axis="z", sides=8, cap=flat("ink"), proxy=False), b.box((38, 78, 50), (46, 81, 58), flat("charcoal", 1))
    doors = pl
    for k, x in enumerate(range(5, 98, 13)):
        doors = doors + panel(x, 5, 12, 25, (k % 3 - 1) * .15) + px(x + 9, 16, "steel", .2, 1, 3)
    doors = doors + louvre(7, 9, 9, 7) + louvre(46, 9, 9, 7) + louvre(59, 9, 9, 7) + px(0, 25, "stencil", -.8, 200, 4)
    rad = px(-24, 3, "graphite", 0, 22, 17) + louvre(-23, 4, 20, 15, 2)
    radw = px(2, 3, "graphite", 0, 22, 17) + louvre(3, 4, 20, 15, 2)
    b.box((15, 31, 74), (49, 64, 180), pl, east=doors + radw, west=doors + rad, south=pl + mesh("graphite", 1) if False else pl + px(5, 5, "graphite", 0, 24, 14) + louvre(6, 6, 22, 12) + lamp(16, 1, "lamp", 1, 3, 2) + px(0, 25, "stencil", -.8, 99, 4))
    b.box((17, 64, 75), (47, 66, 179), roof, up=roof + seam(ys=(26, 52, 72), d=-1.2) + px(2, 74, "graphite", 0, 26, 28), side=flat("plum", -.4))
    for i, z in enumerate((156, 171)):
        drum(b, (32, 66, z), 7, 2, flat("graphite", 1.6), sides=12, cap=flat("graphite", -1), proxy=False)
        f = m.part("fan%d" % i, anim=anim("spin", (32, 0, z), (0, 1, 0), "work", scale=360, rate=2))
        f.box((26, 69, z - 6), (38, 70, z + 6), rotor("steel", -.6, 5), only=("up",), solid=False)
    for z in (92, 116):                                                                 # exhausts, sooted
        b.box((28, 66, z), (36, 72, z + 9), flat("rust", -.4), side=flat("rust", -.4) + tone(0, 0, 9, 3, -1.6), up=flat("rust", 0) + px(1, 1, "ink", 0, 6, 7))
    b.box((24, 66, 128), (40, 70, 142), flat("plum", .2), up=roof + louvre(2, 2, 12, 10, 2))
    # walkway rails and corner steps
    for x in (6, 57):
        handrail(b, (x, 31, 75), (x + 1, 48, 182), "stencil", -1.0, toe=False), handrail(b, (x, 31, 11), (x + 1, 48, 40), "stencil", -1.0, toe=False)
    for z in (10, 181):
        handrail(b, (6, 31, z), (24, 48, z + 1), "stencil", -1.0, toe=False), handrail(b, (40, 31, z), (58, 48, z + 1), "stencil", -1.0, toe=False)
    for z in (11, 173):
        for x in (5, 54):
            for y in (12, 19):
                b.box((x, y, z), (x + 5, y + 1, z + 8), dk, up=grating("steel", -1))
            for q in (z - 1, z + 8):
                b.box((x, 11, q), (x + 5, 27, q + 1), dk)
    return m


def wagon():
    m = machine("cargo-wagon", (2, 5), pose={"work": .3})
    b = m.part("body")
    pl, dk = flat("plum", .2), flat("charcoal")
    bogie(m, b, 32, "axle_a", 28), bogie(m, b, 128, "axle_b", 28)
    ends(b, 7, 153, flat("charcoal", .2), False)
    b.box((27, 21, 10), (37, 28, 150), dk, side=ibeam("charcoal", .3))
    # pressed-steel hopper: ribbed sides, ends sloping in over the bogies
    ribs = [2 + 15 * i for i in range(10)]
    plain = pl + weld(ys=(16,)) + px(0, 0, "plum", 1, 200, 1) + px(0, -2, "stencil", -1, 200, 1)
    marks = lambda o: plain + text("40", 22 + o, 9) + text("22", 67 + o, 9) + text("07", 82 + o, 9) + px(22 + o, 16, "stencil", -1.4, 7, 1)     # noqa: E731
    inner = flat("rust", -.4) + seam(xs=[r + 1 for r in ribs], d=-1.4) + tone(0, 14, 200, 30, -1)
    b.box((7, 28, 11), (10, 66, 149), pl, west=marks(0), east=inner, up=flat("plum", .8)), b.box((54, 28, 11), (57, 66, 149), pl, east=marks(-4), west=inner, up=flat("plum", .8))
    for r in ribs:                                                                      # pressed ribs, standing off the sheet
        for x, f in ((5, "west"), (57, "east")):
            z = 11 + r - (1 if r > 130 else 0)
            b.box((x, 30, z), (x + 2, 66, z + 3), flat("plum", .5), only=(f, "north", "south"))
    end = pl + stiff((10, 32), 3) + px(0, 0, "plum", 1, 99, 1)
    b.box((10, 48, 11), (54, 66, 14), pl, north=end, south=inner, up=flat("plum", .8)), b.box((10, 48, 146), (54, 66, 149), pl, south=end, north=inner, up=flat("plum", .8))
    for s in (1, -1):                                                                   # slope sheets, seen inside and out
        z = 14 if s > 0 else 146
        lo, hi = ((10, 48, 14), (54, 49, 47)) if s > 0 else ((10, 48, 113), (54, 49, 146))
        b.box(lo, hi, flat("plum", -.6), up=flat("rust", 0) + seam(xs=(14, 29), d=-1.2), down=flat("plum", -1), rot=("x", 40 * s, (32, 49, z)))
    b.box((10, 28, 39), (54, 40, 121), None, up=ore("v", -.3), only=("up",))
    b.box((10, 27, 36), (54, 29, 124), dk, side=dk)
    for z in (52, 72, 92):                                                              # discharge gates under the belly
        b.box((13, 16, z), (51, 27, z + 15), flat("plum", -.3), side=flat("plum", -.3) + stiff((6, 27), 2) + px(None, -3, "steel", -1, 10, 2)), b.box((16, 13, z + 3), (48, 16, z + 12), flat("cast", .4))
    for z in (56, 100):
        b.box((10, 60, z), (54, 64, z + 3), pl, up=flat("plum", .6))
    rim = flat("plum", .6)
    for lo, hi in (((5, 66, 9), (11, 69, 151)), ((53, 66, 9), (59, 69, 151)), ((11, 66, 9), (53, 69, 15)), ((11, 66, 145), (53, 69, 151))):
        b.box(lo, hi, rim, side=flat("plum", -.2))
    climb(b, 58, 15, 13, 59, 66, 21, "stencil", -1.2), climb(b, 5, 15, 139, 6, 66, 147, "stencil", -1.2)
    b.box((14, 28, 9), (50, 30, 12), dk, up=grating("steel", -1.4)), b.box((14, 28, 148), (50, 30, 151), dk, up=grating("steel", -1.4))
    for x in (16, 46):
        b.box((x, 30, 12), (x + 3, 48, 15), dk), b.box((x, 30, 145), (x + 3, 48, 148), dk)
    return m


def models():
    return [track(), locomotive(), wagon()]

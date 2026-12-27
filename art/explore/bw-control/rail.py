"""Rail: ballasted flat-bottom track, a road switcher and an open hopper wagon.
Claret over black running gear; the rail head is 12 above the ground."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import (T, bars, bolts, box, chequer, door, fan, fill, h01, hazard, hseam, light, louvre, noise, recess, ribs, run, shade, slots,
                      smudge, text, timber, vseam)
from shapes import handrail, ladder_at, pipe
from forms import sheet, tyre, wheel_at

TOP, RAILS = 12, (18, 43)


def cl(d=.2):
    return fill("claret", d)


def dk(d=.1):
    return fill("char", d)


def ballast(d=0):
    """Crushed stone: small lumps, oil down the middle."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = h01(x, y % 64, 3) * .9 + .6 * noise(x, y, 3, 8, 0)
                f.set(x, y, T("stone", d + (1.7 if k > 1.15 else .8 if k > .8 else 0 if k > .42 else -1.3)))
    return Paint(fn)


def track():
    m = Model("straight-rail", (2, 2), "none", res=32, contact=0)
    p = m.part("track")
    p.box((8, 0, 0), (56, 5, 64), ballast(), up=ballast() + shade(16, 0, 16, 64, -.6), only=("up", "north", "south"))
    p.box((4, 0, 0), (60, 2, 64), ballast(-.4), only=("north", "south"))
    for s, x in ((1, 8), (-1, 56)):                               # shoulders of the bed
        lo, hi = ((x - 7, 4, 0), (x, 5, 64)) if s > 0 else ((x, 4, 0), (x + 7, 5, 64))
        p.box(lo, hi, None, up=ballast(-.2), solid=False, rot=("z", 32 * s, (x, 5, 0)))
    tie = timber("h") + Paint(lambda f: [f.rect(x, 1, 6, 6, T("rust", -.4)) or f.rect(x, 3, 1, 2, T("steel", 0)) for x in (6, 31)] and None)
    for z in range(4, 64, 16):
        p.box((10, 4, z), (54, 7, z + 8), fill("timber", -.4), up=tie, only=("up", "north", "south", "east", "west"))
    for x in RAILS:
        p.box((x - 1, 7, 0), (x + 4, 8, 64), fill("rust", -.6), only=("up", "east", "west", "north", "south"))
        p.box((x + 1, 8, 0), (x + 2, 10, 64), fill("rust", -1.4), only=("east", "west", "north", "south"))
        p.box((x, 10, 0), (x + 3, TOP, 64), fill("rust", 0), up=fill("steel", .4) + box(1, 0, 1, 64, "steel", 1.8), only=("up", "east", "west", "north", "south"))
    return m


def bogie(m, b, z, name, half=15):
    """Two axles in a cast side frame with a coil spring between."""
    for i, q in enumerate((z - half, z + half)):
        a = m.part("%s%d" % (name, i), anim=anim("spin", (32, TOP + 7, q), (1, 0, 0), "travel", scale=-360))
        a.box((21, TOP + 5, q - 2), (43, TOP + 9, q + 2), fill("iron", -.4), only=("up", "north", "south"))
        for x in RAILS:
            wheel_at(a, "x", (TOP + 7, q), 7, x, x + 3, tyre(), fill("steel", 1.4))
    f = dk(.3) + shade(0, 0, 60, 1, .8)
    coil = box(None, 1, 10, 8, "iron", -1.4) + Paint(lambda f_: [f_.rect(f_.w // 2 - 4, y, 8, 1, T("iron", 1)) for y in (2, 4, 6, 8)] and None)
    for x0, x1, d in ((11, 15, "west"), (49, 53, "east")):
        b.box((x0, 20, z - half - 9), (x1, 26, z + half + 9), f)
        b.box((x0, 13, z - 8), (x1, 24, z + 8), f, **{d: f + coil})
        for q in (z - half, z + half):
            b.box((x0 - (d == "west"), 15, q - 4), (x1 + (d == "east"), 23, q + 4), fill("iron", .5) + bolts(y=1, pitch=5, d=1.5), **{d: fill("iron", .5) + box(2, 2, 4, 4, "steel", 0)})


def ends(b, z0, z1):
    """Headstocks with a knuckle coupler and hoses, cut to meet the next vehicle at the tile edge."""
    for z, d, a in ((z0, "north", 0), (z1 - 4, "south", 1)):
        b.box((7, 22, z), (57, 32, z + 4), cl(), **{d: cl() + hazard(0, 0, 50, 10, 5)})
        lo, hi = (0, z) if not a else (z + 4, z1 + z0)
        b.box((29, 23, lo + 2 if not a else lo), (35, 28, hi if not a else hi - 2), fill("iron", .4))
        b.box((27, 22, lo if not a else hi - 4), (37, 29, lo + 4 if not a else hi), fill("iron", .8) + shade(5, 0, 1, 7, -2))
        for x in (18, 44):
            b.box((x, 17, z + (0 if not a else 3)), (x + 2, 23, z + (1 if not a else 4)), fill("rubber", .8))


def glass(x, y, w, h):
    def fn(f):
        X = x if x >= 0 else f.w + x - w + 1
        f.rect(X - 1, y - 1, w + 2, h + 2, T("rubber", 0))
        for j in range(h):
            for i in range(w):
                r = (i + j) % 26
                f.set(X + i, y + j, ("glass", 1 + (j < h * .4) + (1 if 5 <= r < 10 or r == 12 else 0)))
    return Paint(fn)


def line(y, h=2, d=0):
    """The lining: one cream band the length of the vehicle."""
    return box(0, y, 999, h, "stencil", d)


def loco():
    m = Model("locomotive", (2, 6), "none", res=32, contact=0)
    b = m.part("body")
    bogie(m, b, 42, "axle_a"), bogie(m, b, 150, "axle_b")
    ends(b, 8, 184)
    # frame, walkways, fuel tank and air reservoirs
    b.box((6, 27, 12), (58, 32, 180), dk(), east=dk() + line(0, 1, .4), west=dk() + line(0, 1, .4), up=dk(.3) + chequer())
    tk = dk(.4) + vseam(14, 42) + bolts(y=1, pitch=6)
    b.box((12, 12, 68), (52, 27, 124), tk, east=tk + box(24, 5, 5, 5, "valve") + smudge(27, 12, 9, 7, -2), west=tk + box(24, 5, 5, 5, "valve"))
    # long hood: engine doors in a row, radiators at the tail, two fans
    z0, z1 = 78, 178
    side_e = cl() + sum((door(35 + 12 * i, 6, 12, 26, False) for i in range(1, 5)), door(35, 6, 12, 26, False)) + louvre(4, 5, 27, 17) + line(-3) + run(48, 6, 14) + run(72, 6, 18) + text("0814", 48, 1) + louvre(38, 10, 6, 8) + louvre(86, 10, 6, 8)
    side_w = cl() + sum((door(5 + 12 * i, 6, 12, 26, False) for i in range(1, 5)), door(5, 6, 12, 26, False)) + louvre(69, 5, 27, 17) + line(-3) + run(40, 6, 16) + run(64, 6, 18) + text("0814", 26, 1) + louvre(8, 10, 6, 8) + louvre(56, 10, 6, 8)
    b.box((15, 32, z0), (49, 68, z1), cl(), east=side_e, west=side_w, south=cl() + hazard(0, 26, 34, 10, 5) + light(14, 3, 6, 3, "sodium", 1) + light(4, 14, 2, 2, "red", 0) + light(28, 14, 2, 2, "red", 0) + door(None, 8, 14, 18, False))
    b.box((17, 68, z0), (47, 71, z1), cl(.3), up=cl(.3) + hseam(33, 60) + bars(1, 3, 24, 3, 7) + smudge(15, 18, 16, 16, -2))
    b.box((19, 71, 143), (45, 73, 175), dk(.4))
    for i, z in enumerate((151, 167)):
        m.part("fan%d" % i, anim=anim("spin", (32, 0, z), (0, 1, 0), "work", scale=300, rate=2)).box((24, 73, z - 8), (40, 74, z + 8), fan("steel", 0, 6) , only=("up",), solid=False)
    b.box((26, 71, 88), (38, 78, 106), fill("rust", -.8) + smudge(9, 0, 14, 7, -1.5), up=fill("rust", -.8) + box(2, 2, 8, 14, "oil"))              # exhaust
    b.box((24, 71, 118), (40, 75, 132), dk(.4) + louvre(1, 1, 14, 3), up=dk(.5) + hseam(6))
    # cab: full width, glazed on every side
    c0, c1 = 46, 78
    cs = cl() + glass(3, 6, 11, 14) + glass(17, 6, 11, 14) + line(-3) + run(14, 22, 12) + bars(1, 4, 26, 3, 8)
    b.box((7, 32, c0), (57, 74, c1), cl(), east=cs, west=cs, north=cl() + glass(3, 6, 15, 12) + glass(-3, 6, 15, 12) + door(3, 22, 10, 20, False), south=cl() + glass(3, 6, 7, 10) + glass(-3, 6, 7, 10))
    b.box((5, 74, c0 - 3), (59, 78, c1 + 3), dk(.4), up=cl(.4) + hseam(18) + bolts(y=2, pitch=6)), b.box((26, 78, 56), (38, 81, 70), dk(.4))
    pipe(b, [(45, 80, 49), (45, 80, 58)], 3, "steel", 0)
    # short hood with number boards and headlamp
    b.box((15, 32, 15), (49, 60, c0), cl(), north=cl() + hazard(0, 18, 34, 10, 5) + door(None, 6, 14, 14, False), east=cl() + door(4, 4, 14, 22, False) + line(-3), west=cl() + door(13, 4, 14, 22, False) + line(-3), up=cl(.3) + vseam(16))
    b.box((21, 60, 14), (43, 67, 24), dk(.5), north=dk(.5) + light(8, 1, 6, 5, "sodium", 1) + box(1, 1, 6, 4, "stencil", .4) + box(15, 1, 6, 4, "stencil", .4))
    # rails along the walkways, steps at the corners
    for x in (6, 57):
        handrail(b, (x, 32, 82), (x + 1, 49, 180)), handrail(b, (x, 32, 12), (x + 1, 49, 44))
    for z in (12, 179):
        handrail(b, (6, 32, z), (22, 49, z + 1)), handrail(b, (42, 32, z), (58, 49, z + 1))
    for x in (6, 54):
        for z in (13, 170):
            b.box((x, 14, z), (x + 4, 27, z + 9), dk(-1.2) + box(0, 0, 1, 13, "char", .8) + box(-1, 0, 1, 13, "char", .8) + box(0, 6, 9, 1, "steel", .4) + box(0, 12, 9, 1, "steel", .4))
    return m


def wagon():
    m = Model("cargo-wagon", (2, 5), "none", res=32, contact=0)
    b = m.part("body")
    bogie(m, b, 34, "axle_a", 14), bogie(m, b, 126, "axle_b", 14)
    ends(b, 8, 152)
    b.box((26, 26, 12), (38, 32, 148), dk(), up=dk(.2))
    for z in (12, 120):                                           # end platforms
        b.box((7, 30, z), (57, 33, z + 28), dk(.2), up=dk(.3) + chequer())
    for x in (7, 53):
        b.box((x, 28, 12), (x + 4, 33, 148), dk(.2), up=dk(.4))
    # hopper body: ribbed sides, sheets sloping in at both ends, chutes between the bogies
    rb = lambda s: cl() + ribs(16, 3, .8, start=6) + shade(0, 0, 200, 2, .5) + box(0, -3, 200, 3, "char", .3) + bolts(y=-2, pitch=8) + s    # noqa: E731
    mk = text("W-2207", 52, 9) + text("40T", 90, 9) + run(30, 3, 26) + run(77, 3, 20) + run(104, 3, 24, w=2)
    rust = fill("rust", -.2) + vseam(*range(8, 130, 16)) + shade(0, 14, 200, 30, -.8)
    lean = 24                                                     # how far the end sheets slope in

    def cut(paint):
        """A side sheet: a trapezium, so the sloping ends show."""
        def fn(f):
            paint(f)
            for y in range(f.h):
                q = lean * y / f.h
                for x in range(f.w):
                    if x + 1 < q or f.w - x < q:
                        f.set(x, y, None)
        return Paint(fn)
    for x0, x1, o, i in ((6, 9, "west", "east"), (55, 58, "east", "west")):
        b.box((x0, 33, 14), (x1, 72, 146), None, **{o: cut(rb(mk)), i: cut(rust)}, solid=False)
        b.box((x0, 33, 14 + lean), (x1, 72, 146 - lean), None)
        b.box((x0 - 1, 70, 13), (x1 + 1, 74, 147), cl(.4) + bolts(y=1, pitch=8), up=cl(.5))
        for z in (14, 142):
            b.box((x0, 33, z), (x1, 70, z + 4), cl(.2) + bolts(x=1, pitch=8))
    for z0, z1 in ((13, 17), (143, 147)):
        b.box((9, 70, z0), (55, 74, z1), cl(.4), up=cl(.5))
    L = math.hypot(39, lean)
    sl = cl(.1) + ribs(15, 3, .8, start=6)
    for z, d in ((14, 1), (146, -1)):
        sheet(b, (32, 52.5, z + d * lean / 2), (-d, 0, 0), (0, 39 / L, -d * lean / L), 52, round(L), sl, rust)
    b.box((9, 33, 14 + lean), (55, 40, 146 - lean), None, up=fill("rust", -.8) + slots((0,) * 31 + (-1.5,)) + smudge(23, 42, 22, 40, -1.2), north=cl(), south=cl())
    for z in (56, 102):
        b.box((9, 64, z), (55, 67, z + 3), dk(.3))
    ch = cl(0) + bolts(y=2, pitch=6)
    for z in (56, 82):
        b.box((14, 16, z), (50, 33, z + 22), ch, east=ch + recess(4, 7, 14, 7, "char"), west=ch + recess(4, 7, 14, 7, "char"))
    # end platform fittings
    ladder_at(b, (58, 20, 17), (59, 72, 25)), ladder_at(b, (5, 20, 135), (6, 72, 143))
    b.box((44, 33, 9), (46, 62, 11), dk(.4))
    b.box((39, 56, 8), (51, 68, 9), None, only=("north", "south"), **{d: Paint(lambda f: [f.set(x, y, T("valve", .4)) for y in range(12) for x in range(12) if 4.4 < math.hypot(x - 5.5, y - 5.5) < 6.2 or x in (5, 6) and 0 < y < 11 or y in (5, 6) and 0 < x < 11] and None) for d in ("north", "south")}, solid=False)
    return m


def models():
    return [track(), loco(), wagon()]

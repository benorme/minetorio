"""Rail: portable track panels on pressed-steel sleepers, a centre-cab field
shunter with lift-off bonnets, and a skeleton wagon carrying three demountable
tubs. Wine red over black running gear, a cream band and a cream cab roof."""
import math
from kit import Model, anim
from kit.paint import Paint, at
from painters import (T, add, arrow, bars, bolts, box, canvas, castings, chequer, door, fan, fill, frame, h01, hazard, hseam, light, louvre, noise, pocket,
                      recess, ribs, run, shade, slots, smudge, text, vseam)
from shapes import annulus, bar, handrail, hcyl, ladder_at, lamp, lug, pipe, slope, vcyl

RAIL, TOP, R = (18, 43), 11, 7                                   # west edge of each rail head, rail top, wheel radius
AX = TOP + R


def track():
    m = Model("straight-rail", (2, 2), "none", res=32, contact=0)
    b = m.part("track")

    def stones(f):
        for y in range(f.h):
            for x in range(f.w):
                e = min(x, f.w - 1 - x)
                if e < 5 and h01(x // 2, y // 2, 3) > .25 + e * .16:
                    f.set(x, y, None)
                    continue
                s = (y % 16)
                f.set(x, y, T("concrete", -1.1 + 1.7 * (h01(x // 2 + (y // 2 % 2), y // 2, 6) - .5) - (.8 if 12 < x < f.w - 12 and s in (0, 11) else 0) - (.5 if abs(x - f.w / 2) < 12 else 0)))
    b.box((2, 0, 0), (62, 2, 64), None, up=Paint(stones), solid=False).facet = "lrtb"
    for z in range(3, 64, 16):                                   # pressed steel troughs, shoulders turned down
        sl = fill("char", -.5) + smudge(25, 5, 17, 6, -1.4, "rust") + box(6, 1, 9, 7, "rust", -.9) + box(-7, 1, 9, 7, "rust", -.9) + bolts(y=2, pitch=3, start=6) + shade(0, 4, 60, 1, .6)
        q = b.box((7, 1, z), (57, 5, z + 10), fill("char", -1.2), up=sl, east=fill("char", -.4), west=fill("char", -.4))
        q.facet = "lr"
    for x in RAIL:
        web = fill("rust", -.6) + shade(0, 0, 64, 1, .8) + shade(0, 1, 64, 1, -1.2) + box(27, 2, 10, 3, "char", .2) + bolts(y=3, pitch=3, start=28)
        q = b.box((x - 2, 5, 0), (x + 5, 6, 64), None, up=fill("rust", -.3), solid=False)
        q.facet = "lrtb"
        q = b.box((x, 5, 0), (x + 3, TOP, 64), fill("rust", -.8), east=web, west=web, up=fill("steel", .9) + shade(0, 0, 1, 64, -1.6) + Paint(lambda f: [add(f, i, 31, -2) for i in range(3)] and None))
        q.facet = "lrtb"
    return m


def wheel(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            f.set(x, y, None if r > c + .1 else T("steel", 1) if r > c - 1.4 else T("char", -.9) if r > 3 and int(math.degrees(math.atan2(y + .5 - c, x + .5 - c)) // 45) % 2 else T("char", .5))


def bogie(m, b, z, name, wb=28):
    """Two axles in a cast frame, springs over the boxes."""
    for i, q in enumerate((z - wb // 2, z + wb // 2)):
        a = m.part("%s%d" % (name, i), anim=anim("spin", (32, AX, q), (1, 0, 0), "travel", scale=-360))
        for x in RAIL:
            a.box((x, AX - R, q - R), (x + 3, AX + R, q + R), None, east=Paint(wheel), west=Paint(wheel), solid=False).facet = "lrtb"
        a.box((20, AX - 2, q - 2), (44, AX + 2, q + 2), fill("steel", -1.4), only=("up", "down", "north", "south"))
    for x0, x1 in ((11, 15), (49, 53)):
        fr = fill("char", .4) + hseam(1) + bolts(y=3, pitch=5)
        b.box((x0, 17, z - wb // 2 - 7), (x1, 24, z + wb // 2 + 7), fr)
        spring = fill("char", .2) + slots((1, -1.6)) + smudge(6, 7, 6, 6, -.6, "oil")
        for q in (z - wb // 2, z + wb // 2):
            b.box((x0 - 1, 13, q - 4), (x1 + 1, 21, q + 4), fill("iron", .8) + box(2, 2, 4, 4, "steel", .4), up=fill("iron", .8))
        b.box((x0 - 1, 14, z - 6), (x1 + 1, 25, z + 6), fill("char", .2), east=spring, west=spring)


def ends(b, z0, z1):
    """Buffer beam with its hazard paint, a pair of buffers and the coupling hook."""
    for z, d, s in ((z0, -1, "north"), (z1, 1, "south")):
        lo, hi = min(z, z - d * 4), max(z, z - d * 4)
        b.box((7, 21, lo), (57, 31, hi), fill("wine", .1), **{s: fill("wine", .1) + hazard(0, 0, 50, 10, 5) + box(19, 0, 12, 10, "ink", 0)})
        for x in (14, 50):
            a, c = min(z, z + d * 4), max(z, z + d * 4)
            b.box((x - 2, 24, a), (x + 2, 28, c), fill("steel", .3))
            a, c = min(z + d * 4, z + d * 6), max(z + d * 4, z + d * 6)
            b.box((x - 5, 21, a), (x + 5, 31, c), fill("steel", -.5) + frame("steel", .3, 1))
        a, c = min(z, z + d * 7), max(z, z + d * 7)
        b.box((30, 22, a), (34, 27, c), fill("steel", -.8), up=fill("steel", .2))


def loco():
    m = Model("locomotive", (2, 6), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    w = lambda d=.1: fill("wine", d)                             # noqa: E731
    bogie(m, b, 42, "axle_a"), bogie(m, b, 150, "axle_b")
    ends(b, 8, 184)
    sill = fill("char", .1) + shade(0, 0, 200, 1, 1) + box(0, 1, 200, 1, "cream", 0)
    b.box((7, 27, 12), (57, 33, 180), sill + pocket(50, 104, y=2, w=14, h=3), up=fill("char", .3) + chequer())
    # fuel tank slung between the bogies, air reservoirs beside it
    t = fill("char", .3) + frame("char", .7, 1) + text("DIESEL", 5, 5) + run(38, 2, 6, "oil")
    b.box((9, 12, 72), (55, 27, 120), fill("char", .3) + frame("char", .7, 1), east=t, west=t, up=None)
    # two bonnets, each a row of lift-off panels with eyes on top
    for i, (z0, z1) in enumerate(((14, 70), (122, 178))):
        s = w() + vseam(14, 28, 42) + hseam(3) + louvre(3, 9, 9, 13) + louvre(17, 9, 9, 13) + door(29, 7, 12, 19) + louvre(45, 9, 8, 13) + box(0, -3, 60, 2, "cream", 0) + run(28, 5, 12)
        nose = w() + recess(6, 5, 24, 18, "char", 0) + Paint(lambda f: [add(f, x, y, 1.4 if x % 3 == 0 else 0) for x in range(6, 30) for y in range(6, 22)] and None) + box(0, -3, 40, 2, "cream", 0)
        b.box((14, 33, z0), (50, 60, z1), s, north=nose, south=nose, up=None)
        slope(b, (14, z0), (50, z1), 60, 4, (5, 4), w(.2))
        b.box((19, 63, z0 + 4), (45, 64, z1 - 4), None, up=w(.3) + vseam() + hseam(16, 32) + at(3, 1 if i == 0 else 28, 20, 20, fill("char", -1.3)) + bolts(x=1, pitch=6) + bolts(x=-2, pitch=6))
        f = m.part("fan%d" % i, anim=anim("spin", (32, 0, (z0 + 15) if i == 0 else (z0 + 42)), (0, 1, 0), "work", scale=400))
        q = z0 + 15 if i == 0 else z0 + 42
        f.box((22, 65, q - 10), (42, 66, q + 10), None, up=fan("steel", -.5, 6), solid=False)
        q = z0 + 38 if i == 0 else z0 + 16
        vcyl(b, (32, q), 4, 64, 78, fill("rust", -.6) + smudge(12, 0, 40, 10, -2), fill("oil", -1), n=8)
        for x in (21, 41):
            lug(b, x, 64, z0 + 26 if i == 0 else z0 + 28, "z")
        z = z0 - 1 if i == 0 else z1
        b.box((25, 54, z), (39, 61, z + 1), fill("char", .4), **{"north" if i == 0 else "south": fill("char", .4) + light(1, 1, 5, 5, "sodium", 1) + light(8, 1, 5, 5, "sodium", 1)})
    # centre cab: glass all round, cream roof
    side = w() + win(4, 6, 14, 17) + win(34, 6, 14, 17) + door(20, 4, 12, 38) + win(22, 7, 8, 13) + box(0, -6, 60, 3, "cream", 0) + text("08", 7, 29) + text("62T", 35, 29) + run(33, 24, 14)
    end = w() + win(3, 5, 11, 11) + win(17, 5, 14, 11) + win(-14, 5, 11, 11)
    b.box((8, 33, 70), (56, 78, 122), side, north=end, south=end, up=None)
    rf = fill("cream", .1) + hseam(17, 34) + bolts(y=2, pitch=6) + bolts(y=-3, pitch=6)
    b.box((5, 77, 66), (59, 80, 126), fill("cream", -.3), up=rf, down=fill("char", -1))
    b.box((10, 80, 71), (54, 83, 121), fill("cream", -.1), up=rf + bars(1, 20, 6, 4, 10, 2, "ink", 0) + smudge(22, 45, 16, 9, -1.4))
    hcyl(b, "x", (86, 112), 4, 16, 48, lambda k: ("canvas", -.9 if k % 9 == 4 else .6), (fill("canvas"), fill("canvas")), n=8)      # rolled tarpaulin on the roof
    lug(b, 13, 83, 74), lug(b, 51, 83, 74)
    lamp(b, (29, 83, 78), (35, 87, 84), "amber", 0)
    for x in (7, 56):
        handrail(b, (x, 33, 14), (x + 1, 50, 69), "cream", .2), handrail(b, (x, 33, 123), (x + 1, 50, 178), "cream", .2)
    for z in (12, 172):                                          # corner steps
        for x in (5, 53):
            q = x + 5 if x > 30 else x
            b.box((q, 12, z), (q + 1, 27, z + 9), Paint(lambda f: [f.set(i, j, T("char", .7) if i in (0, f.w - 1) or j % 7 >= f.h % 7 + 5 or j == f.h - 1 or j % 7 == 0 else None) for i in range(f.w) for j in range(f.h)] and None), only=("east", "west"), solid=False)
            b.box((x, 12, z), (x + 6, 13, z + 9), fill("char", .6))
    return m


def win(x, y, w, h):
    def fn(f):
        X = x if x >= 0 else f.w + x
        f.rect(X - 1, y - 1, w + 2, h + 2, T("rubber", 0))
        for j in range(h):
            for i in range(w):
                r = (i + j) % 22
                f.set(X + i, y + j, ("glass", 1 + (j < h * .4) + (2 if 4 <= r < 8 or r == 10 else 0)))
    return Paint(fn)


def wagon():
    m = Model("cargo-wagon", (2, 5), "none", res=32, contact=0)
    b = m.part("body")
    w = lambda d=.1: fill("wine", d)                             # noqa: E731
    bogie(m, b, 32, "axle_a"), bogie(m, b, 128, "axle_b")
    ends(b, 8, 152)
    # skeleton: a spine, outriggers with twist locks, nothing else between the tubs
    b.box((22, 24, 12), (42, 31, 148), fill("char", .1) + shade(0, 0, 140, 1, .9) + shade(0, 1, 140, 4, -1), up=fill("char", .1) + bolts(x=1, pitch=8) + bolts(x=-2, pitch=8))
    for z in (16, 46, 62, 94, 110, 140):
        b.box((8, 27, z), (56, 32, z + 5), fill("char", .4), up=fill("char", .5) + box(0, 0, 5, 5, "steel", .4) + box(-1, 0, 5, 5, "steel", .4))
    b.box((16, 13, 68), (48, 24, 92), fill("char", .2) + door(3, 1, 18, 9), up=None)
    for i, z in enumerate((12, 58, 104)):
        L = 44
        s = w() + ribs(9, 2, .7, start=8) + frame("wine", .5, 3) + castings("char", .7, 6)
        num = ("TUB 14", "TUB 09", "TUB 22")[i]
        lng = s + box(9, 4, 26, 8, "wine", -.4) + text(num, 10, 5) + pocket(8, 25, y=28, w=10, h=4) + run(34, 14, 14) + shade(0, 14, 44, 2, .2)
        inner = fill("rust", -.4) + ribs(9, 2, -.7, start=8) + smudge(20, 30, 40, 18, -1.2)
        b.box((8, 32, z), (11, 66, z + L), lng, east=inner), b.box((53, 32, z), (56, 66, z + L), lng, west=inner)
        b.box((11, 32, z), (53, 66, z + 3), s, south=inner), b.box((11, 32, z + L - 3), (53, 66, z + L), s, north=inner)
        b.box((11, 32, z + 3), (53, 35, z + L - 3), None, up=fill("rust", -.9) + smudge(21, 19, 20, 16, -1.2, "dirt"))
        if i == 1:                                               # one travels sheeted
            slope(b, (7, z), (57, z + L), 65, 7, (12, 10), canvas(.2, 11))
            b.box((21, 71, z + 11), (43, 72, z + L - 11), None, up=canvas(.5, 11))
            for d, lo, hi in (("east", (56, 60, z), (57, 66, z + L)), ("west", (7, 60, z), (8, 66, z + L))):
                b.box(lo, hi, None, solid=False, **{d: canvas(-.2, 11)})
        else:
            for x in (13, 49):
                lug(b, x, 66, z + 4 if i == 0 else z + 38, "x", "char", 1)
    ladder_at(b, (56, 18, 146), (57, 62, 152), "cream", 0), ladder_at(b, (7, 18, 9), (8, 62, 15), "cream", 0)
    return m


def models():
    return [track(), loco(), wagon()]

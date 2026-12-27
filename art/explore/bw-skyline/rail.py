"""Rail: a road switcher, a hopper car and the track under them. Plum over
black running gear, a cream sill line; no other family has either."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, bolts, box, chequer, door, fan, fill, grate, h01, hazard, hseam, light, louvre, mesh, noise, plate, recess, ribs,
                      run, shade, slots, smudge, text, vseam)
from shapes import handrail, hcyl, lamp, round_cap, strut, turned, vcyl
from drills import win

TOP, AX = 12, (18, 43)                                           # rail head above ground; the two rails, 3 wide
P = lambda d=.1: fill("plum", d)                                 # noqa: E731


def ballast(f):
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("stone", 2.6 * (h01(x // 2, y // 2, 7) - .5) + .9 * (h01(x, y, 3) - .5) - (.9 if 14 < x < 24 or 40 < x < 50 else 0)))


def track():
    m = Model("straight-rail", (2, 2), "none", res=32, contact=0)
    b = m.part("track")
    bl = Paint(ballast)
    b.box((2, 0, 0), (62, 2, 64), bl, only=("up", "east", "west"))
    b.box((7, 2, 0), (57, 4, 64), bl, only=("up", "east", "west"))
    from painters import timber
    for z in (4, 20, 36, 52):
        b.box((10, 4, z), (54, 7, z + 8), timber("h"), up=timber("h") + box(6, 2, 7, 4, "rust", -.4) + box(31, 2, 7, 4, "rust", -.4), only=("up", "north", "south", "east", "west"))
    for x in AX:
        b.box((x - 1, 7, 0), (x + 4, 8, 64), fill("rust", -.6), only=("up",))
        b.box((x, 7, 0), (x + 3, TOP, 64), fill("rust", -.8) + shade(0, 0, 64, 2, .7), up=fill("steel", 1.7) + box(0, 0, 1, 64, "rust", .4), only=("up", "east", "west"))
    return m


def disc(f):
    """Wheel face: bright tyre, dark dished web."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            f.set(x, y, T("steel", 1.0 if r > c - 1.6 else -1.5 if r > 2.6 else 0))


def truck(m, b, z, name, wb=30):
    """A two-axle truck centred at z: wheels, side frames, springs, axleboxes."""
    for i, q in enumerate((z - wb // 2, z + wb // 2)):
        a = m.part("%s%d" % (name, i), anim=anim("spin", (32, TOP + 7, q), (1, 0, 0), "travel", scale=-360))
        for x, e in ((AX[0], (Paint(disc), None)), (AX[1], (None, Paint(disc)))):
            hcyl(a, "x", (TOP + 7, q), 7, x, x + 3, lambda k: ("steel", .8 if k == 1 else -.4), e, n=8)
        a.box((21, TOP + 5, q - 2), (43, TOP + 9, q + 2), fill("steel", -1.6), only=("up", "north", "south", "down"))
    fr = fill("char", .5)
    for x0, x1 in ((12, 16), (48, 52)):
        s = fr + shade(0, 0, 99, 1, .8) + box(wb // 2 + 2, 2, 12, 9, "steel", -1.3) + Paint(lambda f: [add(f, x, y, -1.2) for x in range(wb // 2 + 2, wb // 2 + 14, 2) for y in range(2, 11)] and None)
        b.box((x0, 21, z - wb // 2 - 8), (x1, 25, z + wb // 2 + 8), fr, only=("east", "west", "north", "south"))
        b.box((x0, 14, z - 8), (x1, 25, z + 8), fr, east=s_(9), west=s_(9))
        for q in (z - wb // 2, z + wb // 2):
            b.box((x0 - 1, 17, q - 3), (x1 + 1, 23, q + 3), fill("char", 1), east=fill("char", 1) + box(1, 1, 4, 4, "steel", .6), west=fill("char", 1) + box(1, 1, 4, 4, "steel", .6), only=("east", "west", "north", "south", "up"))


def s_(h):
    """Leaf springs in the bolster opening."""
    return fill("char", .3) + box(2, 2, 12, h - 1, "steel", -1) + Paint(lambda f: [add(f, x, y, -1.4 if y % 2 else .5) for x in range(2, 14) for y in range(2, h + 1)] and None)


def ends(b, z0, z1, L):
    """Pilot beams and knuckle couplers that meet at the tile's edge."""
    for z, d in ((z0, "north"), (z1 - 4, "south")):
        b.box((9, 14, z), (55, 26, z + 4), fill("char", .2), **{d: fill("char", .2) + hazard(0, 0, 46, 5, 5)})
        a, c = (0, z0) if d == "north" else (z1, L)
        b.box((29, 18, a), (35, 24, c), fill("steel", -.9) + shade(0, 0, 9, 1, .8))
        for x in (14, 48):
            b.box((x, 12, z - 1 if d == "north" else z + 4), (x + 1, 24, z if d == "north" else z + 5), fill("rubber", .8))


def loco():
    m = Model("locomotive", (2, 6), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    truck(m, b, 44, "axle_a"), truck(m, b, 148, "axle_b")
    ends(b, 6, 186, 192)
    cream = box(0, 2, 200, 2, "stencil", -.2)
    sill = fill("char", .2) + cream
    b.box((8, 25, 10), (56, 31, 182), sill, up=fill("char", .4) + chequer())
    # fuel tank slung between the trucks
    hcyl(b, "z", (17, 32), 10, 72, 120, lambda k: ("char", -1.0 if k % 16 == 0 else .3), (fill("char", .2), fill("char", .2)), n=8)
    b.box((11, 14, 76), (16, 24, 116), fill("char", .5) + vseam(13, 26)), b.box((48, 14, 76), (53, 24, 116), fill("char", .5) + vseam(13, 26))
    # low nose, cab, long hood, flared radiator: the outline steps up, along and out
    n = P() + hseam(4)
    b.box((17, 31, 14), (47, 50, 40), n, north=n + door(8, 3, 13, 15) + light(3, 5, 3, 3, "sodium", 2) + light(24, 5, 3, 3, "sodium", 2) + box(0, -3, 30, 2, "stencil", 0), up=P(.2) + bars(2, 4, 4, 3, 8) + bolts(y=2, pitch=5),
          east=n + box(0, -3, 30, 2, "stencil", 0) + louvre(6, 6, 12, 6), west=n + box(0, -3, 30, 2, "stencil", 0) + louvre(6, 6, 12, 6))
    c = P() + vseam(14)
    side = P() + box(0, 24, 60, 2, "stencil", 0) + win(3, 5, 9, 13) + win(15, 5, 12, 13) + text("42", 3, 29) + run(13, 27, 10)
    b.box((10, 31, 40), (54, 74, 70), P(), east=side, west=side,
          north=P() + win(4, 6, 14, 11) + win(26, 6, 14, 11), south=P() + win(2, 6, 5, 9) + win(37, 6, 5, 9))
    b.box((8, 74, 37), (56, 77, 73), fill("char", .4), up=P(.2) + bolts(y=2, pitch=6) + bars(2, 5, 6, 3, 9))
    b.box((26, 77, 38), (38, 82, 45), fill("char", .4), north=fill("char", .2) + light(2, 1, 3, 3, "sodium", 2) + light(7, 1, 3, 3, "sodium", 2))
    b.box((24, 77, 56), (28, 80, 68), fill("steel", 0))                            # horn
    L = 86
    doors = P() + vseam(*range(11, L, 12)) + hseam(3) + sum_([box(9 + 12 * i, 14, 1, 3, "steel", .4) for i in range(7)]) + louvre(13, 6, 9, 9) + louvre(37, 6, 9, 9) + louvre(61, 6, 9, 9) + box(0, -3, L, 2, "stencil", 0) + run(24, 5, 16) + run(71, 5, 18) + smudge(30, 0, 24, 12, -1.4)
    b.box((17, 31, 70), (47, 61, 156), P(), east=doors, west=doors)
    b.box((18, 61, 70), (46, 63, 156), P(.1), up=P(.2) + hseam(22, 44, 66) + smudge(14, 24, 13, 26, -2) + bolts(x=2, pitch=6) + bolts(x=-3, pitch=6))
    for z in (84, 100):
        b.box((26, 63, z), (38, 74, z + 7), fill("rust", -.8) + smudge(6, 0, 12, 12, -1.6), up=fill("oil", -.6))      # stacks
    r = P() + vseam(13)
    b.box((12, 48, 156), (52, 72, 182), r, east=r + box(2, 4, 22, 15, "char", -.6) + slots_on(2, 4, 22, 15), west=r + box(2, 4, 22, 15, "char", -.6) + slots_on(2, 4, 22, 15), up=P(.2) + bolts(y=2, pitch=6), down=fill("char", -.6))
    s = P() + box(0, -3, 40, 2, "stencil", 0)
    b.box((17, 31, 156), (47, 48, 182), s, south=s + light(6, 3, 3, 3, "red", 0) + light(21, 3, 3, 3, "red", 0) + door(11, 2, 9, 13))
    turned(b, (32, 72, 169), [(12, 0), (12, 3)], fill("char", .4), 8)
    b.box((20, 72, 157), (44, 73, 181), None, up=round_cap(fill("oil", -.4), 12, 8), solid=False)
    f = m.part("fan", anim=anim("spin", (32, 0, 169), (0, 1, 0), "work", scale=360, rate=2))
    f.box((21, 74, 158), (43, 75, 180), fan("steel", -.8, 6), only=("up",), solid=False)
    for x in (8, 55):
        handrail(b, (x, 31, 71), (x + 1, 48, 155)), handrail(b, (x, 31, 11), (x + 1, 48, 39))
    handrail(b, (8, 31, 10), (56, 48, 11))
    for z in (11, 171):                                          # corner steps
        for x in (7, 53):
            b.box((x, 13, z), (x + 4, 25, z + 10), fill("char", .1) + slots((.9, -1.6, -1.6, -1.6)))
    return m


def slots_on(x, y, w, h):
    return Paint(lambda f: [add(f, i, j, 1.6 if (i - x) % 3 == 0 else -.8 * (j % 2)) for j in range(y, y + h) for i in range(x, x + w)] and None)


def sum_(ps):
    o = ps[0]
    for p in ps[1:]:
        o = o + p
    return o


def wagon():
    m = Model("cargo-wagon", (2, 5), "none", res=32, contact=0)
    b = m.part("body")
    truck(m, b, 30, "axle_a"), truck(m, b, 130, "axle_b")
    ends(b, 6, 154, 160)
    b.box((28, 24, 10), (36, 32, 150), fill("char", .2))
    # tub: straight sides, both ends sloped in to the discharge doors
    rib = [1 + 17 * i for i in range(9)]
    pl = P() + sum_([ribs(999, 3, .7, start=x) for x in rib]) + run(29, 4, 20) + run(80, 4, 26, w=2) + run(112, 4, 18)
    inner = fill("rust", -.4) + vseam(34, 68, 102) + Paint(lambda f: [add(f, x, y, -1.6 * y / f.h) for y in range(f.h) for x in range(f.w)] and None)
    Z0, Z1, Y0, Y1, IN = 10, 150, 28, 70, 34
    def tub(paint):                                              # the side plate follows the slope sheets
        def fn(f):
            paint(f)
            for y in range(f.h):
                k = max(0, (y - 16)) / (f.h - 16) * IN
                for x in range(f.w):
                    if x + .5 < k or f.w - x - .5 < k:
                        f.set(x, y, None)
                    elif x + .5 < k + 2 or f.w - x - .5 < k + 2:
                        f.set(x, y, T("plum", .9))
        return Paint(fn)
    out_ = tub(pl + text("HX-207".replace("X", "C").replace("-", "-"), 58, 8) + text("70T", 24, 8) + bars(2, 96, 7, 3, 7) + box(0, 1, 140, 2, "stencil", -.2))
    for x, o_, i_ in ((8, "west", "east"), (53, "east", "west")):
        b.box((x, Y0, Z0), (x + 3, Y1, Z1), None, solid=False, **{o_: out_, i_: tub(inner)})
    b.box((7, Y1, Z0 - 1), (12, Y1 + 3, Z1 + 1), P(.3)), b.box((52, Y1, Z0 - 1), (57, Y1 + 3, Z1 + 1), P(.3))
    b.box((12, Y1, Z0 - 1), (52, Y1 + 3, Z0 + 4), P(.3)), b.box((12, Y1, Z1 - 4), (52, Y1 + 3, Z1 + 1), P(.3))
    e = P() + ribs(11, 2, .7, start=6)
    b.box((11, 54, Z0), (53, Y1, Z0 + 2), e, south=inner), b.box((11, 54, Z1 - 2), (53, Y1, Z1), e, north=inner)
    Ls = round(math.hypot(54 - Y0, IN))
    a = math.degrees(math.atan2(IN, 54 - Y0))
    for d, z, s in (("n", Z0, 1), ("s", Z1, -1)):
        zz = (z, z + 1) if s > 0 else (z - 1, z)
        b.box((11, 54 - Ls, zz[0]), (53, 54, zz[1]), None, north=e if s > 0 else inner, south=inner if s > 0 else e, solid=False, rot=("x", -s * a, (11, 54, z)))
    # floor saddle and the two door hoppers under it
    b.box((11, 28, 44), (53, 30, 116), fill("char", 0), up=fill("rust", -1.4) + smudge(21, 36, 30, 40, -1))
    for z in (48, 84):
        b.box((14, 15, z), (50, 28, z + 28), P(-.2) + hseam(3) + bolts(y=6, pitch=6), south=P(-.2) + hseam(3)), b.box((18, 12, z + 6), (46, 15, z + 22), fill("steel", -1))
    for z in (56, 78, 100):
        b.box((11, 62, z), (53, 65, z + 3), fill("char", .3))
    for z in (Z0 + 2, Z1 - 12):                                  # end platforms, ladders
        b.box((12, 24, z), (52, 26, z + 10), fill("char", .3), up=fill("char", .5) + grate())
    from shapes import ladder_at
    for x, z in ((56, 12), (7, 12), (56, 140), (7, 140)):
        ladder_at(b, (x, 22, z), (x + 1, 72, z + 8), "steel", 0)
    return m


def models():
    return [track(), loco(), wagon()]

"""Steel furnace, variation A: a cast-iron box stove at plant size.

Ribbed panels bolted between corner posts, on four legs over an ash pan. A fire
door with a mica window on every side; a cooking plate with one round lid that
sits just proud of its hole; a fat stovepipe out of one corner, with a damper
and a rain cap."""
import math
import painters
import palette
from kit import Model, anim
from kit.paint import Paint, at
from painters import (T, add, bars, bolts, box, fill, frame, h01, hseam, noise, run, shade, slots, smudge, text)
from shapes import annulus, cone, lug, round_cap, vcyl

METALS = {"blued": "#343e4e", "straw": "#4b3d2f"}               # steel that has been hot: temper colours
painters.METAL |= set(METALS)
painters.PALETTE = palette.make(metals=METALS)                 # the build's palette does not reach the finish pass by itself

M = "char"
SIDES = ("north", "east", "west", "south")
OPP = {"south": "north", "north": "south", "east": "west", "west": "east"}
LID, PIPE = (38, 38), (15, 15)


def temper(dist, a, b):
    """Heat colours by distance from the fire: bare and scaled, blue, straw, then blacking."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                t = f.get(x, y)
                if not t or len(t) > 2 or t[0] != M:
                    continue
                q = (dist(x, y) - a) / (b - a) + .5 * (noise(x, y, 6, 14) - .5) + .12 * (h01(x, y, 15) - .5)
                if q < .42:
                    f.set(x, y, ("blued", t[1] + .2 - .5 * max(0, .2 - q)))
                elif q < .72 and h01(x, y, 16) > .25:
                    f.set(x, y, ("straw", t[1] - .3))
    return Paint(fn)


def fire(f):
    """Flames over a bright bed, seen through mica."""
    for y in range(f.h):
        for x in range(f.w):
            up = (f.h - 1 - y) / f.h
            tongue = noise(x * 1.5, y * .55, 4, 23)
            k = 4.3 - 3.6 * up + 2.2 * (tongue - .5)
            f.set(x, y, ("fire", max(0, min(4, int(k))), 1))


def window(w, h, nx, ny):
    """Mica panes in a cast grid."""
    def fn(f):
        fire(f)
        for y in range(h):
            for x in range(w):
                if any(x == i * (w + 1) // nx - 1 for i in range(1, nx)) or any(y == j * (h + 1) // ny - 1 for j in range(1, ny)):
                    f.set(x, y, T(M, -.8))
        for x, y in ((0, 0), (w - 1, 0), (1, 0), (w - 2, 0), (0, 1), (w - 1, 1)):
            f.set(x, y, T(M, .3))
    return Paint(fn)


def leaf(f):
    """The door: a heavy casting, its window, and an air slide under it."""
    fill(M, .8)(f)
    W, H = f.w, f.h
    X, Y, w, h = 2, 4, W - 4, H - 11
    for i in range(X - 1, X + w + 1):
        for j in range(Y - 1, Y + h + 1):
            f.set(i, j, T(M, -1.4 if j < Y or i < X else 1.6 if j == Y + h else .2))
    at(X, Y, w, h, window(w, h, 3, 2))(f)
    for i in range(4, W - 4):                                    # air slide
        f.set(i, H - 5, T(M, -1.5) if (i - 4) % 4 == 3 else ("fire", 2 if (i // 4) % 2 else 1, 1))
        f.set(i, H - 4, T(M, -1.5) if (i - 4) % 4 == 3 else ("fire", 1, 1))
        add(f, i, H - 3, 1)
    bolts(y=1, pitch=5)(f)


def gleam(f):
    """Rolled sheet: a hard narrow highlight on every fourth gore, soft either side."""
    for x in range(f.w):
        q = math.cos(math.tau * (x + 6) / f.w * 4)
        for y in range(f.h):
            add(f, x, y, 1.5 * max(0, q) ** 3 - .5 * max(0, -q))


def rubbed(f):
    """The top arris of a casting, worn to bright metal in lengths."""
    for x in range(f.w):
        if noise(x, 0, 7, f.w) > .38:
            f.set(x, 0, T("steel", -.2 + noise(x, 3, 4, 2)))


def side_of(s, u0, u1, y0, y1, z0, z1):
    """A box given for the south side, turned to side s: u runs along the side,
    z is the distance out from the north-west edge as the south sees it."""
    if s == "south":
        return (u0, y0, z0), (u1, y1, z1)
    if s == "north":
        return (64 - u1, y0, 64 - z1), (64 - u0, y1, 64 - z0)
    if s == "east":
        return (z0, y0, 64 - u1), (z1, y1, 64 - u0)
    return (64 - z1, y0, u0), (64 - z0, y1, u1)


def models():
    m = Model("steel-furnace", (2, 2), "none", res=32, contact=0, pose={"work": .4})
    b = m.part("body")
    c = lambda d=.4: fill(M, d)                                   # noqa: E731
    ox = lambda d=.2: fill("oxide", d)                            # noqa: E731
    # legs on their pads
    for x in (3, 49):
        for z in (3, 49):
            b.box((x, 0, z), (x + 12, 2, z + 12), c(.2), up=c(.6))
            b.box((x + 2, 2, z + 2), (x + 10, 12, z + 10), c(1.1), only=SIDES)
    # ash pan, slung under the grate with a line of fire above it
    b.box((13, 3, 13), (51, 9, 51), ox() + hseam(1) + box(None, 3, 10, 1, "steel", .8) + box(None, 4, 10, 1, "ink"))
    b.box((15, 9, 15), (49, 12, 49), None, side=Paint(lambda f: [f.set(x, y, T(M, -1.5) if x % 6 == 5 else ("fire", int(1 + 1.9 * h01(x // 2, y, 3)), 1)) for y in range(f.h) for x in range(f.w)] and None), solid=False)
    # hearth plate, firebox, cornice
    b.box((4, 12, 4), (60, 16, 60), c(1.1) + bolts(y=1, pitch=6), up=c(.8), down=c(-.5))
    hot = temper(lambda x, y: math.hypot((x - 24) * .8, y - 4), 6, 26)
    b.box((8, 16, 8), (56, 48, 56), c(.7) + hot, only=SIDES)
    for x in (4, 52):
        for z in (4, 52):                                        # corner posts: the panels bolt to these
            p = c(1.1) + bolts(x=2, pitch=9, start=4) + bolts(x=5, pitch=9, start=4)
            t = p + bars(2, 1, 14, 2, 7, 2)
            b.box((x, 16, z), (x + 8, 48, z + 8), p, only=SIDES, **{SIDES[(x > 30) + 2 * (z > 30)]: t})
    b.box((4, 48, 4), (60, 51, 60), ox(.9) + bolts(y=1, pitch=6), down=fill("oxide", -1))
    for s in SIDES:
        for u in (14, 18, 44, 48):                               # ribs
            b.box(*side_of(s, u, u + 2, 16, 48, 56, 59), c(1.8) + shade(0, 0, 1, 40, .8) + temper(lambda x, y: y, 0, 12), only=SIDES)
        b.box(*side_of(s, 22, 42, 16, 47, 56, 60), c(.2), up=c(1))
        b.box(*side_of(s, 22, 42, 17, 46, 60, 62), c(1), up=fill("steel", -.2), **{s: Paint(leaf)})
        for y in (21, 37):
            b.box(*side_of(s, 21, 25, y, y + 3, 60, 63), c(1.6), only=tuple(k for k in SIDES if k != OPP[s]) + ("up",))
        b.box(*side_of(s, 40, 42, 27, 35, 62, 64), fill("steel", .2))
    # cooking plate
    dl = lambda x, y: math.hypot(x + 2.5 - LID[0], y + 2.5 - LID[1])          # noqa: E731
    dp = lambda x, y: math.hypot(x + 2.5 - PIPE[0], y + 2.5 - PIPE[1])        # noqa: E731
    top = c(.9) + bolts(y=2, pitch=8) + bolts(y=-3, pitch=8) + bolts(x=2, pitch=8, start=10) + bolts(x=-3, pitch=8, start=10) + bars(2, 47, 6, 3, 8, 2) + temper(lambda x, y: min(dl(x, y) - 19, dp(x, y) - 12), 0, 7)
    b.box((2, 51, 2), (62, 55, 62), c(1.1) + Paint(rubbed), up=top, down=c(-.6))
    annulus(b, LID, 20, 17, 55, up=c(1.3))
    b.box((LID[0] - 18, 55, LID[1] - 18), (LID[0] + 18, 56, LID[1] + 18), None, up=round_cap(Paint(lambda f: [f.set(x, y, ("fire", 3 if h01(x // 3, y // 3, 5) > .35 else 2, 1)) for y in range(f.h) for x in range(f.w)] and None), 17.5), solid=False).raw = True

    def lid(f):
        r0 = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot(x + .5 - r0, y + .5 - r0)
                sheen = .8 * math.cos(4 * math.atan2(y + .5 - r0, x + .5 - r0) + .8)
                f.set(x, y, T(M, 1.3 + sheen - (1.6 if 8 <= r < 9 else 0) + (.6 if 9 <= r < 10 or r > r0 - 1.5 else 0)))
        temper(lambda x, y: abs(math.hypot(x + .5 - r0, y + .5 - r0) - 15), 0, 6)(f)
        for y in range(f.h):                                      # the joint between the lid's two rings
            for x in range(f.w):
                r = math.hypot(x + .5 - r0, y + .5 - r0)
                if 8 <= r < 9.4 and (math.degrees(math.atan2(y + .5 - r0, x + .5 - r0)) + 45) % 90 > 14:
                    f.set(x, y, ("fire", 2 if h01(x // 3, y // 3, 6) > .4 else 1, 1))
        f.rect(int(r0) - 5, int(r0) - 1, 10, 3, T("ink"))
        f.rect(int(r0) - 5, int(r0), 10, 1, T("steel", 1))
    p = m.part("lid", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=1, rate=1, wave="tri"))
    vcyl(p, LID, 15, 56, 58, c(1.2), Paint(lid), rim=False)
    # stovepipe
    cone(b, PIPE, 13, 10.6, 55, 59, ox(.7) + bolts(y=-2, pitch=3))
    seam = c(.9) + temper(lambda x, y: 34 - y, 0, 16) + Paint(gleam) + hseam(17) + smudge(31, 0, 60, 7, -1.2) + shade(30, 0, 1, 40, -1)
    vcyl(b, PIPE, 10, 58, 92, seam)
    cone(b, PIPE, 11, 11, 78, 81, c(1.4) + bolts(y=1, pitch=3))
    b.box((PIPE[0] - 10, 91, PIPE[1] - 10), (PIPE[0] + 10, 92, PIPE[1] + 10), None, up=round_cap(Paint(lambda f: [f.set(x, y, ("fire", 1, 1) if math.hypot(x - 9.5, y - 9.5) < 8.2 else T(M, 1.4)) for y in range(20) for x in range(20)] and None), 10), solid=False).raw = True
    for x, z in ((-9, -1), (7, -1), (-1, -9), (-1, 7)):
        b.box((PIPE[0] + x, 92, PIPE[1] + z), (PIPE[0] + x + 2, 98, PIPE[1] + z + 2), fill("steel", -.8), only=SIDES)
    cone(b, PIPE, 13, .4, 97, 103, c(1.2) + bolts(y=-2, pitch=5), n=8, inside=fill(M, -1))
    b.box((PIPE[0] - 1, 101, PIPE[1] - 1), (PIPE[0] + 1, 103, PIPE[1] + 1), c(1.4), only=("up",))
    d = m.part("damper", anim=anim("spin", (15, 71, 15), (1, 0, 0), "work", scale=20))
    d.box((3, 70, 14), (28, 72, 16), fill("steel", .2))
    d.box((27, 64, 13), (29, 73, 17), ox(.8))
    for x, z in ((59, 7), (7, 59), (59, 57)):
        lug(b, x - 2, 55, z - 1, "x")
    return [m]

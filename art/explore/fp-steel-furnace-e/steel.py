"""Steel furnace, variation E: a plate-built box stove under a smith's hood. A
square firebox with vertical walls, a glazed door on every side, then a short
hipped hood, riveted and blued by the heat, up to the collar of an open throat."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, bolts, chequer, fill, h01, noise, pocket, shade, smudge, text)
from shapes import cone, lug, sheet, skid

C = (32, 32)
W0, W1, WR = 7, 51, 25                         # the firebox: vertical walls and their half width
Y0, Y1, R0, R1 = 53, 68, 24.2, 11.2            # the hood: half widths at its foot and at the throat


def half(y):
    return R0 + (R1 - R0) * (y - Y0) / (Y1 - Y0)


def turned(k, x, y, d):
    """A place on side k (south, east, north, west): x across as seen from
    outside, 32 in the middle; d out from the centre."""
    return ((x, y, 32 + d), (32 + d, y, 64 - x), (64 - x, y, 32 - d), (32 - d, y, x))[k]


SIDE = ("south", "east", "north", "west")


def put(p, k, lo, hi, paint, front=None, up=None, flank=None, **kw):
    a, b = turned(k, *lo), turned(k, *hi)
    f = {SIDE[k]: front or paint, SIDE[(k + 1) % 4]: flank or paint, SIDE[(k + 3) % 4]: flank or paint}
    return p.box(tuple(map(min, a, b)), tuple(map(max, a, b)), None, up=up or paint, **f, **kw)


def sheen(x, y, seed):
    return 2.1 * (noise(x, y * .1, seed, 11) - .5)


def hide(f):
    """The hood's plate, tempered by heat toward the throat: straw at the foot,
    then purple, blue, and grey where it is hottest."""
    for y in range(f.h):
        for x in range(f.w):
            t = 1 - y / f.h + .13 * (noise(x, y, 11, 4) - .5) + .04 * (h01(x, y, 6) - .5)
            m, d = ("steel", -.6) if t > .88 else ("blued", 1.1) if t > .66 else ("blued", .5) if t > .38 else \
                   ("purpled", .4) if t > .22 else ("strawed", -.1) if t > .1 else ("blacked", .6)
            f.set(x, y, T(m, d + sheen(x, y, 5)))


def wall(f):
    """The firebox's plate: blacked, brown with heat under the hood, with an
    angle iron bolted flat down each corner."""
    for y in range(f.h):
        for x in range(f.w):
            t = y + 5 * (noise(x, y, 9, 4) - .5)
            m, d = ("purpled", .1) if t < 3 else ("strawed", -.3) if t < 6 else ("blacked", 1.0)
            f.set(x, y, T(m, d + .8 * sheen(x, y, 7)))
    for y in range(f.h):
        for x in (*range(4), *range(f.w - 4, f.w)):
            f.set(x, y, T("blacked", 1.7 + .5 * (noise(x, y, 6, 9) - .5)))
        for x in (4, f.w - 5):
            add(f, x, y, -1.3)


def rivets(f):
    """Two lines of rivets down the hood, a lap joint between its three plates."""
    for s in (-1, 1):
        for y in range(f.h):
            x = f.w // 2 + (8 if s > 0 else -9)
            add(f, x, y, -1.3)
            add(f, x + s, y, .3 if y % 3 else 1.9)


def flames(f):
    """Fire behind a mica pane: a white bed with dark coal on it, tongues above,
    soot in the upper corners, and the grille cast into the door."""
    for y in range(f.h):
        for x in range(f.w):
            tongue = noise(x, y * .35, 3, 15)
            v = y / (f.h - 1)
            k = .4 + 3.6 * v + 2.4 * (tongue - .5)
            if v > .72 and h01(x // 3, y // 2, 8) > .68:
                k -= 2
            if min(x, f.w - 1 - x) + y < 3:
                k = 0
            f.set(x, y, ("fire", max(0, min(4, int(k))), 1))
    for x in range(4, f.w - 1, 5):
        for y in range(f.h):
            f.set(x, y, T("char", -1))
    for x in range(f.w):
        f.set(x, 0, T("char", -2))


def draught(f):
    """A stove's spin draught: a turned disc with four air slots."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x + .5 - c, y + .5 - c
            q = math.hypot(dx, dy)
            slot = 2 < q < c - 1.2 and min(abs(dx), abs(dy)) < 1
            f.set(x, y, None if q > c + .1 else T("ink", 0) if slot else T("steel", 1.4 if q < 1.5 else .7 if q > c - 1 and dy < 0 else -.4))


def coals(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = max(abs(x + .5 - c), abs(y + .5 - c)) / c
            k = 4.2 - 1.9 * r + 2.6 * (noise(x, y, 4, 8) - .5)
            f.set(x, y, ("fire", max(0, min(4, int(k))), 1))


def trimmed(f):
    """The shell's slanting borders are cut in whole texels: draw them back
    under the corner straps, whose edges are straight."""
    for y in range(f.h):
        e = R1 + (R0 - R1) * (y + .5) / f.h - 1.2
        for x in range(f.w):
            if abs(x + .5 - f.w / 2) > e:
                f.set(x, y, None)


def strap(b, k, s, w=4):
    """A flush welded strap down one border of side k: with its neighbour round
    the corner it closes the shell in one straight line."""
    p, q = (turned(k, 32 + s * (half(y) + .3), y, half(y) + .3) for y in (Y0, Y1))
    d = [j - i for i, j in zip(p, q)]
    L = math.sqrt(sum(i * i for i in d))
    u = [i / L for i in d]
    a = [i - j for i, j in zip(turned(k, 33, 0, 0), turned(k, 32, 0, 0))]     # across the side
    g = sum(i * j for i, j in zip(a, u))
    t = [i - g * j for i, j in zip(a, u)]
    l = math.sqrt(sum(i * i for i in t))
    t = [i / l for i in t]
    n = t[1] * u[2] - t[2] * u[1], t[2] * u[0] - t[0] * u[2], t[0] * u[1] - t[1] * u[0]
    sheet(b, [(p[i] + q[i]) / 2 - s * t[i] * w / 2 - n[i] * .5 for i in range(3)], t, u, w, round(L), Paint(hide))


def ring(b, r, y, h, paint, up):
    b.box((32 - r, y, 32 - r), (32 + r, y + h, 32 + r), paint, up=up, down=fill("char", -1.2))


def models():
    m = Model("steel-furnace", (2, 2), "none", res=32, contact=0, pose={"work": .4})
    b = m.part("body")
    ox = lambda d=.2: fill("oxide", d)                           # noqa: E731
    mark = pocket(7, -18, w=11, c="oxide")
    skid(b, (2, 2), (62, 62), 0, 7, "char", up=fill("char", .2) + chequer(), ns=mark, ew=mark)
    # the firebox: four upright walls
    side = Paint(wall) + bolts(x=1, pitch=7, start=4) + bolts(x=-2, pitch=7, start=4)
    b.box((32 - WR, W0, 32 - WR), (32 + WR, W1, 32 + WR), side, up=fill("char", 0))
    ring(b, WR + 1, W1 - 1, 3, ox(0) + bolts(y=1, pitch=5), ox(0))
    # the hood
    cone(b, C, R0, R1, Y0, Y1, lambda i: Paint(hide) + Paint(rivets) + Paint(trimmed) + bars(2, 22, 4, 2, 6, 2) + text("9T", 21, 12, d=.1), n=4)
    for y in range(Y0, Y1, 2):
        r = int(half(y + 2)) - 1
        b.box((32 - r, y, 32 - r), (32 + r, min(Y1, y + 2), 32 + r), None)
    for k in range(4):
        strap(b, k, -1), strap(b, k, 1)
        # the stove front: one wide glazed door on its hinges, two draughts under it, a canopy over it
        front = Paint(lambda f: [f.set(x, y, T("blacked", .9 + .8 * sheen(x, y, 23))) for y in range(f.h) for x in range(f.w)] and None)
        put(b, k, (17, 7, 24), (47, 43, 27), front, front=front + bolts(x=1, pitch=7) + bolts(x=-2, pitch=7))
        put(b, k, (15, 43, 24), (49, 46, 30), fill("blacked", .8) + bolts(y=1, pitch=5), up=fill("blacked", .5) + bolts(y=2, pitch=6), down=fill("char", -1))
        put(b, k, (21, 23, 26), (43, 39, 28), None, front=Paint(flames))
        rim = fill("steel", .3)
        for lo, hi in (((19, 39, 27), (45, 41, 30)), ((19, 21, 27), (45, 23, 30)), ((19, 23, 27), (21, 39, 30)), ((43, 23, 27), (45, 39, 30))):
            put(b, k, lo, hi, rim)
        put(b, k, (44, 27, 29), (47, 35, 31), fill("steel", 1.4))                                   # latch bar
        for y in (24, 35):
            put(b, k, (17, y, 27), (19, y + 3, 30), fill("char", .8))
        for i, x in enumerate((25, 39)):
            dr = m.part("draught-%d%d" % (k, i), anim=anim("spin", turned(k, x, 14, 28), (0, 0, 1) if k % 2 == 0 else (1, 0, 0), "work", scale=225))
            put(dr, k, (x - 5, 9, 27), (x + 5, 19, 28), None, front=Paint(draught), solid=False)
    # throat
    c0, c1 = Y1, 76
    ring(b, 13, Y1 - 1, 2, fill("char", .6) + bolts(y=0, pitch=4), fill("char", .7))
    glow = Paint(lambda f: [f.set(x, y, ("fire", 0 if y < 3 + 2 * h01(x // 2, 1, 3) else 1 if y < 6 else 2, 1)) for y in range(f.h) for x in range(f.w)] and None)
    for k in range(4):
        put(b, k, (20, c0, 8), (44, c1, 12), fill("steel", -.4) + shade(0, 0, 40, 2, -.6), **{SIDE[(k + 2) % 4]: glow})
    lip = Paint(lambda f: [f.rect(5, 5, f.w - 10, f.h - 10, T("steel", -.2)), f.rect(6, 6, f.w - 12, f.h - 12, None)] and None)
    b.box((18, c1 - 4, 18), (46, c1, 46), ox(.1) + bolts(y=1, pitch=4), solid=False, down=fill("char", -1),
          up=ox(-.1) + bolts(y=1, pitch=5) + bolts(y=-3, pitch=5) + bolts(x=1, pitch=5) + bolts(x=-2, pitch=5) + smudge(14, 14, 18, 18, -1) + lip)
    m.part("fire", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=1, rate=1, wave="tri")).box((22, 70, 22), (42, 71, 42), None, up=Paint(coals), solid=False)
    for x in (4, 58):
        for z in (4, 58):
            lug(b, x + (2 if x < 32 else -2), 7, z, "x", "char", 1.6)
    return [m]

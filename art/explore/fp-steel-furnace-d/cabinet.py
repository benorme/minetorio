"""Steel furnace, variation D: the upright box. A cabinet stove at plant size:
a plain vertical casing of blacked plate stiffened with flat bars, a glazed
fire door on every side, a flat top with the throat glowing in its red collar."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import (T, bars, bolts, chequer, fill, h01, noise, plate, pocket, shade, smudge, text)
from shapes import lug, skid

painters.METAL.update(("blacked", "blued", "purpled", "strawed"))     # paints.json: the tempered steels wear as metal

R = 24                                         # half width of the casing
Y0, YB, Y1 = 7, 43, 74                         # skid top, red joint, underside of the top plate
SIDE = ("south", "east", "north", "west")


def turned(k, x, y, d):
    """A place on side k (south, east, north, west): x across as seen from
    outside, 32 in the middle; d out from the centre."""
    return ((x, y, 32 + d), (32 + d, y, 64 - x), (64 - x, y, 32 - d), (32 - d, y, x))[k]


def put(p, k, lo, hi, paint, front=None, up=None, flank=None, **kw):
    a, b = turned(k, *lo), turned(k, *hi)
    f = {SIDE[k]: front or paint, SIDE[(k + 1) % 4]: flank or paint, SIDE[(k + 3) % 4]: flank or paint}
    return p.box(tuple(map(min, a, b)), tuple(map(max, a, b)), None, up=up or paint, **f, **kw)


def each(fn):
    return Paint(lambda f: [fn(f, x, y) for y in range(f.h) for x in range(f.w)] and None)


def sheen(m="blacked", d=.4, seed=5):
    """Rolled plate: long soft vertical bands, no grain."""
    return each(lambda f, x, y: f.set(x, y, T(m, d + 2 * (noise(x, y * .1, 5, seed) - .5))))


def tempered(f):
    """The hood plate, coloured by its own heat from the bottom up: black, a
    line of straw, purple, then blue, and grey under the top."""
    for y in range(f.h):
        for x in range(f.w):
            t = 1 - y / f.h + .16 * (noise(x, y, 9, 4) - .5) + .04 * (h01(x, y, 6) - .5)
            m, d = ("blacked", 1.2) if t > .86 else ("blued", 1.0) if t > .66 else ("blued", .5) if t > .46 else \
                   ("purpled", .4) if t > .36 else ("strawed", -.4) if t > .28 else ("blacked", .5)
            f.set(x, y, T(m, d + 2 * (noise(x, y * .1, 5, 11) - .5)))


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
    for x in (5, 11, 16):
        f.rect(x, 0, 1, f.h, T("char", -1))
    f.rect(0, 0, f.w, 1, T("char", -2))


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
            f.set(x, y, ("fire", max(0, min(4, int(4.2 - 1.9 * r + 2.6 * (noise(x, y, 4, 8) - .5)))), 1))


def square(b, r, y0, y1, paint, up=None, **kw):
    b.box((32 - r, y0, 32 - r), (32 + r, y1, 32 + r), paint, up=up or paint, **kw)


def models():
    m = Model("steel-furnace", (2, 2), "none", res=32, contact=0, pose={"work": .4})
    b = m.part("body")
    ox = lambda d=.2: fill("oxide", d)                           # noqa: E731
    under = fill("char", -1.2)
    mark = pocket(7, -18, w=11, c="oxide")
    skid(b, (2, 2), (62, 62), 0, Y0, "char", up=fill("char", .2) + chequer(), ns=mark, ew=mark)
    # the casing: one box, black below the red joint and tempered above it
    square(b, R, Y0, YB, sheen())
    square(b, R, YB, Y1, Paint(tempered) + bars(2, 20, 18, 3, 7, 2))
    square(b, R + 1, YB, YB + 4, ox(0) + bolts(y=1, pitch=5, start=3), ox(.1), down=under)
    # an angle iron closing each corner: nothing stands past it, so the edges are clean
    for x in (7, 52):
        for z in (7, 52):
            for y0, y1 in ((Y0, YB), (YB + 4, Y1)):
                b.box((x, y0, z), (x + 5, y1, z + 5), sheen("blacked", .9, 8) + bolts(x=2, pitch=7, start=3))
    for k in range(4):
        for y in (57, 66):                     # flat bars across the hood, corner to corner, as on any big steel duct
            put(b, k, (12, y, R), (52, y + 2, R + 2), sheen("blacked", 1.3, 9), front=sheen("blacked", 1.3, 9) + bolts(y=0, pitch=7, start=2), down=under)
        # the fire door: frame, pane, latch, hinges
        put(b, k, (19, 19, R), (45, 41, R + 2), sheen("blacked", 1, 21), front=sheen("blacked", 1, 21) + bolts(y=0, pitch=5) + bolts(x=0, pitch=5))
        put(b, k, (21, 23, R + 1), (43, 38, R + 3), None, front=Paint(flames))
        rim = fill("steel", .3)
        for lo, hi in (((20, 37, R), (44, 39, R + 5)), ((20, 21, R), (44, 23, R + 5)), ((20, 23, R), (22, 37, R + 5)), ((42, 23, R), (44, 37, R + 5))):
            put(b, k, lo, hi, rim)
        put(b, k, (44, 27, R + 3), (46, 34, R + 6), fill("steel", 1.4))
        for y in (23, 34):
            put(b, k, (18, y, R + 2), (20, y + 3, R + 5), fill("char", .8))
        # ash door below: spin draught, weight, hearth plate
        put(b, k, (14, 7, R), (50, 8, R + 6), fill("steel", -.7), up=fill("steel", -.3) + smudge(18, 2, 12, 4, -1))
        put(b, k, (15, 9, R), (49, 18, R + 1), sheen("blacked", .1, 23), front=sheen("blacked", .1, 23) + text("9T", 3, 2, d=.1) + plate(23, 3, 8))
        dr = m.part("draught-%d" % k, anim=anim("spin", turned(k, 32, 13, R + 2), (0, 0, 1) if k % 2 == 0 else (1, 0, 0), "work", scale=225))
        put(dr, k, (27, 8, R + 1), (37, 18, R + 2), None, front=Paint(draught), solid=False)
    # flat top, and the throat standing on it in its collar
    square(b, R + 3, Y1, Y1 + 4, fill("blacked", .8) + bolts(y=1, pitch=5, start=3), down=under,
           up=fill("blacked", .5) + bolts(y=2, pitch=6) + bolts(y=-3, pitch=6) + bolts(x=2, pitch=6) + bolts(x=-3, pitch=6) + smudge(27, 27, 26, 26, -1.2))
    c0, c1 = Y1 + 4, Y1 + 15
    glow = each(lambda f, x, y: f.set(x, y, ("fire", 0 if y < 2 + 2 * h01(x // 2, 1, 3) else 1 if y < 5 else 2, 1)))
    for k in range(4):
        put(b, k, (17, c0, 12), (47, c1, 15), fill("blued", .6) + shade(0, 0, 40, 2, .5), **{SIDE[(k + 2) % 4]: glow})
    lip = Paint(lambda f: [f.rect(5, 5, f.w - 10, f.h - 10, T("steel", -.2)), f.rect(6, 6, f.w - 12, f.h - 12, None)] and None)
    b.box((14, c1 - 5, 14), (50, c1, 50), ox(.1) + bolts(y=1, pitch=5), solid=False, down=under,
          up=ox(-.1) + bolts(y=1, pitch=5) + bolts(y=-3, pitch=5) + bolts(x=1, pitch=5) + bolts(x=-2, pitch=5) + lip)
    m.part("fire", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=1, rate=1, wave="tri")).box((20, c0 + 4, 20), (44, c0 + 5, 44), None, up=Paint(coals), solid=False)
    for x in (9, 55):
        for z in (9, 55):
            lug(b, x, Y1 + 4, z - 1, "x", "char", 1.6)
    return [m]

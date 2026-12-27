"""Steel furnace, variation F: a sectional box heating stove in blacked plate.
A wide low firebox with a glazed door on every side, a hotplate, and a narrower
square flue chamber set back on it, tempered blue toward its collared throat.
Every face is upright or flat."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, bars, bolts, chequer, fill, h01, noise, pocket, shade, smudge, text
from shapes import lug, skid

painters.METAL.update({"blacked", "blued", "purpled", "strawed"})     # paints.json; they rust and chip as metal

F, G = 26, 16                                   # half widths: firebox, upper chamber
FY, HY, UY, CY = 7, 42, 46, 73                  # heights: firebox, hotplate, chamber, collar
SIDE = ("south", "east", "north", "west")


def turned(k, x, y, d):
    """A place on side k (south, east, north, west): x across as seen from
    outside, 32 in the middle; d out from the centre."""
    return ((x, y, 32 + d), (32 + d, y, 64 - x), (64 - x, y, 32 - d), (32 - d, y, x))[k]


def put(p, k, lo, hi, paint, front=None, up=None, flank=None, **kw):
    a, b = turned(k, *lo), turned(k, *hi)
    f = {SIDE[k]: front or paint, SIDE[(k + 1) % 4]: flank or paint, SIDE[(k + 3) % 4]: flank or paint}
    return p.box(tuple(map(min, a, b)), tuple(map(max, a, b)), None, up=up or paint, **f, **kw)


def square(b, r, y, h, paint, up=None, **kw):
    return b.box((32 - r, y, 32 - r), (32 + r, y + h, 32 + r), paint, up=up or paint, **{"down": fill("char", -1.2), **kw})


def blacked(d=.35, s=23, sheen=0):
    return Paint(lambda f: [f.set(x, y, T("blacked", d + 1.8 * (noise(x, y * .15, 5, s) - .5) + sheen * max(0, 1 - abs(x - f.w * .3) / 5))) for y in range(f.h) for x in range(f.w)] and None)


def temper(top, h, seed=5):
    """Plate tempered by heat toward the throat: grey, straw, purple, blue. The
    first texel of the face is `top` above the chamber's foot, of h."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                t = (top - y) / h + .07 * (noise(x, y, 9, 4) - .5) + .03 * (h01(x, y, 6) - .5)
                m, d = ("blued", .9) if t > .8 else ("blued", .3) if t > .54 else ("purpled", .3) if t > .42 else \
                       ("strawed", -.2) if t > .32 else ("blacked", .6)
                f.set(x, y, T(m, d + 1.8 * (noise(x, y * .1, 5, seed) - .5)))
    return Paint(fn)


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
    for x in range(5, f.w - 1, 6):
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


def quadrant(f):
    """The damper's plate: open to shut, a black arc of notches."""
    fill("graphite", .8)(f)
    for i in range(f.w):
        for j in range(f.h):
            q = math.hypot(i + .5 - f.w / 2, f.h - 1 - j)
            if f.h - 4 <= q < f.h - 2.5:
                f.set(i, j, T("ink", 0) if i % 2 else T("steel", 0))


def models():
    m = Model("steel-furnace", (2, 2), "none", res=32, contact=0, pose={"work": .4})
    b = m.part("body")
    ox = lambda d=.2: fill("oxide", d)                           # noqa: E731
    mark = pocket(7, -18, w=11, c="oxide")
    skid(b, (2, 2), (62, 62), 0, 7, "char", up=fill("char", .2) + chequer(), ns=mark, ew=mark)
    # the two boxes and the hotplate between them
    square(b, F, FY, HY - FY, blacked(sheen=.9) + text("9T", 8, 26, d=-.4) + bars(2, 39, 24, 2, 7, 2), down=None)
    square(b, F + 3, HY, UY - HY, fill("blacked", .8) + bolts(y=1, pitch=6), up=blacked(.6, 31) + bolts(y=1, pitch=8) + bolts(y=-3, pitch=8) + bolts(x=1, pitch=8) + bolts(x=-2, pitch=8) + smudge(29, 29, 26, 26, -1.4))
    square(b, G, UY, CY - UY, temper(CY - UY, CY - UY), up=None, down=None)
    square(b, G + 2, UY, 3, ox(0) + bolts(y=1, pitch=5), ox(.1))
    for x in (0, 1):
        for z in (0, 1):                        # bolted corner angles, flat to the plate
            def angle(r, w, y0, y1, paint):
                lo, hi = [(32 - r if q == 0 else 32 + r - w) for q in (x, z)], [(32 - r + w if q == 0 else 32 + r) for q in (x, z)]
                b.box((lo[0], y0, lo[1]), (hi[0], y1, hi[1]), paint, up=paint)
            angle(F + 1, 6, FY, HY, blacked(.7, 7) + bolts(x=2, pitch=6, start=3))
            angle(G + 1, 5, UY + 3, CY, temper(CY - UY, CY - UY, 9) + shade(0, 0, 9, 99, .5) + bolts(x=2, pitch=6, start=3))
            lug(b, 9 if x == 0 else 55, UY, 8 if z == 0 else 54, "x", "char", 1.6)
    for k in range(4):
        # the stove front: one glazed door on its hinges, an ash lip, the draught
        put(b, k, (20, 22, F), (44, 36, F + 1), None, front=Paint(flames), solid=False)
        rim = fill("steel", .3)
        for lo, hi in (((17, 36), (47, 39)), ((17, 19), (47, 22)), ((17, 22), (20, 36)), ((44, 22), (47, 36))):
            put(b, k, (*lo, F), (*hi, F + 3), rim, down=fill("char", -1))
        put(b, k, (46, 26, F + 3), (49, 33, F + 4), fill("steel", 1.4))                              # latch bar
        for y in (22, 33):
            put(b, k, (14, y, F), (17, y + 3, F + 2), fill("char", .8))
        put(b, k, (17, 7, F), (47, 8, F + 4), fill("steel", -.7), up=fill("steel", -.3) + smudge(14, 2, 10, 4, -1))
        z = (0, 0, 1 if k == 0 else -1) if k % 2 == 0 else (2 - k, 0, 0)
        dr = m.part("draught-%d" % k, anim=anim("spin", turned(k, 32, 13, F + 2), z, "work", scale=225))
        put(dr, k, (27, 8, F + 1), (37, 18, F + 2), None, front=Paint(draught), solid=False)
        # the chamber: a hinged inspection plate, and the damper on its quadrant
        plate = temper(CY - 53, CY - UY, 13) + shade(0, 0, 99, 99, .7)
        put(b, k, (20, 52, G), (32, 68, G + 1), plate, front=plate + shade(0, 0, 14, 1, .8) + bolts(x=-2, pitch=4) + Paint(lambda f: [f.rect(7, 6, 2, 5, T("steel", 1.2)), f.rect(7, 11, 2, 1, T("ink", 0))] and None))
        for y in (54, 63):
            put(b, k, (18, y, G), (21, y + 3, G + 2), fill("char", .9))
        put(b, k, (33, 54, G), (45, 65, G + 1), fill("graphite", .8), front=Paint(quadrant))
        le = m.part("damper-%d" % k, anim=anim("spin", turned(k, 39, 56, G + 2), z, "work", scale=-40, offset=10, rate=1, wave="tri"))
        put(le, k, (38, 55, G + 1), (40, 66, G + 2), fill("steel", 1.0), solid=False)
        put(le, k, (37, 65, G + 1), (41, 68, G + 2), fill("steel", 1.6), solid=False)
    # throat
    square(b, G + 2, CY - 2, 3, fill("char", .6) + bolts(y=1, pitch=4), fill("char", .7))
    top = CY + 8
    glow = Paint(lambda f: [f.set(x, y, ("fire", 0 if y < 3 + 2 * h01(x // 2, 1, 3) else 1 if y < 6 else 2, 1)) for y in range(f.h) for x in range(f.w)] and None)
    for k in range(4):
        put(b, k, (18, CY + 1, 11), (46, top, 14), None, **{SIDE[(k + 2) % 4]: glow})
    lip = Paint(lambda f: [f.rect(6, 6, f.w - 12, f.h - 12, T("steel", -.2)), f.rect(7, 7, f.w - 14, f.h - 14, None)] and None)
    square(b, G + 2, CY + 1, 7, ox(.1) + bolts(y=1, pitch=4), solid=False,
           down=None, up=ox(-.1) + bolts(y=2, pitch=5) + bolts(y=-4, pitch=5) + bolts(x=2, pitch=5) + bolts(x=-3, pitch=5) + smudge(19, 19, 22, 22, -1) + lip)
    m.part("fire", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=1, rate=1, wave="tri")).box((21, CY + 2, 21), (43, CY + 3, 43), None, up=Paint(coals), solid=False)
    return [m]

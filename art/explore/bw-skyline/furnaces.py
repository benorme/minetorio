"""Furnaces: one round hot body in three eras, fired and tapped on all four
sides. Bottle kiln, one brick neck; cupola, one capped steel stack; submerged-arc
smelter, three electrode columns through a coned roof."""
from kit import Model, anim
from kit.paint import Paint
from painters import (NOTHING,  T, add, bars, bolts, box, brick, chequer, door, fill, h01, hseam, light, louvre, masonry, noise, plate, ribs, run,
                      shade, slots, smudge, vseam)
from shapes import SIDE4, beam, bolt_heads, lamp, out, ring, round_cap, slab, strut, turned, vcyl


def fire(hot=0):
    """Coals below, flame above, darker at the edges."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                u = abs(x + .5 - f.w / 2) / (f.w / 2)
                k = 1.5 + hot + 2.6 * (y / f.h) - 1.5 * u + 2.0 * (noise(x, y, 4, 5) - .5)
                f.set(x, y, ("fire", max(0, min(4, int(k))), 1))
    return Paint(fn)


def eye(r, hot=0):
    """Looking down a hot throat: black rim, red wall, bright heart."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                d = ((x + .5 - c) ** 2 + (y + .5 - c) ** 2) ** .5 / r
                k = 3.6 + hot - 4 * d + 1.2 * (h01(x, y, 6) - .5)
                f.set(x, y, ("fire", min(4, int(k)), 1) if k > 0 else T("oil", -1))
    return Paint(fn)


def around(n, w, y, h, m, tone, every=1, at0=0, bw=2):
    """Small lit spy holes, one on every so many gores."""
    def fn(f):
        W = f.w // n
        for i in range(at0, n, every):
            x = i * W + (W - bw) // 2
            f.rect(x - 1, y - 1, bw + 2, h + 2, T("iron", -1))
            f.rect(x, y, bw, h, (m, tone, 1))
    return Paint(fn)


def mouths(b, c, r, w, y0, y1, r1, frame, lintel, hot=0, sill=None, only=SIDE4):
    """A fire mouth on every side: jambs, a lintel and a sill standing out from
    the round, and the fire set back between them."""
    for d in only:
        h = w // 2
        for a in ((-h - 4, -h), (h, h + 4)):
            b.box(*out(c, d, *a, y0, y1 + 4, r - 4, r1), frame, down=None)
        b.box(*out(c, d, -h, h, y1, y1 + 4, r - 4, r1), lintel, down=light(0, 0, 99, 99, "fire", 1))
        b.box(*out(c, d, -h, h, y0, y0 + 2, r - 4, r1 + 1), sill or fill("iron", .2), up=light(0, 0, 99, 99, "fire", 1) + shade(0, 0, 1, 1, 0))
        b.box(*out(c, d, -h, h, y0 + 2, y1, r - 5, max(r + 1, r1 - 4)), None, **{d: fire(hot)}, solid=False)


def kiln():
    m = Model("stone-furnace", (2, 2), "none", res=32, contact=0)
    b = m.part("body")
    C = (32, 32)
    b.box((2, 0, 2), (62, 4, 62), masonry(bh=9, seed=3), up=fill("stone", -.2) + smudge(32, 32, 34, 34, -1.0))
    # stone hearth, then the brick bottle over it
    vcyl(b, C, 25, 4, 26, masonry(bw=15, bh=8), None)
    ring(b, C, 26, 20, 27, fill("stone", .3), 16)
    mouths(b, C, 25, 12, 4, 19, 29, masonry(bw=16, bh=8, seed=2), masonry(bw=9, bh=5, seed=5), 0)
    skin = (brick() + shade(0, 0, 999, 200, .35) + Paint(lambda f: [add(f, x, y, -2.1 * max(0, 1 - y / 30) + .3 * (noise(x, y, 9, 2, 0) - .5)) for y in range(f.h) for x in range(f.w)] and None)
            + sum_(box(0, y, 400, 3, "iron", .6) + bolts(y=y + 1, pitch=6, d=1.4) for y in (28, 48, 69)) + around(16, 0, 60, 4, "fire", 2, 2, 1) + bars(1, 100, 53, 3, 8))
    turned(b, (32, 26, 32), [(24, 0), (25, 12), (23, 24), (17, 40), (11, 54), (9, 66), (9, 76)], skin)
    turned(b, (32, 99, 32), [(9, 0), (11, 3), (11, 7), (7, 7), (7, 1)], fill("iron", .2) + bolts(y=5, pitch=4), 16)
    b.box((24, 100, 24), (40, 101, 40), None, up=round_cap(eye(8), 8), solid=False)
    # coal heaps in two of the corners
    for x, z in ((4, 4), (50, 50)):
        b.box((x, 4, z), (x + 10, 9, z + 10), fill("timber", .3) + hseam(2), up=fill("oil", .6) + Paint(lambda f: [add(f, i, j, 3 * h01(i, j, 3)) for j in range(f.h) for i in range(f.w)] and None))
    return m


def sum_(ps):
    ps = list(ps)
    o = ps[0]
    for p in ps[1:]:
        o = o + p
    return o


def cupola():
    m = Model("steel-furnace", (2, 2), "none", res=32, contact=0)
    b = m.part("body")
    C = (32, 32)
    slab(b, 2, 2, 62, 62)
    vcyl(b, C, 20, 4, 26, fill("iron", .1) + bolts(y=2, pitch=6) + brick_band(8, 12), None)
    mouths(b, C, 20, 10, 4, 18, 28, fill("char", .4) + bolts(x=1, pitch=5), fill("char", .6) + bolts(y=1, pitch=4), .6)
    # bustle: the wind box that feeds the tuyeres, the widest thing on it
    ox = fill("oxide", .1)
    turned(b, (32, 24, 32), [(20, 0), (27, 2), (27, 13), (20, 17)], ox + bolts(y=8, pitch=6) + bolts(y=18, pitch=6) + around(16, 0, 13, 3, "fire", 3) + run(60, 10, 9) + run(130, 10, 9), 16)
    # shaft: straight, then drawn in to the throat like the kiln before it
    sk = (ox + hseam(24, 44) + bolts(y=22, pitch=5) + bolts(y=46, pitch=5) + smudge(80, 0, 130, 16, -2) + run(30, 26, 16) + run(83, 26, 20) + run(104, 46, 14) + bars(2, 92, 48, 3, 9))
    turned(b, (32, 40, 32), [(20, 0), (19, 24), (12, 42), (10, 47), (10, 60)], sk, 16)
    turned(b, (32, 99, 32), [(10, 0), (13, 2), (13, 6), (8, 6), (8, 1)], fill("iron", .3) + bolts(y=8, pitch=4), 16)
    b.box((23, 101, 23), (41, 102, 41), None, up=round_cap(eye(9, .3), 9), solid=False)
    # downcomer: hot gas out of the throat into a dust catcher in the corner
    g = fill("char", .5)
    beam(b, (34, 94, 30), (51, 82, 13), 7, g + hseam(4))
    vcyl(b, (52, 12), 5, 44, 84, g + hseam(9, 27) + run(12, 3, 20), g, n=8)
    vcyl(b, (52, 12), 7, 14, 44, ox + hseam(5) + bolts(y=3, pitch=4) + run(20, 6, 16), fill("char", .4) + bolts(y=2, pitch=3), n=8, down=("char", -1))
    for x, z in ((47, 7), (55, 7), (47, 15), (55, 15)):
        b.box((x, 4, z), (x + 2, 14, z + 2), fill("char", 0))
    return m


def brick_band(y, h):
    def fn(f):
        q = brick()
        from kit.paint import Face
        g = Face(f.w, h, pal=f.pal)
        q(g)
        for j in range(h):
            f.px[y + j] = list(g.px[j])
    return Paint(fn)


E3 = [(48, 33), (35, 56), (61, 56)]


def smelter():
    m = Model("electric-furnace", (3, 3), "none", res=32, contact=0)
    b = m.part("body")
    C = (48, 48)
    slab(b, 1, 1, 95, 95, 5)
    ox = fill("oxide", .1)
    # hearth on its cooled base, tapped on all four sides
    vcyl(b, C, 40, 5, 11, fill("char", .1) + slots((0,) * 7 + (-1.4,), "v"), fill("char", -.4))
    sh = (ox + ribs(17, 2, .7, start=8) + hseam(8) + box(0, 30, 300, 4, "char", .3) + bolts(y=31, pitch=8, d=1.4) + bolts(y=1, pitch=8) + bars(3, 147, 8, 3, 10)
          + sum_(run(x, 5, 18, w=1 + x % 2) for x in (20, 70, 97, 131, 166, 200, 233)))
    turned(b, (48, 11, 48), [(37, 0), (38, 37), (34, 37)], sh, 16)
    mouths(b, C, 37, 14, 5, 20, 45, fill("iron", .3) + bolts(x=1, pitch=5), fill("iron", .5) + bolts(y=1, pitch=4), .8)
    # a gap of light under the roof, then the coned roof
    vcyl(b, C, 35, 48, 51, Paint(lambda f: [f.set(x, y, ("fire", 2 + (h01(x // 3, 1, 5) > .5), 1)) for y in range(f.h) for x in range(f.w)] and None), None)
    turned(b, (48, 51, 48), [(38, 0), (39, 5), (22, 21)], fill("oxide", .2) + ribs(16, 2, .8, start=7) + box(0, -5, 400, 5, "char", .5) + bolts(y=-3, pitch=6) + shade(0, 0, 400, 7, -1.0), 16)
    b.box((9, 51, 9), (87, 52, 87), None, down=round_cap(light(0, 0, 99, 99, "fire", 1), 38), solid=False)
    ring(b, C, 24, 0, 74, Paint(roof), 16)
    turned(b, (48, 70, 48), [(24, 0), (24, 4)], fill("char", .5) + bolts(y=1, pitch=5), 16)
    # transformer and module cabinets fill the four corners, one of a kind
    for i, (x, z) in enumerate(((3, 3), (77, 3), (3, 77), (77, 77))):
        k = fill("char", .3)
        s = k + door(1, 3, 14, 27, vent=9) + light(3, 1, 2, 1, "go", 0)
        b.box((x, 5, z), (x + 16, 38, z + 16), k, south=s if z > 40 else k + louvre(3, 6, 10, 15), north=s if z < 40 else k, east=s if x > 40 else k, west=s if x < 40 else k,
              up=fill("oxide", .1) + box(4, 4, 8, 8, "char", .3) + louvre(5, 5, 6, 6))
        cx, cz = x + 8, z + 8
        b.box((cx - 2, 38, cz - 2), (cx + 2, 45, cz + 2), fill("porcelain", .3) + slots((.6, -1)), up=fill("copper", .4))
    for i, (x, z) in enumerate(E3):
        vcyl(b, (x, z), 7, 74, 80, fill("char", .6) + bolts(y=2, pitch=3), fill("char", .3), n=8)
        e = m.part("electrode%d" % i, anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=(5, -5, 6)[i], rate=(1, 2, 1.5)[i], wave="tri"))
        # mantled column: a copper contact clamp, a casing, bare graphite above
        vcyl(e, (x, z), 5, 78, 128, fill("graphite", 1.3) + shade(0, 0, 50, 2, .8) + hseam(14, 30), fill("graphite", 1.8) + box(3, 3, 4, 4, "steel", -.6), n=8)
        vcyl(e, (x, z), 7, 92, 104, fill("oxide", .3) + box(0, 4, 60, 4, "copper", .8) + bolts(y=1, pitch=3), fill("copper", .5) + bolts(y=2, pitch=4), n=8, down=("char", -1))
    return m


def roof(f):
    """Refractory heart of the roof, heated round the three electrodes."""
    brick()(f)
    for y in range(f.h):
        for x in range(f.w):
            d = min(((x + 24 - a + .5) ** 2 + (y + 24 - b + .5) ** 2) ** .5 for a, b in E3)
            k = 10.5 - d + 2.5 * (h01(x, y, 4) - .5)
            if k > 0:
                f.set(x, y, ("fire", min(3, int(k * .8)), 1))
            else:
                add(f, x, y, -.6)


def models():
    return [kiln(), cupola(), smelter()]

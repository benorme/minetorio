"""Furnaces: one idea in three eras. A round pot, open at the top, in an oxide
collar on a black base, with a mouth on each of its four sides.
Stone: a bottle kiln. Steel: a cupola. Electric: a submerged-arc smelter."""
import math
from kit import Model, anim
from kit.paint import Paint, at, emit
from painters import (NOTHING, T, add, bars, bolts, box, brick, chequer, coat, fill, h01, hazard, hseam, light, louvre, masonry, noise, pool, ribs, run,
                      shade, slots, smudge, vseam, worn)
from shapes import beam, cone, lamp, ring, ring_cap, slab, vcyl


def melt(hot=0.0, seed=0, r=None):
    """Glowing charge: crusted plates with the bright metal showing between."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                a = min(1, abs(noise(x, y, 6, 20 + seed) - .5) * 3.2)
                q = math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) / (f.w / 2)
                k = 3.1 - 3.6 * a - 1.0 * q + hot + .5 * h01(x, y, 6)
                f.set(x, y, ("fire", max(0, min(4, int(k + .6))), 1))
    return Paint(fn)


def mouth(w, h, m="iron", d=.2):
    """A cast frame with an arched opening: white-hot low down, dark at the lintel."""
    def fn(f):
        fill(m, d)(f)
        bolts(y=1, pitch=4)(f)
        x0, y0 = (f.w - w) // 2, f.h - h - 1
        for j in range(h):
            for i in range(w):
                cut = (2, 1)[j] if j < 2 else 0
                if cut <= i < w - cut:
                    e = min(i, w - 1 - i) / (w / 2)
                    k = .6 + 3.0 * j / h + 1.0 * e - .8 * (h01(i // 2, j // 2, 4) > .7)
                    f.set(x0 + i, y0 + j, ("fire", max(0, min(4, int(k))), 1))
    return Paint(fn)


def four(b, c, r, w, y0, y1, out, paint, side, up=None):
    """The same box on each of the four sides, `out` px proud of radius r."""
    cx, cz = c
    q = w // 2
    kw = dict(up=up) if up else {}
    b.box((cx - q, y0, cz + r - 4), (cx + q, y1, cz + r + out), side, south=paint, only=("south", "east", "west", "up"), **kw)
    b.box((cx - q, y0, cz - r - out), (cx + q, y1, cz - r + 4), side, north=paint, only=("north", "east", "west", "up"), **kw)
    b.box((cx + r - 4, y0, cz - q), (cx + r + out, y1, cz + q), side, east=paint, only=("south", "east", "north", "up"), **kw)
    b.box((cx - r - out, y0, cz - q), (cx - r + 4, y1, cz + q), side, west=paint, only=("south", "west", "north", "up"), **kw)


def shine(d=0):
    """Firelight on the ground plate in front of each mouth."""
    return Paint(lambda f: [pool(x, y, 9, 1.0)(f) for x, y in ((f.w / 2, 1), (f.w / 2, f.h - 1), (1, f.h / 2), (f.w - 1, f.h / 2))] and None)


def stone():
    m = Model("stone-furnace", (2, 2), "none", res=32, contact=0)
    b = m.part("body")
    C = (32, 32)
    b.box((1, 0, 1), (63, 3, 63), fill("stone", -.4), up=masonry("stone", 16, 16) + smudge(31, 31, 34, 34, -1.2) + shine())
    vcyl(b, C, 27, 3, 24, masonry("stone", 14, 7) + smudge(108, 0, 300, 10, -1.2), n=8)
    ring(b, C, 29, 20, 22, 25, fill("iron", .5) + bolts(y=1, pitch=5), fill("iron", .4) + bolts(y=3, pitch=6), n=8)
    four(b, C, 27, 18, 3, 22, 3, mouth(12, 13), fill("iron", 0), fill("iron", .4))
    # the bottle: sooted brick between iron hoops, raddled red on the shoulder

    def bottle(f):
        for y in range(f.h):
            for x in range(f.w):
                r = (noise(x, y, 6, 3) - .5) * 9 + (noise(x, y, 3, 4) - .5) * 5
                c = h01((x + 3 * (y // 3 % 2)) // 6, y // 3, 12)
                j = y % 3 == 2 or (x + 3 * (y // 3 % 2)) % 6 == 5
                top = 3 < y + r * .5 < 27
                k = (1.0 if top else -.2) * (c - .5) - (1.0 if j else 0)
                f.set(x, y, T("oxide", .45 + k) if top else T("brick", -.7 + k))
        for y in (1, 29):
            f.rect(0, y, f.w, 3, T("iron", .3)), f.rect(0, y, f.w, 1, T("iron", 1.3)), f.rect(0, y + 3, f.w, 1, T("oil", 0))
            for x in range(4, f.w, 12):
                f.rect(x, y, 2, 3, T("steel", -.8))
    cone(b, C, 27, 14, 24, 62, Paint(bottle), 16, glow=((6, 24, .95),))
    b.box((16, 61, 16), (48, 62, 48), None, up=ring_cap(fill("iron", -.2), 14, 10), solid=False)
    cone(b, C, 13, 11, 60, 74, fill("brick", -1.0) + hseam(5, 10) + smudge(40, 0, 200, 12, -1.6), 8)
    ring(b, C, 15, 9, 74, 78, fill("iron", .4) + bolts(y=1, pitch=4), fill("iron", .3) + bolts(y=2, pitch=5) + pool(15, 15, 17, 1.2), inner=light(0, 0, 40, 9, "fire", 1), down=fill("iron", -1))
    b.box((22, 74, 22), (42, 75, 42), None, up=ring_cap(melt(1.2), 10, 0, 16), solid=False)
    return m


def steel():
    m = Model("steel-furnace", (2, 2), "none", res=32, contact=0)
    b = m.part("body")
    C = (32, 32)
    b.box((1, 0, 1), (63, 4, 63), fill("concrete", -.6), up=fill("concrete", -.4) + smudge(31, 31, 34, 34, -1.2, "oil") + shine())
    vcyl(b, C, 25, 4, 34, fill("char", .2) + vseam(20, 60, 100, 140) + bolts(y=2, pitch=5) + bolts(y=26, pitch=5))
    four(b, C, 25, 16, 4, 20, 5, mouth(10, 11, "char", .3), fill("char", .1), fill("char", .4))
    # wind box: the hot-blast main round the shell, a peep sight at every tuyere
    ring(b, C, 30, 22, 23, 31, fill("galv", -.6) + hseam(1) + slots((0,) * 11 + (-1.2,), "v"), fill("galv", -.2) + slots((0,) * 7 + (-.6,), "v"), down=fill("char", -1.2))
    vcyl(b, (55, 55), 5, 4, 44, fill("galv", -.7) + hseam(10, 26), fill("galv", -.3), n=8, rim=False)
    sh = coat("oxide", .72, .4, seed=1, ragged=10) + vseam(18, 54, 90, 126) + bolts(y=2, pitch=5) + hseam(18) + bolts(y=20, pitch=5) + run(70, 8, 16) + run(16, 10, 14)
    cone(b, C, 24, 20, 34, 64, sh, 16, glow=((0, 14, .7),))
    cone(b, C, 20, 27, 64, 73, fill("char", .3) + bolts(y=6, pitch=5), 16, core=False)
    ring(b, C, 27, 18, 72, 76, fill("oxide", .5) + bolts(y=1, pitch=4), worn("oxide", .6) + bolts(y=2, pitch=5) + bars(2, 24, 49, 2, 4) + pool(27, 27, 28, 1.0), inner=light(0, 0, 40, 9, "fire", 1))
    b.box((13, 71, 13), (51, 72, 51), None, up=ring_cap(melt(-.5, 3), 19, 0, 16), solid=False)
    return m


E3 = [(48 + 13 * math.sin(math.radians(a)), 48 + 13 * math.cos(math.radians(a)), a) for a in (180, 300, 60)]


def electric():
    m = Model("electric-furnace", (3, 3), "none", res=32, contact=0)
    b = m.part("body")
    C = (48, 48)
    b.box((1, 0, 1), (95, 4, 95), fill("concrete", -.7) + bolts(y=1, pitch=8), up=fill("char", -.2) + chequer() + hseam(31, 62) + vseam(31, 62) + smudge(47, 47, 50, 50, -.8, "oil") + shine())
    # pot: a black riveted shell on a finned foot
    vcyl(b, C, 40, 4, 12, fill("iron", -.2) + slots((.7, .2, -1.8, -1.8), "v"))
    sh = coat("oxide", 0, .4, band=(3, 9), ragged=5, seed=2) + vseam(32, 96, 160, 224) + bolts(y=1, pitch=6) + bolts(y=14, pitch=6) + ribs(16, 2, .6, start=7) + run(100, 13, 10) + run(180, 13, 9) + run(20, 13, 11)
    vcyl(b, C, 40, 12, 37, sh)
    b.box((8, 36, 8), (88, 37, 88), None, up=ring_cap(fill("char", .2), 40, 30), solid=False)
    # fume collar: the oxide ring the family is known by
    col = Paint(lambda f: worn("oxide", .7, k=.82, seed=4)(f)) + vseam(*range(8, 260, 18)) + bolts(y=2, pitch=6) + smudge(135, 0, 400, 7, -1.5) + run(60, 4, 12) + run(200, 4, 12)
    cone(b, C, 40.5, 28, 36, 52, col, 16, core=False, glow=((0, 16, .9),))
    ring(b, C, 30, 25, 50, 55, fill("char", .5) + bolts(y=2, pitch=5), fill("char", .6) + bolts(y=2, pitch=6) + pool(30, 30, 31, 1.0), inner=light(0, 0, 90, 9, "fire", 1))
    b.box((22, 46, 22), (74, 47, 74), None, up=ring_cap(melt(-.1, 1), 26, 0), solid=False)
    four(b, C, 40, 22, 4, 26, 6, mouth(12, 13, "char", .4) + hazard(0, 0, 22, 3), fill("char", .1), fill("char", .5) + chequer())
    # module bays in the four corners, clear of every side
    for i, (x, z) in enumerate(((3, 3), (77, 3), (77, 77), (3, 77))):
        s = fill("graphite", 1) + louvre(3, 9, 10, 9) + light(3, 3, 4, 2, "cold", 5) + box(9, 3, 4, 2, "graphite", 2.4)
        b.box((x, 4, z), (x + 16, 28, z + 16), s, up=fill("graphite", 1.4) + box(3, 3, 10, 10, "graphite", -.6) + light(5, 5, 6, 1, "cold", 4) + light(5, 7, 6, 1, "cold", 4) + light(5, 9, 6, 1, "cold", 4))
    # three electrodes, each held by a clamp on its own short mast on the collar
    for i, (x, z, a) in enumerate(E3):
        s, c = math.sin(math.radians(a)), math.cos(math.radians(a))
        q = lambda r, y: (48 + r * s, y, 48 + r * c)             # noqa: E731
        beam(b, q(33, 38), q(33, 82), 7, fill("char", .5) + bolts(x=1, pitch=6))
        beam(b, q(35, 74), q(16, 74), 6, fill("copper", .3) + shade(0, 0, 1, 40, .8) + vseam(3))
        lay_cap(b, q(33, 82))
        e = m.part("electrode%d" % i, anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=(5, -5, 6)[i], rate=(1, 2, 1.5)[i], wave="tri"))
        x, z = round(x), round(z)
        vcyl(e, (x, z), 6 if False else 5, 46, 92, fill("graphite", 1.6) + hseam(16, 31) + Paint(lambda f: [f.set(i_, j, ("fire", min(3, (j - f.h + 11) // 3), 1)) for j in range(f.h - 11, f.h) for i_ in range(f.w) if h01(i_, j, 2) > (.55 if j < f.h - 8 else 0)] and None), fill("graphite", 2.4), n=8, rim=False)
        vcyl(e, (x, z), 7, 70, 79, fill("char", .8) + bolts(y=2, pitch=4) + bolts(y=6, pitch=4), fill("copper", .6), n=8, rim=False)
    return m


def lay_cap(b, at_):
    x, y, z = (round(v) for v in at_)
    b.box((x - 4, y - 1, z - 4), (x + 4, y + 2, z + 4), fill("char", .8), up=fill("oxide", .7))


def models():
    return [stone(), steel(), electric()]

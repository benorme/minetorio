"""Electric furnace: a three-electrode arc furnace. Round oxide shell on a
tilting cradle, graphite through a glowing roof, a transformer vault behind."""
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, bolts, box, brick, chequer, door, fill, h01, hazard, hseam, light, louvre, noise, plate, porcelain,
                      recess, ribs, run, shade, slots, smudge, text, vseam)
from shapes import bolt_heads, handrail, hcyl, lamp, ladder_at, pipe, slab, strut, vcyl

C = (42, 56)


def roof(f):
    """Refractory heart of the roof, heated round the three electrodes."""
    brick()(f)
    for y in range(f.h):
        for x in range(f.w):
            d = min(((x + .5 - a) ** 2 + (y + .5 - b) ** 2) ** .5 for a, b in SPOTS)
            k = 6.2 - d + 2.5 * (h01(x, y, 4) - .5)
            if k > 0:
                f.set(x, y, ("fire", min(3, int(k * .9)), 1))
            else:
                add(f, x, y, -.6)


SPOTS = [(15, 8), (8, 20), (22, 20)]


def furnace():
    m = Model("electric-furnace", (3, 3), "none", res=32, contact=0)
    b = m.part("body")
    slab(b, 2, 2, 94, 94)
    # cradle
    b.box((10, 4, 30), (74, 14, 82), fill("char", -.1) + ribs(12, 2, .7, start=5) + hseam(1), up=fill("char", .1) + chequer())
    b.box((8, 14, 36), (14, 26, 76), fill("char", .2) + bolts(y=2, pitch=6)), b.box((70, 14, 36), (76, 26, 76), fill("char", .2) + bolts(y=2, pitch=6))
    # shell: unrolled width 192, south at the middle (96)
    sh = (fill("oxide", .1) + vseam(24, 72, 120, 168) + bolts(y=2, pitch=6) + bolts(y=26, pitch=6) + ribs(24, 2, .6, start=11)
          + box(0, 9, 192, 4, "char", .1) + bolts(y=10, pitch=8, d=1.4) + bars(3, 62, 15, 3, 9) + smudge(96, 26, 18, 20, -2.4) + run(128, 13, 14) + run(147, 13, 16, w=2) + run(76, 13, 9) + run(29, 13, 14))
    vcyl(b, C, 30, 14, 44, sh, fill("char", 0))
    vcyl(b, C, 27, 44, 48, fill("oxide", .3) + bolts(y=1, pitch=5), fill("oxide", .2) + ribs(9, 1, .6) + smudge(27, 27, 22, 22, -1.6))
    vcyl(b, C, 15, 48, 50, fill("char", .4), Paint(roof))
    # slag door and tap spout
    b.box((34, 22, 84), (50, 36, 88), fill("iron", .1) + bolts(y=1, pitch=4), south=fill("iron", .1) + bolts(y=1, pitch=4) + light(4, 5, 8, 7, "fire", 2) + light(5, 8, 6, 3, "fire", 3) + shade(0, 0, 16, 2, -1))
    b.box((36, 18, 84), (48, 22, 93), fill("iron", 0), up=fill("iron", -.4) + light(4, 0, 4, 9, "fire", 2) + light(5, 0, 2, 9, "fire", 3), south=fill("iron", .1) + light(4, 0, 4, 2, "fire", 2))
    b.box((33, 4, 83), (51, 13, 94), fill("iron", .2) + hseam(2) + ribs(6, 1, .6), up=fill("oil", 0) + light(4, 3, 10, 5, "fire", 0) + light(6, 4, 6, 3, "fire", 1))    # ladle pit
    b.box((10, 4, 83), (31, 5, 93), None, up=hazard(0, 0, 21, 10), only=("up", "south", "west"), south=fill("char"), west=fill("char"))
    # electrode mast and arms
    for x in (26, 52):
        b.box((x, 4, 10), (x + 8, 86, 20), fill("oxide", 0) + bolts(x=1, pitch=8) + bolts(x=-2, pitch=8) + shade(3, 4, 2, 70, -1.1), south=fill("oxide", 0) + bolts(x=1, pitch=8) + shade(3, 4, 2, 70, -1.1) + run(5, 10, 26))
    b.box((22, 80, 8), (64, 92, 22), fill("oxide", .1) + hseam(3) + bolts(y=8, pitch=7), up=fill("oxide", .2) + bars(3, 4, -4, 3, 7), south=fill("oxide", .1) + hseam(3) + text("21", 17, 5))
    # vault
    v = fill("oxide", -.1) + hseam(3)
    b.box((68, 4, 6), (92, 54, 34), v, south=v + door(3, 8, 18, 34, vent=10) + box(9, 24, 5, 5, "safety", 1) + box(11, 25, 1, 3, "ink"), east=v + vseam(14) + louvre(3, 8, 9, 27) + louvre(17, 8, 9, 27) + run(14, 6, 20),
          up=fill("oxide", .1) + bolts(y=2, pitch=6))
    b.box((67, 4, 5), (93, 9, 35), fill("char", -.2)), b.box((67, 53, 5), (93, 56, 35), fill("char", .3), up=fill("oxide", .2) + bolts(y=2, pitch=6) + run(12, 14, 8))
    for z in (11, 19, 27):
        b.box((78, 56, z - 2), (82, 66, z + 2), porcelain(), up=fill("copper", 0))
        strut(b, "z", (z - 1, z + 1), (64, 79), (84, 63), fill("rubber", .8), 2)
    # fume elbow
    vcyl(b, (20, 26), 7, 4, 58, fill("galv", -.8) + hseam(12, 26, 40) + smudge(20, 0, 60, 40, -1.4) + run(17, 14, 20), n=8)
    hcyl(b, "z", (58, 20), 7, 24, 44, lambda a: ("galv", -1.6 if a % 9 == 0 else -.8), (fill("galv", -.8), fill("galv", -1)), n=8)
    vcyl(b, (20, 40), 5, 44, 58, fill("galv", -1.2) + smudge(16, 14, 40, 9, -1), n=8)
    # platform on the west and its ladder
    handrail(b, (3, 4, 40), (4, 21, 90))
    ladder_at(b, (62, 6, 21), (68, 90, 22))
    lamp(b, (40, 77, 20), (48, 80, 23))
    for i, (x, z) in enumerate(SPOTS):
        x, z = C[0] - 15 + x, C[1] - 15 + z
        e = m.part("electrode%d" % i, anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=(5, -6, 7)[i], rate=(1, 2, 1.5)[i], wave="tri"))
        vcyl(e, (x, z), 3, 45, 90, fill("graphite", .9) + hseam(14, 29) + Paint(lambda f: [f.set(a, j, ("fire", (0, 0, 1, 1, 2, 2, 3, 3)[j - f.h + 8], 1)) for j in range(f.h - 8, f.h) for a in range(f.w) if h01(a, j, 2) > (.5 if j < f.h - 6 else 0)] and None), fill("graphite", 1.2), n=8)
        e.box((x - 5, 72, z - 5), (x + 5, 78, z + 5), fill("char", .5) + bolts(y=2, pitch=3))
        e.box((x - 2, 73, 21), (x + 2, 77, z - 5), fill("char", .1), up=fill("copper", .2), east=fill("copper", -.6) + shade(0, 2, 60, 2, -1))
    return m


def models():
    return [furnace()]

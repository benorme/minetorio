"""Lab: a sealed analytical pavilion. White shell floating on graphite, a
glazed bench hall you can see into, and an instrument drum through the roof."""
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, box, brushed, door, fill, h01, hseam, light, louvre, shade, slots, text, vseam)
from shapes import hcyl, lamp, pipe, slope, vcyl


def hall(seed):
    """The lit room behind the glass: ceiling light, back wall, racks, benches, screens, a microscope."""
    def fn(f):
        def lit(x, y, w, h, k):
            f.rect(x, y, w, h, ("cold", k, 1))

        def dark(x, y, w, h, k=1):
            f.rect(x, y, w, h, ("graphite", k))
        W, H = f.w, f.h
        for y in range(H):
            for x in range(W):
                k = 3.5 - 2.6 * y / H
                f.set(x, y, ("cold", max(0, min(4, int(k + (.5 if h01(x // 2, y // 2, seed) > .75 else 0)))), 1))
        x = 0
        i = seed
        while x < W:                                            # one bay between mullions
            c = i % 4
            if c == 0:                                          # rack of analysers
                dark(x + 3, 7, 10, H - 7)
                for r in range(4):
                    lit(x + 4, 9 + 6 * r, 5, 1, 5), lit(x + 11, 9 + 6 * r, 1, 1, 6), lit(x + 4, 11 + 6 * r, 3, 1, 3)
            elif c == 1:                                        # bench, two screens
                lit(x + 3, 12, 6, 5, 5), lit(x + 4, 13, 4, 1, 6), lit(x + 10, 13, 4, 4, 4)
                dark(x + 5, 17, 2, 3), dark(x + 11, 17, 1, 3)
                dark(x + 1, 20, 15, 2, 3), dark(x + 2, 22, 2, H - 22), dark(x + 12, 22, 3, H - 22)
            elif c == 2:                                        # an electron column over its stage
                f.rect(x + 6, 5, 6, 9, ("white", 2)), f.rect(x + 7, 14, 4, 5, ("stainless", 2)), dark(x + 8, 19, 2, 2, 3)
                f.rect(x + 3, 24, 12, H - 24, ("white", 1)), f.rect(x + 3, 23, 12, 1, ("white", 3)), lit(x + 6, 21, 6, 2, 6), lit(x + 5, 27, 4, 2, 5)
            else:                                               # shelves of samples
                for r in range(3):
                    dark(x + 2, 13 + 7 * r, 13, 1, 3)
                    for q in range(6):
                        if h01(q, r, i) > .25:
                            lit(x + 3 + 2 * q, 10 + 7 * r, 1, 3, 5 if h01(q, r, i + 9) > .5 else 4)
            x += 17
            i += 1
        lit(0, 1, W, 2, 6), dark(0, 0, W, 1, 0)
        for y in range(H):                                      # raking reflections
            for x in range(W):
                if (x + y) % 47 in (6, 7, 8, 9, 12):
                    t = f.get(x, y)
                    if t[0] == "cold":
                        f.set(x, y, ("cold", min(6, t[1] + 1), 1))
        for x in range(0, W, 17):
            f.rect(x, 0, 1, H, T("stainless", -.5))
        f.rect(0, H - 1, W, 1, T("graphite", 0))
    return Paint(fn)


def ring(tone):
    return Paint(lambda f: f.rect(0, 0, f.w, f.h, ("cold", tone, 1)))


def lens(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = ((x + .5 - c) ** 2 + (y + .5 - c) ** 2) ** .5 / c
            f.set(x, y, ("glass", 1 + (x + y < c * 1.3) + (.5 < r < .6)))


def lab():
    m = Model("lab", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    w = fill("white", 0)
    b.box((3, 0, 3), (93, 4, 93), fill("graphite", 1) + shade(0, -1, 90, 1, -1))
    b.box((9, 4, 9), (87, 9, 87), fill("graphite", 0), south=fill("graphite", 0) + light(2, 3, 74, 1, "cold", 5), east=fill("graphite", 0) + light(2, 3, 74, 1, "cold", 5), north=fill("graphite", 0) + light(2, 3, 74, 1, "cold", 4), west=fill("graphite", 0) + light(2, 3, 74, 1, "cold", 4))
    b.box((5, 9, 5), (91, 14, 91), w + shade(0, 4, 90, 1, -.6), up=brushed(-.2))
    # glazed hall, and the solid wing beside it
    b.box((10, 14, 10), (86, 47, 86), None, south=hall(0), east=hall(1), north=hall(2))
    wing = w + vseam(13)
    b.box((6, 14, 6), (33, 47, 90), wing, south=w + door(6, 2, 15, 31, handle=False, d=-.6) + light(9, 6, 9, 11, "cold", 2) + light(9, 6, 9, 1, "cold", 4) + light(23, 15, 2, 4, "go", 0) + box(6, 1, 15, 1, "stainless", -.6),
          west=w + vseam(28, 56) + louvre(35, 5, 14, 12) + bars(1, 4, 5, 2, 6, m="ink"), north=w + vseam(13) + door(6, 2, 15, 31))
    b.box((11, 9, 90), (28, 11, 95), fill("graphite", 1)), b.box((11, 4, 90), (28, 9, 93), fill("graphite", 0))        # step
    b.box((84, 14, 84), (89, 47, 89), brushed(.2)), b.box((84, 14, 7), (89, 47, 12), brushed(.2))
    # roof: deep eave, sloped shoulder
    b.box((3, 47, 3), (93, 57, 93), w + hseam(6), south=w + hseam(6) + vseam(30, 60) + text("L-04", 6, 1, "ink", 0), east=w + hseam(6) + vseam(30, 60), down=w + shade(0, 0, 90, 90, -.5))
    slope(b, (3, 3), (93, 93), 57, 7, (10, 10), fill("white", 1))
    b.box((13, 63, 13), (83, 64, 83), None, up=fill("white", 0) + vseam(18) + hseam(52))
    # instrument drum
    c = (56, 48)
    vcyl(b, c, 25, 64, 70, brushed(-.4, "h") + shade(0, 0, 200, 1, .8))
    vcyl(b, c, 25, 70, 72, ring(5))
    vcyl(b, c, 25, 72, 80, w + slots((0,) * 9 + (-1.4,), "v"), fill("white", 0) + shade(0, 0, 50, 50, 0))
    vcyl(b, c, 20, 80, 83, brushed(-.2, "h"), fill("graphite", 1))
    vcyl(b, c, 15, 83, 84, ring(6), Paint(lens))
    g = m.part("gantry", anim=anim("spin", (c[0], 0, c[1]), (0, 1, 0), "work", scale=60))
    g.box((c[0] - 22, 84, c[1] - 2), (c[0] + 22, 87, c[1] + 2), brushed(.4, "h"))
    for x in (-23, 17):
        g.box((c[0] + x, 81, c[1] - 4), (c[0] + x + 6, 91, c[1] + 4), w, up=w + light(2, 2, 2, 4, "cold", 5))
    g.box((c[0] - 4, 84, c[1] - 4), (c[0] + 4, 92, c[1] + 4), fill("graphite", 1), up=brushed(.4))
    # services on the wing: air handler, two fume stacks
    b.box((13, 64, 58), (28, 75, 82), brushed(-.7), south=brushed(-.7) + louvre(2, 2, 11, 6), east=brushed(-.7) + louvre(3, 2, 18, 6), up=brushed(-.2) + slots((0, 0, 0, -.9)))
    for z in (20, 30):
        vcyl(b, (20, z), 3, 64, 98, brushed(.1), fill("graphite", 0), n=8), vcyl(b, (20, z), 4, 94, 99, brushed(.5), fill("graphite", -1), n=8, down=("graphite", 0))
    pipe(b, [(20, 68, 33), (20, 68, 58)], 4, "stainless", -.6)
    lamp(b, (15, 45, 88), (24, 47, 91), "cold", 6)
    return m


def models():
    return [lab()]

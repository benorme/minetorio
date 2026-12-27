"""Stone furnace: a shaft kiln. Dressed stone hearth, riveted oxide casing,
sloping hood, sooted stack; a small blower feeds the fire."""
from kit import Model
from kit.paint import Paint, emit
from painters import (T, add, bars, bolts, box, brick, fill, h01, hseam, masonry, noise, ribs, riveted, run, shade, smudge)
from shapes import hcyl, pipe, slope, vcyl


def fire(f):
    """Coals below, flame above, white where the blast enters."""
    for y in range(f.h):
        for x in range(f.w):
            u = abs(x + .5 - f.w / 2) / (f.w / 2)
            k = 1.2 + 3.2 * (y / f.h) - 1.6 * u + 2.0 * (noise(x, y, 4, 5) - .5)
            f.set(x, y, ("fire", max(0, min(4, int(k))), 1))


def warm(f):
    """Brick close to the fire, lit by it."""
    for y in range(f.h):
        for x in range(f.w):
            if h01(x, y, 14) < .5:
                add(f, x, y, .8)


def kiln():
    m = Model("stone-furnace", (2, 2), "none", res=32, contact=0)
    b = m.part("body")
    st = masonry()
    b.box((2, 0, 2), (62, 4, 62), masonry(bh=9, seed=3), up=fill("stone", -.2) + shade(0, 0, 60, 60, .1))
    # hearth, built round a mouth 18 wide and 20 tall
    W = {"north": st, "west": st, "east": st + smudge(26, 30, 14, 9, -1.4)}
    b.box((5, 4, 5), (23, 36, 59), st, **W), b.box((41, 4, 5), (59, 36, 59), st, **W), b.box((23, 4, 5), (41, 36, 50), st)
    b.box((23, 27, 50), (41, 36, 59), st, down=brick(), south=st + smudge(9, 9, 13, 12, -2.4))
    for x in (23, 38):
        b.box((x, 24, 50), (x + 3, 27, 59), st, down=brick())
    b.box((23, 4, 50), (41, 6, 61), fill("iron", .2) + bolts(y=0, pitch=4))                             # sill
    b.box((24, 6, 49), (40, 25, 55), brick(), south=Paint(fire))
    for x in (21, 41):                                                                                  # cast door frame
        b.box((x, 4, 59), (x + 2, 28, 60), fill("iron", .4) + bolts(y=2, pitch=2, start=1))
    b.box((21, 26, 59), (43, 29, 60), fill("iron", .5) + bolts(y=1, pitch=5))
    b.box((42, 6, 60), (43, 25, 62), fill("iron", .3)), b.box((43, 6, 59), (57, 25, 61), fill("iron", .2) + riveted(4) + smudge(3, 8, 9, 10, -1.5), solid=False)   # door, open
    b.box((3, 34, 3), (61, 38, 61), fill("stone", .5) + shade(0, 3, 60, 1, -1), up=fill("stone", .2))   # coping
    # iron casing
    c = fill("oxide", .1) + riveted(4)
    s = c + vseams(14, 30)
    b.box((10, 38, 10), (54, 58, 54), s, south=s + bars(1, 4, 5) + smudge(22, 20, 17, 16, -2.6) + run(36, 4, 14), east=s + run(9, 4, 13) + run(33, 4, 15, w=2))
    b.box((9, 41, 9), (55, 44, 55), fill("iron", .3) + bolts(y=1, pitch=6, d=1.6)), b.box((9, 55, 9), (55, 58, 55), fill("iron", .3) + bolts(y=1, pitch=6, d=1.6))
    slope(b, (10, 10), (54, 54), 58, 14, (14, 14), fill("oxide", .1) + bolts(y=2, pitch=5) + bolts(y=-3, pitch=5) + smudge(22, 0, 20, 16, -1.8))
    b.box((23, 71, 23), (41, 74, 41), fill("iron", .3) + bolts(y=1, pitch=4), up=fill("iron", 0))
    vcyl(b, (32, 32), 7, 74, 100, fill("iron", .3) + bolts(y=12, pitch=3) + hseam(13) + smudge(24, 0, 60, 26, -1.8), None, n=8)
    vcyl(b, (32, 32), 8, 98, 102, fill("iron", .5) + bolts(y=1, pitch=4), fill("iron", 0) + Paint(lambda f: [f.set(x, y, ("fire", (h01(x, y, 6) > .4), 1)) for y in range(5, f.h - 5) for x in range(5, f.w - 5)] and None), n=8, down=("iron", -1.5))
    # blower and its duct, east; rake against the wall
    hcyl(b, "z", (12, 57), 5, 14, 24, lambda a: ("iron", .8 if a in (1, 8) else .1), (fill("iron", .2), fill("iron", .4) + smudge(5, 5, 3, 3, -3)), n=8)
    b.box((52, 4, 15), (62, 7, 23), fill("iron", -.2))
    pipe(b, [(59, 17, 19), (59, 21, 19), (59, 21, 32), (56, 21, 32)], 4, "iron", .4)
    b.box((50, 4, 27), (62, 12, 40), fill("timber", .1), up=fill("oil", 0) + Paint(lambda f: [add(f, x, y, 3 * h01(x, y, 3)) for y in range(f.h) for x in range(f.w)] and None))   # coal box
    return m


def vseams(*xs):
    from painters import vseam
    return vseam(*xs)


def models():
    return [kiln()]

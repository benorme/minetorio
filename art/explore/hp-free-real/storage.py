"""Storage: a mini steel container, the site-store kind: corner posts and
castings, profiled walls, two doors with locking bars."""
from kit.paint import Paint
from painters import T, bars, boltrow, corr, flat, hazard, panel, plate, px, seam, tone
from parts import machine


def chest():
    m = machine("steel-chest", (1, 1))
    b = m.part("body")
    s, c = "steel", flat("charcoal", .3)
    wall = corr(s, -1.4, True, 4)
    b.box((2, 0, 2), (30, 3, 30), c, side=c + px(5, 0, "ink", 0, 6, 3) + px(-6, 0, "ink", 0, 6, 3))
    doors = flat(s, -1) + seam(xs=(12,), d=-2.4) + Paint(lambda f: [(f.step(x, y, 1.5), f.step(x + 1, y, -1.6)) for x in (4, 9, 15, 20) for y in range(1, f.h - 1)] and [f.set(x, y, T("steel", 1.6)) for a in (4, 15) for x in range(a, a + 5) for y in (11, 12)] and None) + bars(3, 1, 2, 2, 5)
    b.box((3, 3, 3), (29, 26, 29), wall, south=doors)
    for x in (1, 28):
        for z in (1, 28):
            b.box((x, 0, z), (x + 3, 27, z + 3), flat(s, -1.6), up=flat(s, -.6))
    for lo, hi in (((4, 25, 1), (28, 27, 4)), ((4, 25, 28), (28, 27, 31)), ((1, 25, 4), (4, 27, 28)), ((28, 25, 4), (31, 27, 28))):
        b.box(lo, hi, flat(s, -1.4), up=flat(s, -.8))
    b.box((4, 25, 4), (28, 26, 28), corr(s, -1.2, True, 6), only=("up",), up=corr(s, -1.2, True, 6) + bars(3, 3, -4, 3, 8))
    return m


def models():
    return [chest()]

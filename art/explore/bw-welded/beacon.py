"""Beacon: a ring of eight waveguide horns, the kind that carried trunk calls
from hill to hill, turned outward so it speaks to every machine round it. An
eight-sided equipment hut stands below. The same from every side."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import T, bolts, box, brushed, clad, door, fan, fill, hseam, light, louvre, shade, slots, vseam
from shapes import cone, horn, lamp, vcyl


def mouth(f):
    """The weather window: a taut pale membrane in a bolted flange, with a thin
    line of light where the flange meets it."""
    for y in range(f.h):
        for x in range(f.w):
            e = min(x, y, f.w - 1 - x, f.h - 1 - y)
            u, v = abs(x + .5 - f.w / 2) / f.w, abs(y + .5 - f.h / 2) / f.h
            seam = abs(u - v) < .028                # four gores meet in the middle
            f.set(x, y, T("graphite", 1.6 if (x + y) % 4 else 3) if e == 0 else T("graphite", 0) if e == 1 else ("cold", 5, 1) if e == 2 and (y == 2 or y == f.h - 3) else T("radome", 1.1 if seam else 2.1 if v > u and y < f.h / 2 else 1.7))


def beacon():
    m = Model("beacon", (3, 3), "none", res=32, contact=0, pose={"work": .4})
    b = m.part("body")
    C = (48, 48)
    r = fill("radome", .2)
    b.box((1, 0, 1), (95, 4, 95), fill("concrete", 0), up=fill("concrete", .3) + vseam(46) + hseam(46))
    vcyl(b, C, 41, 4, 9, fill("graphite", .5), n=8, rim=False, cap=fill("graphite", 1.5))
    hut = clad("radome", .4, 4, (22,)) + Paint(lambda f: [louvre(i * f.w // 8 + 7, 5, 18, 9)(f) for i in range(8)] and None)
    vcyl(b, C, 39, 9, 34, hut, n=8)
    vcyl(b, C, 41, 34, 37, fill("radome", .6), n=8, down=("graphite", 0))
    cone(b, C, 41, 15, 37, 47, fill("radome", .5) + vseam(14), n=8)
    vcyl(b, C, 13, 46, 60, fill("graphite", 1.2) + slots((0,) * 5 + (-1,), "v"), n=8)
    O = (48, 72, 48)
    top = fill("radome", 1) + hseam(9, 20) + shade(0, 0, 40, 4, -1.4)
    for i in range(8):
        horn(b, O, 45 * i, 11, 45, 14, 15, top, fill("radome", .5), Paint(mouth))
    vcyl(b, C, 14, 58, 84, fill("graphite", 1) + hseam(4, 21) + Paint(lambda f: [f.set(x, 24, ("cold", 5, 1)) for x in range(f.w)] and None), n=8, rim=False, cap=fill("graphite", 1.6) + bolts(y=3, pitch=4))
    vcyl(b, C, 9, 84, 88, Paint(lambda f: f.rect(0, 0, f.w, f.h, ("cold", 5, 1))), n=8)
    vcyl(b, C, 11, 88, 91, fill("radome", .8), fill("radome", 1), n=8, rim=False, down=("graphite", 0))
    b.box((47, 91, 47), (49, 100, 49), brushed(0), only=("north", "south", "east", "west"))
    lamp(b, (46, 100, 46), (50, 103, 50), "red", 0)
    return m


def models():
    return [beacon()]

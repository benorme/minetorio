"""Beacon: a microwave relay. Four pairs of shrouded drums look out north, east,
south and west from a short braced tower over an equipment house, so it speaks
to every machine around it and has no front. Each wall of the house takes
modules. It stands in long rows, so all four sides are the same."""
import math
from kit import anim
from kit.paint import Paint, hash_
from painters import (T, bars, boltline, boltrow, brushed, disc, flat, grating, lamp, lattice, louvre, panel, px, rotor, rubbed, seam, stiff, text, tone, warning)
from parts import drum, machine, rail
from rounds import bar, core, cut_round, ringplate, strut

SIDES4 = ("north", "south", "east", "west")


def dish(p, side, y, R, depth, back, r2=0):
    """A shrouded antenna: a deep drum with a pale stretched membrane, on its mount."""
    axis = "z" if side in ("north", "south") else "x"
    c = [48, y, 48]
    k = 2 if axis == "z" else 0
    out = side in ("south", "east")
    c[k] = 48 + back if out else 48 - back - depth
    skin = flat("white", -.7)
    long = axis == "x"
    shroud = skin + Paint(lambda f: [f.step(x, yy, q) for i, q in ((0, .8), (1, -1.6), (depth - 2, -1.2), (depth - 1, .8)) for x in range(f.w) for yy in range(f.h) if (x if long else yy) == i] and None)

    def face(f):
        h = f.w / 2
        for yy in range(f.h):
            for x in range(f.w):
                a, b = x + .5 - h, yy + .5 - h
                q = math.hypot(a, b)
                t = T("stainless", -.4) if q > R - 1.6 else T("white", .9 if q > R - 3 else .3)
                f.set(x, yy, t)
    ends = (0, 1) if out else (1, 0)
    drum(p, c, R, depth, shroud, axis=axis, sides=12, cap=Paint(face), ends=ends)
    back_ = list(c)
    back_[k] = c[k] if out else c[k] + depth - 1
    lo, hi = [v - R for v in c], [v + R for v in c]
    lo[k], hi[k] = back_[k], back_[k] + 1
    d = {("z", True): "north", ("z", False): "south", ("x", True): "west", ("x", False): "east"}[axis, out]
    p.box(lo, hi, None, only=(d,), solid=False, **{d: cut_round(flat("radome", -2), R, 0, 12)}).nochip = True
    lo, hi = [48 - 3, y - 3, 48 - 3], [48 + 3, y + 3, 48 + 3]                           # feed horn and pipe mount
    lo[k], hi[k] = (48 + 8, 48 + back) if out else (48 - back, 48 - 8)
    p.box(lo, hi, flat("graphite", 1.6))


def beacon():
    m = machine("beacon", pose={"work": .3})
    b = m.part("body")
    g, pale = flat("graphite", 1), flat("radome", 0)
    b.box((1, 0, 1), (95, 3, 95), flat("graphite", -1), up=flat("graphite", .6) + seam(xs=(31, 62), ys=(31, 62), d=-1.2))
    b.box((12, 3, 12), (84, 7, 84), g)
    # equipment house: four walls alike, each with a pair of module bays and a louvred door
    wall = pale + seam(xs=(21, 50), d=-1.4) + tone(0, 29, 99, 1, -1)
    bay = Paint(lambda f: [f.set(x, y, T("graphite", 0 if x in (0, f.w - 1) or y in (0, f.h - 1) else 1.4)) for y in range(f.h) for x in range(f.w)] and None)
    from painters import at
    unit = lambda k: bay + px(2, 2, "graphite", 2.6, 9, 9) + px(2, 12, "graphite", 2.6, 9, 9) + lamp(3, 3, "cold", 5, 7, 1) + lamp(3, 13, "cold", 5, 7, 1) + lamp(3, 9, "go") + lamp(3, 19, "go" if k else "amber")   # noqa: E731
    one = wall + at(4, 5, 13, 23, unit(1)) + at(55, 5, 13, 23, unit(0)) + panel(29, 2, 14, 31, .2, "r") + louvre(32, 6, 8, 6)
    b.box((12, 7, 12), (84, 41, 84), pale, side=one, up=flat("graphite", .6))
    b.box((10, 41, 10), (86, 45, 86), pale, side=pale + tone(0, 0, 99, 1, .8) + lamp(0, 2, "cold", 6, 99, 1), up=flat("graphite", 2) + seam(xs=(25, 50), ys=(25, 50), d=-1.2) + Paint(lambda f: [f.set(x, y, T("radome", .4)) for y in range(f.h) for x in range(f.w) if min(x, y, f.w - 1 - x, f.h - 1 - y) < 4] and None), down=flat("graphite", 0))
    for x in (14, 68):                                                                  # chillers on the roof corners, one to each
        for z in (14, 68):
            b.box((x, 45, z), (x + 14, 51, z + 14), flat("graphite", 1.8), side=flat("graphite", 1.8) + louvre(1, 1, 12, 4, 2), up=flat("graphite", 1.8) + Paint(lambda f: [f.set(i, j, T("graphite", -1.6 if (i + j) % 2 else 1)) for j in range(f.h) for i in range(f.w) if math.hypot(i - 6.5, j - 6.5) < 5.5] and None))
    # braced tower of galvanised angle
    brace = lattice("galv", -.9, 18)
    for x0, x1, z in ((38, 58, 38), (38, 58, 57)):
        b.box((x0, 45, z), (x1, 118, z + 1), brace, only=("north", "south"), solid=False).nochip = True
    for z0, z1, x in ((38, 58, 38), (38, 58, 57)):
        b.box((x, 45, z0), (x + 1, 118, z1), brace, only=("east", "west"), solid=False).nochip = True
    b.box((43, 45, 43), (53, 118, 53), flat("graphite", 1.4), side=flat("graphite", 1) + Paint(lambda f: [f.set(x, y, T("rubber", 1 + (x % 3 == 0) * 1.6)) for y in range(f.h) for x in range(2, 8)] and None))
    for y in (62, 98):
        b.box((36, y, 36), (60, y + 3, 60), flat("galv", -.8), side=flat("galv", -.8) + boltline(1, 5), up=grating("galv", -1.6))
    # drums, a large pair of rings of four
    for s in SIDES4:
        dish(b, s, 72, 14, 13, 18)
        dish(b, s, 103, 10, 11, 17)
    # head frame, lightning spike, slow-turning field monitor
    b.box((36, 116, 36), (60, 120, 60), pale, side=pale + lamp(0, 2, "cold", 6, 99, 1), up=flat("radome", .2) + boltrow(2, 2, 2, 18, 0) + boltrow(2, -4, 2, 18, 0) + px(6, 6, "graphite", 1, 12, 12))
    drum(b, (48, 120, 48), 6, 7, brushed("stainless", -.2, True), sides=8, cap=flat("graphite", 1.4))
    drum(b, (48, 127, 48), 2, 8, flat("orange", 0), sides=8, cap=flat("orange"), proxy=False)
    m.part("lamp").box((47, 135, 47), (49, 138, 49), flat("red"), glow=True)
    return m


def models():
    return [beacon()]

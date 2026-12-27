"""Handlers: a loader crane on a cross of outriggers. Four feet on bare ground,
a slewing post, a knuckle boom, a two-jaw grab. The arm stands over the pickup
tile (north) and everything above the turntable slews. Placed by the thousand,
so nothing round is modelled that paint can carry."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, bars, bolts, box, fill, h01, hazard, light, louvre, plate, riveted, shade, slots, text, vseam
from shapes import strut, vcyl

SIDES4 = ("north", "south", "east", "west")


def bare(b, *keep):
    """Drop the faces of a box nobody sees."""
    b.paint = {k: v for k, v in b.paint.items() if k in keep}
    return b


def bands(n, end):
    """White tier bands round the boom, close to the elbow."""
    return Paint(lambda f: [f.rect(0, end + 5 * k, f.w, 3, T("stencil", .2)) for k in range(n)] and None)


def pin(d, m="steel", k=.2):
    """A pivot boss drawn on a cheek plate."""
    x, y, r = d

    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                q = math.hypot(i + .5 - x, j + .5 - y)
                if q < r:
                    f.set(i, j, T(m, k + (1 if q < 1.2 else -.9 if q > r - 1 else 0)))
    return Paint(fn)


def ram(p, x0, x1, a, b, k=.55, t=3):
    """Hydraulic ram: oily barrel, bright rod."""
    c = tuple(u + (v - u) * k for u, v in zip(a, b))
    bare(strut(p, "x", (x0, x1), a, c, fill("char", -.3) + bolts(y=1, pitch=2, start=1, d=.8), t), *SIDES4)
    bare(strut(p, "x", (x0 + 1, x1 - 1), c, b, fill("steel", 1.6), max(1, t - 2)), *SIDES4)


def handler(name, fast=False):
    m = Model(name, (1, 1), "none", res=32, contact=0, pose={"arm_rot": .12})
    m.attach = {"rest_ext": 1, "hand": {"part": "arm", "pos": [16, 14, -16]}}
    b = m.part("base")
    fm = "char" if fast else "iron"
    o = lambda d=0: fill("orange", d)                            # noqa: E731
    for a in (45, -45):                                          # outrigger cross
        bare(b.box((13, 1, -2), (19, 5, 34), fill(fm, .1) + shade(0, 1, 40, 2, -.8), up=fill(fm, .4) + hazard(0, 0, 6, 5, 2) + hazard(0, -1, 6, 5, 2), solid=False, rot=("y", a, (16, 1, 16))), "up", *SIDES4)
    for x in (4, 28):
        for z in (4, 28):
            b.box((x - 4, 0, z - 4), (x + 4, 2, z + 4), fill(fm, .1), up=fill(fm, .5) + box(2, 2, 4, 4, "steel", .3), down=None)
    vcyl(b, (16, 16), 8, 2, 9, fill(fm, .5) + bolts(y=2, pitch=3), n=8)
    a = m.part("arm", anim=anim("swing", (16, 0, 16), (0, -1, 0), "arm_rot", scale=360))
    if fast:
        vcyl(a, (16, 16), 11, 9, 13, o(0) + bolts(y=1, pitch=5), o(.2) + bolts(y=2, pitch=5), n=8, rim=False)
        pk = fill("char", .3)
        a.box((6, 13, 20), (26, 27, 29), pk, south=pk + louvre(2, 3, 11, 8) + light(16, 3, 2, 2, "go", 0) + plate(15, 8, 4, 2),
              up=pk + bars(2, 3, 2, 3, 5) + box(11, 2, 7, 5, "steel", -.8), east=pk + louvre(2, 3, 5, 6), west=pk)
    else:
        vcyl(a, (16, 16), 11, 9, 12, fill("steel", -.8) + slots((.8, -1.6), "v"), fill("iron", .1) + bolts(y=2, pitch=4), n=8, rim=False)      # open toothed ring
        w = fill("iron", .4)
        a.box((6, 12, 21), (26, 23, 29), w + bolts(y=2, pitch=6), south=w + bars(1, 4, 2, 3, 7) + text("9", 13, 3), up=w + bars(1, 9, 1, 3, 4))      # counterweight
    ck = o(.1) + (riveted(4) if not fast else shade(3, 4, 3, 8, -1)) + pin((5.5, 5, 3.4))
    for x in (9, 20):                                            # cheek plates of the post
        a.box((x, 12, 10), (x + 3, 28, 21), ck, up=o(.3))
    a.box((12, 12, 11), (20, 17, 20), fill("iron", -.6), only=("up", "north"))
    n = 2 if fast else 1
    foot, elbow, wrist = (24, 16), (42, -6), (23, -16)
    boom = o(.15) + (shade(2, 0, 1, 40, -1.0) + shade(5, 0, 1, 40, .5) if fast else Paint(lambda f: [add(f, i, j, 1.2) for i in (1, f.w - 2) for j in range(3, f.h, 5)] and None))
    strut(a, "x", (13, 19), foot, elbow, boom + bands(n, 6), 7)
    st = fill("steel", 0) + shade(2, 0, 1, 40, -.9) + Paint(lambda f: f.rect(0, 0, f.w, 6, T("orange", .1))) if fast else o(0) + bolts(x=1, pitch=5) + shade(0, 0, 9, 7, -1.4)
    strut(a, "x", (14, 18), wrist, (45, -4), st, 5)
    kn = fill("iron", .5) + pin((4, 4, 3), "steel", -.2)
    a.box((11, 38, -10), (21, 46, -2), kn, solid=False, rot=("x", 40, (16, 42, -6)))                     # knuckle
    ram(a, 14, 18, (16, 9), (33, 4), .5, 4)
    ram(a, 14, 18, (34, 12), (47, -4), .6, 4 if fast else 3)
    bare(strut(a, "x", (12, 13), (27, 14), (41, -3), fill("rubber", .7), 1), "west", "south", "north")  # hose
    a.box((12, 19, -20), (20, 23, -12), fill("iron", .2) + bolts(y=1, pitch=3), up=fill("iron", .5))
    jaw = fill("steel", -.6) + shade(0, -1, 8, 2, 1.4) + shade(3, 0, 2, 6, -1)
    a.box((12, 12, -22), (20, 21, -19), jaw), a.box((12, 12, -13), (20, 21, -10), jaw)
    return m


def models():
    return [handler("inserter"), handler("fast-inserter", True)]

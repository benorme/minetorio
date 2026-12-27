"""Handlers: a scrapyard knuckle-boom crane on a slewing pedestal. The arm
stands over the pickup tile (north) and the whole upper works slews."""
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, bolts, box, fill, light, louvre, plate, recess, riveted, run, shade, slots, smudge, vseam)
from shapes import hcyl, prune, strut, vcyl


def bands(n, end):
    """White tier bands round the boom, close to the elbow (the top of the strut)."""
    def fn(f):
        for k in range(n):
            f.rect(0, end + 5 * k, f.w, 3, T("stencil", .2))
    return Paint(fn)


def ram(p, x0, x1, a, b, k=.55, t=3):
    """Hydraulic ram: oily black barrel, bright rod."""
    c = tuple(u + (v - u) * k for u, v in zip(a, b))
    strut(p, "x", (x0, x1), a, c, fill("char", -.4) + bolts(y=1, pitch=2, start=1, d=.8), t)
    strut(p, "x", (x0 + 1, x1 - 1) if x1 - x0 > 2 else (x0, x1), c, b, fill("steel", 1.6), max(1, t - 2))


def heads(*at):
    """Four anchor bolts, drawn on the plate: a lit head and its shadow."""
    return Paint(lambda f: [f.set(x + i, y + j, T("steel", .6) if j < 2 else T("iron", -2)) for x in at for y in at for i in (0, 1) for j in (0, 1, 2)] and None)


def handler(name, fast=False):
    m = Model(name, (1, 1), "none", res=32, contact=0, pose={"arm_rot": .12})
    m.attach = {"rest_ext": 1, "hand": {"part": "arm", "pos": [16, 14, -16]}}
    b = m.part("base")
    b.box((3, 0, 3), (29, 3, 29), fill("iron" if not fast else "char", 0), up=fill("iron" if not fast else "char", 0) + shade(4, 4, 18, 18, -.6) + heads(2, 22))
    vcyl(b, (16, 16), 10, 3, 8, fill("iron", .3) + bolts(y=1, pitch=4), n=8)
    a = m.part("arm", anim=anim("swing", (16, 0, 16), (0, -1, 0), "arm_rot", scale=360))
    o = lambda d=0: fill("orange", d)                            # noqa: E731
    if fast:
        vcyl(a, (16, 16), 12, 8, 13, o(0) + bolts(y=1, pitch=5), o(.2), n=8)                       # enclosed slew drum
        pk = fill("char", .2)
        a.box((6, 13, 20), (26, 26, 29), pk + vseam(10), south=pk + louvre(2, 3, 11, 8) + light(16, 3, 2, 2, "go", 0) + plate(15, 8, 4, 2),
              up=pk + bars(2, 3, 2, 3, 5), east=pk + louvre(2, 3, 5, 6))
        a.box((8, 26, 22), (13, 29, 27), fill("steel", -.8))
    else:
        vcyl(a, (16, 16), 11, 8, 10, fill("steel", -.8) + slots((.8, -1.6), "v"), fill("iron", -.6), n=16, rim=False)      # open toothed ring
        a.box((7, 10, 8), (25, 13, 28), fill("iron", .1) + bolts(y=1, pitch=4))
        w = fill("iron", .3)
        a.box((6, 13, 23), (26, 23, 29), w + bolts(y=2, pitch=6), south=w + bars(1, 9, 2, 3, 6), up=w + bars(1, 9, 1, 3, 4))    # counterweight
        hcyl(a, "x", (16, 20), 3, 8, 24, under=False, side=lambda k: ("char", (.6, -.8)[k % 2]), ends=(fill("char", .3), fill("char", .3)))      # slew motor
    y = 13
    cheek = o(-.1) + (riveted(4) if not fast else shade(3, 4, 3, 8, -1))
    for x in (9, 20):                                            # cheek plates of the king post
        a.box((x, y, 10), (x + 3, y + 10, 21), cheek), a.box((x, y + 10, 12), (x + 3, y + 15, 20), o(.1))
    a.box((12, y, 12), (20, y + 4, 20), fill("iron", -.6))
    hcyl(a, "x", (24, 16), 3, 8, 24, lambda k: ("steel", -.4), (fill("steel", .3), fill("steel", .3)))
    n = 2 if fast else 1
    foot, elbow, wrist = (24, 16), (42, -6), (23, -16)
    boom = o(.1) + (shade(2, 0, 1, 40, -1.0) + shade(5, 0, 1, 40, .5) if fast else Paint(lambda f: [add(f, i, j, 1.2) for i in (1, f.w - 2) for j in range(3, f.h, 5)] and None))
    boom = boom + bands(n, 6)
    strut(a, "x", (13, 19), foot, elbow, boom, 7)                # boom
    st = fill("steel", 0) + shade(2, 0, 1, 40, -.9) + Paint(lambda f: f.rect(0, 0, f.w, 6, T("orange", .1))) if fast else o(0) + bolts(x=1, pitch=5) + shade(0, 0, 9, 7, -1.4)
    strut(a, "x", (14, 18), wrist, (45, -4), st, 5)              # stick, polished or oily at the wrist
    hcyl(a, "x", elbow, 4 if False else 3, 11, 21, lambda k: ("iron", 1 if k in (0, 9) else .2), (fill("steel", -.6), fill("steel", -.6)))
    if fast:
        for x in (10, 20):
            ram(a, x, x + 2, (17, 8), (34, 3), .5)
        ram(a, 14, 18, (34, 11), (47, -4), .6, 4)
    else:
        ram(a, 14, 18, (16, 9), (33, 4), .5, 4)
        ram(a, 15, 17, (33, 12), (47, -4), .6, 3)
    for x in (12, 19):                                           # hoses along the boom
        strut(a, "x", (x, x + 1), (27, 14), (41, -3), fill("rubber", .6), 1)
    a.box((12, 19, -20), (20, 23, -12), fill("iron", .2) + bolts(y=1, pitch=3), up=fill("iron", .4))    # grab head
    jaw = fill("steel", -.7) + shade(0, -1, 8, 2, 1.4) + shade(3, 0, 2, 6, -1)
    a.box((12, 14, -22), (20, 21, -19), jaw), a.box((12, 14, -13), (20, 21, -10), jaw)
    a.box((13, 11, -21), (19, 14, -19), fill("steel", .6)), a.box((13, 11, -13), (19, 14, -11), fill("steel", .6))
    return m


def models():
    return [prune(handler("inserter")), prune(handler("fast-inserter", True))]

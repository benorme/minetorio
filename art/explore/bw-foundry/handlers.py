"""Handlers: a cast pedestal jib. A heavy cored boom on a turning bed, balanced by
an iron weight; the arm stands over the pickup tile (north). Under 150 quads."""
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, bead, bolts, box, brushed, cored, fill, light, louvre, riveted, run, shade, slots, smudge, vseam)
from shapes import hcyl, lathe, ring, strut, vcyl


PIN = Paint(lambda f: [f.set(x, y, T("steel", 1.2 if q < 1.6 else -.9 if q < 3.2 else .2) if q < 4 else T("iron", .8)) for y in range(f.h) for x in range(f.w) for q in [((x + .5 - f.w / 2) ** 2 + (y + .5 - f.h / 2) ** 2) ** .5]] and None)


def boom(n, L, fast):
    """Two flanges and a cored web; the tier bands sit up by the elbow."""
    def fn(f):
        fill("orange", .1)(f)
        if f.w >= 8 and f.h > 20:                                # the web, seen from the side
            for y in range(f.h):
                add(f, 0, y, .8), add(f, f.w - 1, y, .5), add(f, 1, y, -.8), add(f, f.w - 2, y, -.4)
            if not fast:
                cored(2, 12, 4, 7, 1, -1.8)(f), cored(2, 21, 4, 7, 1, -1.8)(f)
        for k in range(n):
            f.rect(0, 4 + 4 * k, f.w, 2, T("stencil", -.1))
    return Paint(fn)


def handler(name, fast=False):
    m = Model(name, (1, 1), "none", res=32, contact=0, pose={"arm_rot": .12})
    m.attach = {"rest_ext": 1, "hand": {"part": "arm", "pos": [16, 14, -16]}}
    b = m.part("base")
    iron = "char" if fast else "iron"
    b.box((2, 0, 2), (30, 4, 30), fill(iron, .1), up=fill(iron, .2) + bolts(y=3, pitch=20, start=3, d=2) + bolts(y=-4, pitch=20, start=3, d=2) + smudge(14, 14, 13, 13, -1))
    lathe(b, (16, 16), [(12, 4), (10, 7), (10, 11)], 8, [fill(iron, .3), fill(iron, .3) + bolts(y=1, pitch=4, d=1.8)])
    a = m.part("arm", anim=anim("swing", (16, 0, 16), (0, -1, 0), "arm_rot", scale=360))
    o = lambda d=0: fill("orange", d)                            # noqa: E731
    lathe(a, (16, 16), [(12, 11), (12, 15)], 8, (o(.1) if fast else fill("iron", .6)) + bolts(y=1, pitch=4), cap=fill(iron, .1))
    ring(a, (16, 16), 12, 0, 11, fill(iron, -1.5), end=0, n=8)
    if fast:                                                     # motor pack, louvred and lit
        pk = fill("char", .4)
        a.box((6, 15, 19), (26, 28, 29), pk, south=pk + bead(.5, 1) + louvre(3, 3, 9, 8) + light(15, 4, 2, 2, "go", 0), up=pk + bars(2, 6, 2, 3, 6), east=pk + louvre(2, 3, 6, 6))
    else:                                                        # the weight: one casting, its tier bar on the back
        w = fill("iron", .4) + bead(.6, 1)
        a.box((5, 14, 20), (27, 27, 30), w, south=w + bars(1, 9, 3, 4, 7), up=w + bars(1, 9, 2, 4, 6))
    for x in (8, 20):                                            # cheeks of the king post, cast, one window
        ck = o(0) + bead(.6, 1)
        a.box((x, 15, 9), (x + 4, 29, 20), ck, east=ck + cored(4, 6, 3, 5, 1), west=ck + cored(4, 6, 3, 5, 1))
    a.box((7, 21, 12), (25, 27, 18), fill("steel", -.6), only=("east", "west", "up"), up=fill("steel", -1.4), side=fill("steel", -.8) + bolts(y=1, pitch=3, start=1) + bolts(y=4, pitch=3, start=1))    # trunnion
    foot, elbow, wrist = (24, 15), (43, -6), (24, -16)
    strut(a, "x", (13, 19), foot, (41, -4), boom(2 if fast else 1, 29, fast), 8)
    st = fill("steel", -.1) + shade(2, 0, 1, 40, -.9) + Paint(lambda f: f.rect(0, 0, f.w, 7, T("orange", .1))) if fast else o(0) + bolts(x=1, pitch=5) + shade(0, 0, 9, 8, -1.2)
    strut(a, "x", (13, 19), wrist, (43, -6), st, 6)
    hcyl(a, "x", elbow, 5, 11, 21, lambda k: ("iron", 1 if k in (0, 9) else .2), (PIN, PIN), under=False)
    a.box((12, 40, -9), (20, 46, -3), fill("iron", -1), only=("up", "north", "south"), solid=False).raw = True
    for x in ((9, 20) if fast else (14,)):                       # one fat ram, or a pair
        w = 3 if fast else 4
        strut(a, "x", (x, x + w), (17, 7), (27, 2.5), fill("char", -.2) + shade(0, 0, 9, 2, 1.2), 4), strut(a, "x", (x + 1, x + w - 1), (27, 2.5), (36, -1), fill("steel", 1.4), 2)
    a.box((11, 19, -21), (21, 24, -11), fill("iron", .3) + bolts(y=1, pitch=3), up=fill("iron", .5))
    jaw = fill("steel", -.7) + shade(0, -2, 10, 2, 1.6) + shade(4, 0, 2, 7, -1)
    a.box((11, 11, -22), (21, 21, -19), jaw), a.box((11, 11, -13), (21, 21, -10), jaw)
    return m


def models():
    return [handler("inserter"), handler("fast-inserter", True)]

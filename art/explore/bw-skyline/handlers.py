"""Handlers. The inserter is a knuckle-boom crane: one high elbow over a heavy
iron counterweight. The fast inserter is a column manipulator: a straight beam
that runs through a tall post with a drop mast at its end. One is a hook in
outline, the other a T; both are placed in thousands, so every box earns its place."""
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, bars, bolts, box, brushed, fill, hseam, light, louvre, riveted, shade, slots, vseam
from shapes import hcyl, strut, vcyl

NO_DOWN = ("up", "north", "south", "east", "west")


def handler(name):
    m = Model(name, (1, 1), "none", res=32, contact=0, pose={"arm_rot": .12})
    m.attach = {"rest_ext": 1, "hand": {"part": "arm", "pos": [16, 14, -16]}}
    return m, m.part("base"), m.part("arm", anim=anim("swing", (16, 0, 16), (0, -1, 0), "arm_rot", scale=360))


def drum(p, r, y0, y1, side, cap):
    """Eight-sided drum at the least cost: eight sides and a lid."""
    vcyl(p, (16, 16), r, y0, y1, side, cap, n=8, rim=False)


def grab(a, m="steel", top=23):
    a.box((12, top - 4, -20), (20, top, -12), fill("iron", .3) + bolts(y=1, pitch=3))
    jaw = fill(m, -.5) + shade(0, -1, 8, 3, 1.4) + shade(3, 0, 2, 5, -1)
    a.box((12, 11, -23), (20, top - 2, -20), jaw), a.box((12, 11, -12), (20, top - 2, -9), jaw)


def plain():
    m, b, a = handler("inserter")
    b.box((3, 0, 3), (29, 3, 29), fill("iron", 0), up=fill("iron", .1) + bolts(y=2, pitch=20, start=2, d=2) + bolts(y=-4, pitch=20, start=2, d=2) + shade(4, 4, 18, 18, -.6))
    drum(b, 12, 3, 8, fill("steel", -.8) + slots((.8, -1.6), "v"), fill("iron", -.6))          # open toothed ring
    a.box((7, 8, 7), (25, 12, 25), fill("iron", .1) + bolts(y=1, pitch=4))
    w = fill("iron", .4)
    a.box((5, 12, 22), (27, 26, 31), w + bolts(y=2, pitch=6) + vseam(10), south=w + bolts(y=2, pitch=6) + bars(1, 10, 4, 3, 7), up=w + bars(1, 10, 1, 3, 5))      # counterweight
    ck = fill("orange", -.1) + riveted(4)
    for x in (9, 20):
        a.box((x, 12, 9), (x + 3, 30, 21), ck, only=NO_DOWN)
    foot, elbow, wrist = (22, 17), (52, 2), (24, -16)
    hatch = Paint(lambda f: [add(f, i, j, 1.2) for i in (1, f.w - 2) for j in range(3, f.h, 5)] and None)
    strut(a, "x", (12, 20), foot, elbow, fill("orange", .1) + hatch + bars(1, 0, 8, 8, 4), 8)
    strut(a, "x", (13, 19), wrist, (54, 4), fill("orange", 0) + bolts(x=1, pitch=5) + shade(0, 0, 9, 7, -1.2), 5)
    hcyl(a, "x", (51, 2), 3, 10, 22, lambda k: ("iron", 1 if k in (0, 11) else .2), (fill("steel", -.4), fill("steel", -.4)))
    # hydraulic rams, black barrel and bright rod
    strut(a, "x", (14, 18), (15, 8), (27, 4), fill("char", -.4), 4), strut(a, "x", (15, 17), (27, 4), (42, 0), fill("steel", 1.6), 2)
    strut(a, "x", (14, 18), (42, 15), (54, 7), fill("char", -.3), 4)
    grab(a)
    return m


def fast():
    m, b, a = handler("fast-inserter")
    b.box((3, 0, 3), (29, 3, 29), fill("char", .1), up=fill("char", .2) + bolts(y=2, pitch=20, start=2, d=2) + bolts(y=-4, pitch=20, start=2, d=2) + shade(4, 4, 18, 18, -.6))
    drum(b, 12, 3, 9, fill("char", .4) + bolts(y=2, pitch=4), fill("char", .4))
    o = lambda d=.1: fill("orange", d)                           # noqa: E731
    # post, saddle, and the beam that runs through it, tail motor to drop mast
    a.box((10, 9, 10), (22, 44, 22), o() + shade(2, 0, 1, 40, -.9) + shade(9, 0, 1, 40, .5), south=o() + bars(2, 2, 9, 3, 8) + light(8, 26, 2, 2, "go", 0), only=NO_DOWN)
    a.box((7, 9, 12), (10, 30, 20), fill("char", .4) + slots((.5, -1)), only=NO_DOWN), a.box((22, 9, 12), (25, 30, 20), fill("char", .4) + slots((.5, -1)), only=NO_DOWN)
    a.box((8, 40, 8), (24, 53, 24), o(.2) + hseam(9) + bolts(y=2, pitch=4), up=o(.3) + bars(2, 5, 4, 3, 8))
    st = brushed(.2, "h") + shade(0, 5, 60, 1, -1.6) + shade(0, 0, 60, 1, .5)
    a.box((12, 43, -20), (20, 51, 8), st, up=brushed(.6, "h") + Paint(lambda f: [add(f, 4, y, -2) for y in range(f.h)] and None))
    a.box((12, 43, 24), (20, 51, 32), st)
    a.box((9, 41, 32), (23, 53, 38), fill("char", .4) + slots((.7, -1.2), "v"), south=fill("char", .4) + louvre(2, 3, 10, 6))
    # drop mast: orange cassette, bright rod, grab
    a.box((11, 34, -23), (21, 58, -11), o() + bolts(y=2, pitch=4) + bolts(y=-3, pitch=4), up=fill("char", .5))
    a.box((14, 22, -18), (18, 34, -14), fill("steel", 1.6), only=("north", "south", "east", "west"))
    grab(a, "stainless", 22)
    return m


def models():
    return [plain(), fast()]

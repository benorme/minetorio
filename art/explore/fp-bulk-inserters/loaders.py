"""The two late inserters: Field Plant's loader crane (bw-field/handlers.py) with
a wider hand. Same four outriggers, slewing post, raised elbow, parts, pivot and
hand point as the approved pair, so the mod drives all four alike.
bulk-inserter: a clamshell grab loader, twin booms and a two-shell bucket.
stack-inserter: a palletising arm, levelling rods and a flat vacuum platen."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, bars, bolts, box, fill, hazard, light, louvre, plate, shade, slots
from shapes import hcyl, strut, vcyl

SIDES4 = ("north", "south", "east", "west")
painters.ERA.update({"bulk-inserter": painters.LATE, "stack-inserter": painters.LATE})


def bare(b, *keep):
    b.paint = {k: v for k, v in b.paint.items() if k in keep}
    return b


def bands(n, end, pitch=5, w=3):
    return Paint(lambda f: [f.rect(0, end + pitch * k, f.w, w, T("stencil", .2)) for k in range(n)] and None)


def pin(x, y, r, m="steel", k=.2):
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                q = math.hypot(i + .5 - x, j + .5 - y)
                if q < r:
                    f.set(i, j, T(m, k + (1 if q < 1.2 else -.9 if q > r - 1 else 0)))
    return Paint(fn)


def ram(p, x0, x1, a, b, k=.55, t=4):
    c = tuple(u + (v - u) * k for u, v in zip(a, b))
    bare(strut(p, "x", (x0, x1), a, c, fill("graphite", .8) + bolts(y=1, pitch=2, start=1, d=.8), t), *SIDES4)
    bare(strut(p, "x", (x0 + 1, x1 - 1), c, b, fill("stainless", 1), t - 2), *SIDES4)


def frame(name):
    """Everything below the boom's foot: the family's stance."""
    m = Model(name, (1, 1), "none", res=32, contact=0, pose={"arm_rot": .12})
    m.attach = {"rest_ext": 1, "hand": {"part": "arm", "pos": [16, 14, -16]}}
    b, g = m.part("base"), "graphite"
    for a in (45, -45):
        bare(b.box((13, 1, -2), (19, 5, 34), fill(g, 1) + shade(0, 1, 40, 2, -.8), solid=False, rot=("y", a, (16, 1, 16)),
                   up=fill(g, 1.4) + hazard(0, 0, 6, 5, 2) + hazard(0, -1, 6, 5, 2)), "up", *SIDES4)
    for x in (4, 28):
        for z in (4, 28):
            bare(b.box((x - 4, 0, z - 4), (x + 4, 2, z + 4), fill(g, 1), up=fill(g, 1.5) + box(2, 2, 4, 4, "stainless", 0)), "up", *SIDES4)
    vcyl(b, (16, 16), 8, 2, 9, fill(g, 1.2) + bolts(y=2, pitch=3), n=8)
    a = m.part("arm", anim=anim("swing", (16, 0, 16), (0, -1, 0), "arm_rot", scale=360))
    vcyl(a, (16, 16), 11, 9, 13, fill("orange", 0) + box(0, -1, 200, 1, "stainless", .3), fill("orange", .2) + bolts(y=2, pitch=5), n=8, rim=False)
    return m, a


def cheeks(a, xs):
    ck = fill("orange", .1) + shade(3, 4, 3, 8, -1) + pin(5.5, 5, 3.4, "stainless", 0)
    for x in xs:
        bare(a.box((x, 13, 10), (x + 3, 29, 21), ck, up=fill("orange", .3)), "up", *SIDES4)


def bulk():
    m, a = frame("bulk-inserter")
    o = lambda d=0: fill("orange", d)                            # noqa: E731
    pk = fill("graphite", 1.2)
    a.box((5, 13, 20), (27, 28, 30), pk,
          south=pk + louvre(2, 3, 12, 8) + light(17, 3, 3, 2, "go", 0) + plate(16, 8, 4, 2) + box(0, -1, 22, 2, "stainless", 0),
          up=pk + bars(3, 4, 2, 3, 5), east=pk + louvre(2, 3, 6, 8) + box(0, -1, 22, 2, "stainless", 0), west=pk + louvre(2, 3, 6, 8) + box(0, -1, 22, 2, "stainless", 0))
    cheeks(a, (6, 23))
    foot, elbow = (25, 16), (43, -6)
    boom = o(.15) + shade(2, 0, 1, 40, -1) + shade(5, 0, 1, 40, .5) + bands(3, 5, 4, 2)
    for x in (9, 19):                                            # twin booms, the ram between them
        bare(strut(a, "x", (x, x + 4), foot, elbow, boom, 7), *SIDES4)
    ram(a, 14, 18, (16, 10), (37, -1), .5, 4)
    kn, eye = fill("graphite", 1.4), fill("graphite", 1.4) + pin(4, 4, 3, "stainless", 0)
    a.box((8, 39, -10), (24, 47, -2), kn, east=eye, west=eye, solid=False, rot=("x", 40, (16, 43, -6)))
    st = fill("stainless", -.4) + shade(3, 0, 2, 40, -.8)
    bare(strut(a, "x", (12, 20), (27, -16), (45, -5), st, 6), *SIDES4)
    # the hand: a clamshell as wide as the belt between its rails, lips just
    # apart and just above the belt
    hinge = o(.1) + pin(3, 2.5, 2.2, "stainless", 0)
    a.box((4, 25, -19), (28, 30, -13), o(.1), up=o(.1) + bolts(y=2, pitch=4), east=hinge, west=hinge)

    def cheek(f):
        for j in range(f.h):
            y = 23 - j - .5                                      # above the lips, plus 9
            hi = 11 if y > 18 else 3 + 8 * (y - 9) / 9
            lo = 0 if y > 19 else (19 - y) * .13
            for i in range(f.w):
                q = abs(i + .5 - 11)
                if lo <= q <= hi:
                    f.set(i, j, T("orange", .3 - .9 * (j == 2)) if j < 3 else T("steel", .9 if hi - q < 1.5 else -2.2 if q - lo < 1 and y < 20 else -.2))
    c = Paint(cheek)
    for x in (4, 27):
        a.box((x, 11, -27), (x + 1, 25, -5), None, east=c, west=c, solid=False)
    up = fill("steel", 0) + shade(0, 0, 40, 1, .8) + Paint(lambda f: [add(f, i, j, -1.1) for i in (5, 11, 17) for j in range(f.h)] and None)
    lip = fill("steel", 1.3) + Paint(lambda f: [f.rect(i, 0, 2, 3, T("stainless", 1)) for i in range(2, f.w, 5)] and None)
    dark = fill("steel", -1.6)
    for s in (-1, 1):
        inn = "north" if s > 0 else "south"
        z = -16 + 10 * s
        a.box((5, 19, z - 1), (27, 25, z + 1), up, **{inn: dark}, only=("north", "south", "up"), solid=False)
        b = bare(strut(a, "x", (5, 27), (11, -16 + 3 * s), (20.5, -16 + 10.5 * s), Paint(lambda f: (lip(f), f.px.reverse())[0]), 2), "north", "south")
        b.paint[inn] = dark
    return m


def stack():
    m, a = frame("stack-inserter")
    o = lambda d=0: fill("orange", d)                            # noqa: E731
    pk = fill("graphite", 1.2)
    side = pk + louvre(2, 3, 6, 5) + box(0, -1, 22, 2, "stainless", 0)
    a.box((6, 13, 20), (26, 24, 30), pk, east=side, west=side,
          south=pk + bars(4, 2, 2, 2, 6, 1) + light(15, 3, 3, 2, "go", 0) + box(0, -1, 22, 2, "stainless", 0))
    hcyl(a, "x", (26, 25), 4, 5, 27, lambda i: ("stainless", -1.4 if i in (5, 16) else 0), (fill("stainless", -.6) + pin(4, 4, 2.6, "graphite", 1),) * 2, under=False)   # vacuum receiver
    cheeks(a, (9, 20))
    foot, elbow = (24, 16), (42, -6)
    boom = o(.15) + shade(2, 0, 1, 40, -1) + shade(5, 0, 1, 40, .5) + bands(4, 5, 3, 1)
    bare(strut(a, "x", (13, 19), foot, elbow, boom, 7), *SIDES4)
    ram(a, 14, 18, (16, 9), (33, 4), .5, 4)
    kn, eye = fill("graphite", 1.4), fill("graphite", 1.4) + pin(4, 4, 3, "stainless", 0)
    a.box((11, 38, -10), (21, 46, -2), kn, east=eye, west=eye, solid=False, rot=("x", 40, (16, 42, -6)))
    st = fill("stainless", -.4) + shade(2, 0, 1, 40, -.8)
    bare(strut(a, "x", (14, 18), (28, -16), (44, -5), st, 5), *SIDES4)
    rod = fill("stainless", .8)                                  # levelling rods: they keep the platen flat
    bare(strut(a, "x", (15, 17), (28, 20), (47, -3), rod, 2), *SIDES4)
    bare(strut(a, "x", (15, 17), (28, -22), (46, -10), rod, 2), *SIDES4)
    bare(strut(a, "x", (12, 13), (28, 18), (41, -3), fill("rubber", .7), 2), "west", "south", "north")      # vacuum hose
    eye = o(.1) + pin(6, 3, 2.6, "stainless", 0)
    a.box((12, 23, -24), (20, 29, -12), o(.1), east=eye, west=eye)
    # the hand: a flat platen on black foam, a squaring comb down each side
    pl = fill("stainless", -.2)
    lines = Paint(lambda f: [f.rect(x, y, w, h, T("graphite", .8)) for x, y, w, h in ((4, 3, 1, 18), (19, 3, 1, 18), (4, 11, 16, 1))] and None)
    a.box((4, 20, -28), (28, 23, -4), pl + bolts(y=1, pitch=4), up=pl + lines)
    bare(a.box((5, 17, -27), (27, 20, -5), fill("rubber", .4)), "down", *SIDES4)

    def comb(f):
        f.rect(0, 0, f.w, 5, T("orange", .1))
        for q in range(0, f.w, 5):
            f.rect(q, 5, 3, f.h - 5, T("stainless", .5))
    for x in (3, 28):
        a.box((x, 13, -25), (x + 1, 23, -7), None, east=Paint(comb), west=Paint(comb), up=o(.4), solid=False,
              north=o(.1) + box(0, -1, 1, 5, "stainless", .5), south=o(.1) + box(0, -1, 1, 5, "stainless", .5))
    return m


def models():
    return [bulk(), stack()]

"""The supporting eight (less the express belt and fast handler, which live
with their families): power, storage, fluids, beacon. The base's designs, at
the front row's standard but with fewer fittings."""
from kit import Model, anim
from kit.paint import Paint, emit, hash_, rect
from fit import (ALL5, EW, NS, climb, deckplate, drum, floodlight, handwheel, jbox, lug, motor, rail, slab, tray, valve)
from painters import (T, bars, beam, boltrow, brushed, chequer, concrete, conduit, disc, door, fan, finned, flat, gauge, grating, lamp, louvre,
                      mesh, plateplate, px, rows, sign, weld, words)


def model(name, fp, key="none", **kw):
    return Model(name, fp, key, res=32, contact=0, **kw)


def grain(d=0):
    return Paint(lambda f: [f.set(x, y, T("timber", d + (0, -1, 0, 1)[hash_(x, y // 13, f.w, 2) % 4])) for y in range(f.h) for x in range(f.w)])


def insulator(b, x, y, z, h=6, r=2, n=8):
    b.box((x - r, y, z - r), (x + r, y + h, z + r), rows("porcelain", (1, -1)), up=flat("copper", 1))


def pole():
    m = model("small-electric-pole", (1, 1))
    b = m.part("body")
    b.box((9, 0, 9), (23, 2, 23), flat("concrete", -1), up=concrete(0))
    drum(b, (16, 2, 16), 3, 86, grain(), n=8, cap=disc("timber", 0))
    b.box((2, 74, 18), (30, 78, 21), grain(1), only=ALL5 + ("down",))
    for s in (1, -1):
        b.box((16 + s * 6 - 1, 64, 19), (16 + s * 6, 76, 20), flat("galv", -1), rot=("z", -s * 40, (16 + s * 6, 70, 19)), only=NS + EW)
    for x in (4, 16, 28):
        insulator(b, x, 78 if x != 16 else 88, 20 if x != 16 else 16)
    b.box((13, 30, 19), (19, 42, 20), flat("alu", 0), south=flat("alu", 0) + bars(1, "ink", x=1, y=1, w=2, h=5) + px(1, 8, "safety", 1, 4, 3), only=("south", "east", "west", "up"))
    b.box((12, 42, 15), (20, 43, 17), flat("steel", 0), only=("up", "south", "north")), b.box((12, 52, 15), (20, 53, 17), flat("steel", 0), only=("up", "south", "north"))
    return m


def substation():
    m = model("substation", (2, 2))
    b = m.part("body")
    slab(b, 1, 1, 63, 63, 3, [(4, 4), (59, 4), (4, 59), (59, 59)])
    k = flat("kiosk")
    b.box((14, 3, 14), (50, 6, 46), beam("charcoal", 0))
    front = k + weld("v", 9) + weld("v", 22) + plateplate(11, 6, 9, 6) + sign(2, 8) + gauge(25, 6, 4)
    b.box((16, 6, 16), (48, 42, 44), k, south=front, north=k + weld("v", 10) + weld("v", 21))
    b.box((14, 42, 14), (50, 45, 46), flat("kiosk", 1), side=flat("kiosk", 0) + boltrow(1, 1, 12, 4))
    fins = Paint(lambda f: [f.rect(x, 0, 1, f.h, T("kiosk", (1, -1, -3)[x % 3])) for x in range(f.w)])                    # radiator banks and their headers
    for x0, x1 in ((5, 14), (50, 59)):
        b.box((x0, 12, 16), (x1, 38, 44), k, up=Paint(lambda f: [f.rect(0, y, f.w, 1, T("kiosk", (1, 0, -3)[y % 3])) for y in range(f.h)]), east=fins, west=fins)
    for x in ((14, 16), (48, 50)):
        b.box((x[0], 34, 20), (x[1], 37, 40), flat("kiosk", -1)), b.box((x[0], 13, 20), (x[1], 16, 40), flat("kiosk", -1))
    drum(b, (18, 55, 20), 6, 28, k + weld("v", 9), axis="x", cap=disc("kiosk", 0, rim=1, bolts=6), cap2=disc("kiosk", 0, rim=1, bolts=6), n=8)       # conservator
    b.box((22, 45, 18), (24, 50, 22), flat("charcoal")), b.box((40, 45, 18), (42, 50, 22), flat("charcoal"))
    for x in (22, 32, 42):
        drum(b, (x, 45, 36), 3, 14, rows("porcelain", (1, 1, -2)), n=8, cap=disc("copper", 1), core=False)
        b.box((x - 1, 59, 35), (x + 1, 62, 37), flat("copper", 0))
    b.box((30, 45, 28), (34, 88, 31), flat("galv", 0), south=flat("galv", 0) + px(0, 8, "galv", -1, 4, 1) + px(0, 24, "galv", -1, 4, 1))                   # take-off gantry
    b.box((10, 84, 28), (54, 88, 31), flat("galv", 1), only=ALL5 + ("down",))
    for x in (13, 32, 51):
        insulator(b, x, 88, 30, 8)
    for x in (22, 42):
        b.box((x, 60, 35), (x + 1, 86, 36), flat("copper", -1), rot=("z", 18 if x < 32 else -18, (x + .5, 60, 35.5)), only=NS + EW, solid=False)
    b.box((20, 3, 47), (32, 31, 56), flat("kiosk", 1), south=flat("kiosk", 1) + door(1, 1, 10, 25, vent=1) + lamp(4, 11, "go"), east=flat("kiosk", 1) + louvre(2, 4, 5, 9))    # marshalling cabinet
    b.box((24, 31, 46), (26, 42, 48), flat("galv", 0), only=NS + EW)
    rail(b, (36, 60), (60, 60), 3, h=13)
    lug(b, 15, 45, 15), lug(b, 45, 45, 45)
    return m


def chest():
    m = model("steel-chest", (1, 1))
    b = m.part("body")
    for x in (4, 22):
        b.box((x, 0, 3), (x + 6, 3, 29), flat("charcoal", 0), only=NS + EW)                                        # fork runners
    corr = flat("steel", 0) + Paint(lambda f: [f.step(x, y, (0, 1, 0, -1)[x // 2 % 4]) for x in range(f.w) for y in range(2, f.h - 2)])
    b.box((4, 3, 4), (28, 24, 28), corr, south=corr + px(8, 5, "steel", 0, 8, 8) + plateplate(9, 7, 6, 4))
    for x in (3, 26):
        for z in (3, 26):
            b.box((x, 3, z), (x + 3, 27, z + 3), flat("charcoal", 1))
    b.box((3, 24, 3), (29, 28, 29), flat("steel", 0), side=flat("steel", 1), up=flat("steel", 0) + weld("v", 8) + weld("v", 17) + bars(3, "ink", x=5, y=-5, w=3, h=9, gap=2))
    b.box((14, 20, 28), (18, 26, 30), flat("cast", 1), south=flat("cast", 1) + px(1, 3, "steel", 2, 2, 2))
    for x in (4, 26):
        lug(b, x - (x > 9) * 2, 28, 15)
    return m


def cladding(f):
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("alu", 0))
    L = max(f.w, f.h)
    for k in range(15, L, 16):                                                                                   # jacket lap, with its strap
        for i in range(min(f.w, f.h)):
            f.step(*((k, i) if f.w > f.h else (i, k)), -1)


def flange(p, c, axis, inner):
    drum(p, c, 8, 2, rim=False, side=flat("steel", -1), axis=axis, n=8, core=False, under=False, **{inner: disc("steel", 0, bolts=8)})


def pipe():
    m = model("pipe", (1, 1), "pipe")
    J = Paint(cladding)
    for name, codes, ax in (("run_ns", [5, 1, 4], "z"), ("run_ew", [10, 2, 8], "x")):
        p = m.part(name, shapes=codes)
        c = (16, 12, 0) if ax == "z" else (0, 12, 16)
        drum(p, c, 6, 32, J, axis=ax, n=8, under=False)
        lo, hi = ((10, 0, 13), (22, 7, 19)) if ax == "z" else ((13, 0, 10), (19, 7, 22))
        p.box(lo, hi, flat("concrete", -1), only=ALL5)
    others = [c for c in range(16) if c not in (5, 1, 4, 10, 2, 8)]
    p = m.part("fitting", shapes=others)
    drum(p, (16, 5, 16), 7, 14, flat("alu", -1), n=8, cap=disc("alu", 0, rim=1), core=False)
    p.box((11, 0, 11), (21, 5, 21), flat("concrete", -1), only=NS + EW)
    for side, bit, ax, a, f in (("north", 1, "z", 0, 0), ("south", 4, "z", 16, 30), ("west", 8, "x", 0, 0), ("east", 2, "x", 16, 30)):
        with_ = [c for c in range(16) if c & bit]
        q = m.part("arm_" + side, shapes=[c for c in with_ if c in others])
        drum(q, (16, 12, a) if ax == "z" else (a, 12, 16), 6, 16, J, axis=ax, n=8, under=False, core=False)
        flange(m.part("flange_" + side, shapes=with_), (16, 12, f) if ax == "z" else (f, 12, 16), ax, "cap" if a == 0 else "cap2")
    return m


def tank():
    m = model("storage-tank", (3, 3), pose={"progress": .6})
    b = m.part("body")
    slab(b, 1, 1, 95, 95, 4)
    shell = flat("alu") + Paint(lambda f: [(f.step(x, y, -1), f.step(x, y + 1, 1)) for y in (16, 31, 46) for x in range(f.w)]) + px(0, -3, "charcoal", 0, 99, 3)
    shell += Paint(lambda f: [f.step(12 if (y // 15) % 2 else 5, y, -1) for y in range(f.h - 3)])
    drum(b, (48, 4, 48), 43, 62, shell)
    drum(b, (48, 66, 48), 44, 2, flat("alu", 1), cap=disc("alu", 0, rim=1, spokes=0))
    lap = disc("alu", 1) + Paint(lambda f: [f.step(x, y, -1) for y in range(f.h) for x in range(f.w) if (x - f.w // 2) % 14 == 0 or (y - f.h // 2) % 26 == 0])
    drum(b, (48, 68, 48), 32, 2, flat("alu", 0), cap=lap), drum(b, (48, 70, 48), 15, 2, flat("alu", 0), cap=disc("alu", 1, bolts=16))
    drum(b, (48, 72, 48), 4, 7, flat("alu", -1), n=8, cap=disc("charcoal", 1))
    b.box((62, 68, 60), (72, 72, 70), flat("charcoal", 1), up=chequer("charcoal", 1))
    # stair side, south: caged ladder, gauge board, handrail arc, manway
    climb(b, 30, 86, 4, 68, "south", caged=False)
    b.box((29, 66, 80), (39, 68, 88), grating("galv"))
    rail(b, (39, 86), (57, 86), 68, h=14), rail(b, (14, 74), (29, 86), 68) if False else None
    b.box((47, 12, 91), (53, 62, 93), flat("stencil", 0), south=flat("stencil", 1) + Paint(lambda f: [f.rect(3 if y % 10 else 1, y, 2 if y % 10 else 4, 1, T("ink")) for y in range(4, f.h, 5)]))
    drum(b, (62, 20, 88), 7, 4, flat("alu", -1), axis="z", n=8, core=False, cap=disc("steel", 0, rim=1, bolts=8))
    for c, ax, wheel in (((16, 12, 0), "z", (16, 24, 8)), ((80, 12, 76), "z", (80, 24, 88)), ((0, 12, 16), "x", (8, 24, 16)), ((76, 12, 80), "x", (88, 24, 80))):
        drum(b, c, 6, 20, flat("alu", -1), axis=ax, n=8, core=False)
        e = list(c)
        i = "xyz".index(ax)
        e[i] = 0 if c[i] == 0 else 94
        drum(b, tuple(e), 8, 2, rim=False, side=flat("steel", 0), axis=ax, n=8, core=False, cap=disc("steel", 0, bolts=8), cap2=disc("steel", 0, bolts=8))
    for x, z in ((16, 8), (80, 88)):
        b.box((x - 4, 6, z - 3), (x + 4, 20, z + 3), flat("cast", 1)), handwheel(b, (x, 24, z), "up", 4)
        b.box((x, 20, z), (x + 1, 24, z + 1), flat("steel", 1), only=NS + EW)
    g = m.part("gauge", anim=anim("slide", (0, 0, 0), (0, 1, 0), "progress", scale=40))
    g.box((45, 13, 93), (55, 16, 95), flat("signal", 1))
    return m


def beacon():
    m = model("beacon", (3, 3))
    b = m.part("body")
    r = flat("radome")
    b.box((2, 0, 2), (94, 2, 94), flat("charcoal", -2)), b.box((1, 2, 1), (95, 4, 95), flat("concrete", 0), up=concrete(1))
    seam = lambda *xs: r + Paint(lambda f: [(f.step(x, y, -2), f.step(x + 1, y, 1)) for x in xs for y in range(f.h)])      # noqa: E731
    leds = Paint(lambda f: [f.set(x, 9, (("go", "go", "screen", "go", "amber")[x // 3 % 5], 0, 1)) for x in range(8, 38, 3)])
    b.box((9, 4, 12), (87, 8, 84), flat("charcoal", 0))
    b.box((8, 8, 11), (88, 42, 85), r, south=seam(26, 52) + px(6, 7, "ink", 0, 34, 5) + leds + door(58, 1, 14, 32), east=seam(24, 49) + louvre(4, 8, 16, 14) + louvre(54, 8, 16, 14),
          north=seam(26, 52) + louvre(6, 8, 16, 14), west=seam(24, 49))
    b.box((7, 42, 10), (89, 44, 86), brushed(1, True), up=flat("radome", 0) + weld("v", 27) + weld("v", 54))
    for q in (((8, 11), (88, 11)), ((8, 12), (8, 85)), ((8, 85), (88, 85)), ((87, 34), (87, 85))):
        rail(b, *q, 44, "stainless", 20, None, d=1, h=15)
    climb(b, 89, 22, 4, 44, "east", "stainless")
    # pedestal, waveguide, two condensers, whip aerials
    drum(b, (48, 44, 48), 17, 4, flat("charcoal", 1), cap=disc("charcoal", 1, rim=2, bolts=16))
    drum(b, (48, 48, 48), 11, 20, brushed(0) + weld("h", 9), cap=disc("stainless", 0))
    for x, z in ((14, 62), (66, 62)):
        b.box((x, 44, z), (x + 18, 56, z + 18), flat("graphite", 1), side=flat("graphite", 1) + louvre(2, 2, 14, 8), up=flat("graphite", 1) + rect(2, 2, 14, 14, "ink", 0))
        f = m.part("fan%d" % x, anim=anim("spin", (x + 9, 0, z + 9), (0, 1, 0), "work", scale=300))
        f.box((x + 2, 56, z + 2), (x + 16, 57, z + 16), fan("galv", 1), only=("up",))
    b.box((14, 44, 16), (30, 58, 28), flat("radome", 1), south=flat("radome", 0) + door(2, 1, 12, 12))
    b.box((30, 46, 20), (48, 49, 23), brushed(0), only=ALL5), b.box((46, 46, 23), (49, 49, 36), brushed(0), only=ALL5)
    b.box((78, 44, 16), (79, 92, 17), flat("steel", 1), only=NS + EW), b.box((72, 44, 16), (73, 76, 17), flat("steel", 1), only=NS + EW)
    # scanner: a braced, open-mesh reflector in five facets, feed horn, balance arm
    s = m.part("scanner", anim=anim("spin", (48, 0, 48), (0, 1, 0), "work", scale=60))
    drum(s, (48, 68, 48), 8, 6, flat("graphite", 1), cap=disc("graphite", 1), core=False)
    s.box((44, 74, 44), (52, 82, 52), flat("graphite", 1))

    def net(m1):
        def fn(f):
            for y in range(f.h):
                for x in range(f.w):
                    e = y in (0, 1, f.h - 2, f.h - 1) or x < 2 or x >= f.w - 2
                    f.set(x, y, T(m1, 0) if e or y % 3 == 0 else T(m1, -1) if x % 6 == 0 else None)
        return Paint(fn)
    import math
    x, z, hd = 48.0, 40.0, 0.0
    W = 18
    for i, off in enumerate((0, 1, 2)):
        pass
    for sgn in (-1, 1):
        px_, pz_ = 48 + sgn * 9, 40
        for k, a in ((1, 16), (2, 32)):
            # facet hinged on the previous one's edge, swept toward the horn
            lo = (round(px_), 70, round(pz_)) if sgn > 0 else (round(px_) - W, 70, round(pz_))
            s.box(lo, (lo[0] + W, 94, lo[2] + 1), net("orange" if k == 1 else "stencil"), up=flat("orange" if k == 1 else "stencil", 0), rot=("y", sgn * a, (px_, 82, pz_)), only=NS + ("up",), solid=False)
            c_, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
            px_, pz_ = px_ + sgn * W * c_, pz_ - W * s_
    s.box((39, 70, 40), (57, 94, 41), net("stencil"), up=flat("stencil", 0), only=NS + ("up",), solid=False)
    s.box((24, 80, 41), (72, 83, 44), flat("graphite", 1)), s.box((46, 74, 41), (50, 92, 44), flat("graphite", 1))
    s.box((47, 70, 14), (49, 72, 44), flat("steel", 0), rot=("x", 8, (48, 71, 44)))
    s.box((44, 72, 10), (52, 78, 16), flat("graphite", 1), south=flat("ink"))
    s.box((45, 75, 52), (51, 81, 66), flat("graphite", 0))
    m.part("lamp").box((78, 92, 16), (80, 95, 18), flat("red"), glow=True)
    return m


def models():
    return [pole(), substation(), chest(), pipe(), tank(), beacon()]

"""Pole, substation, chest, pipe, tank and beacon."""
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, bolts, box, brushed, door, fill, h01, hazard, hseam, light, louvre, plate, porcelain, ribs, run, shade,
                      slots, smudge, text, timber, vseam)
from shapes import bolt_heads, handrail, hcyl, ladder_at, lamp, pipe as run_pipe, slab, slope, strut, vcyl


def pole():
    m = Model("small-electric-pole", (1, 1), "none", res=32, contact=0)
    m.attach = {"wire": [16, 102, 16]}
    b = m.part("body")
    b.box((10, 0, 10), (22, 3, 22), fill("concrete", 0))
    vcyl(b, (16, 16), 3, 3, 98, timber() + box(0, 30, 16, 2, "galv", -.5) + shade(0, 84, 16, 11, -1) + box(6, 50, 4, 5, "steel", -.4) + bars(1, 7, 57, 2, 4), fill("timber", -.5), n=8)
    b.box((3, 84, 19), (29, 88, 22), timber("h") + bolts(y=1, pitch=22, start=2), up=fill("timber", .6))
    for s, x in ((1, 6), (-1, 26)):
        strut(b, "z", (20, 21), (72, 16 + 2 * -s), (84, x), fill("galv", -.8), 1)
    for x in (4, 25):
        b.box((x, 88, 19), (x + 3, 96, 22), porcelain(), up=fill("copper", 0))
    b.box((14, 98, 14), (18, 105, 18), porcelain(), up=fill("copper", 0))
    return m


def substation():
    m = Model("substation", (2, 2), "none", res=32, contact=0)
    m.attach = {"wire": [32, 100, 28]}
    b = m.part("body")
    slab(b, 1, 1, 63, 63)
    k = fill("kiosk", .1)
    s = k + hseam(4) + vseam(18) + run(9, 5, 18) + run(27, 5, 14)
    b.box((14, 6, 18), (50, 44, 46), s, south=s + plate(5, 9) + box(24, 9, 5, 5, "safety", 1) + box(26, 10, 1, 3, "ink") + bars(1, -5, 20, 3, 8)), b.box((12, 4, 16), (52, 7, 48), fill("char", 0))
    b.box((12, 43, 16), (52, 46, 48), k + bolts(y=1, pitch=4), up=fill("kiosk", .3) + bolts(y=1, pitch=4))
    for z in range(19, 46, 5):                                   # radiator panels
        for x0, x1 in ((3, 14), (50, 61)):
            b.box((x0, 9, z), (x1, 40, z + 2), fill("kiosk", -.1) + shade(0, 0, 12, 2, .6))
    for x in (4, 50):
        b.box((x, 36, 18), (x + 10, 39, 47), fill("kiosk", .2))
    hcyl(b, "x", (57, 20), 5, 14, 46, lambda a: ("kiosk", -1.2 if a in (6, 25) else .2), (k, k + box(3, 3, 4, 4, "glass", 1)), n=8)
    b.box((20, 46, 17), (23, 53, 23), fill("char", 0)), b.box((38, 46, 17), (41, 53, 23), fill("char", 0))
    for x in (19, 32, 45):
        b.box((x - 2, 46, 36), (x + 2, 62, 40), porcelain(), up=fill("copper", .2))
        b.box((x - 2, 91, 26), (x + 2, 99, 30), porcelain(), up=fill("copper", .2))
        b.box((x, 62, 37), (x + 1, 87, 38), fill("copper", -.8))
    b.box((30, 46, 26), (34, 87, 30), fill("galv", -.6) + bolts(x=1, pitch=8))
    b.box((14, 87, 26), (50, 91, 30), fill("galv", -.4) + bolts(y=1, pitch=6))
    cab = fill("kiosk", .4)
    b.box((24, 4, 48), (40, 28, 56), cab, south=cab + door(1, 2, 14, 20) + light(4, 5, 2, 1, "go", 0), up=fill("kiosk", .4))
    lamp(b, (30, 85, 30), (34, 87, 33))
    return m


def chest():
    m = Model("steel-chest", (1, 1), "none", res=32, contact=0)
    b = m.part("body")
    for x in (4, 22):
        b.box((x, 0, 3), (x + 6, 4, 29), fill("char", -.4))
    s = fill("steel", -1) + ribs(6, 2, .9, start=3)
    b.box((4, 4, 4), (28, 24, 28), s, south=s + box(9, 2, 7, 7, "steel", -.6) + box(11, 4, 3, 4, "char", -1) + run(5, 2, 10), east=s + run(17, 2, 9))
    for x in (3, 25):
        for z in (3, 25):
            b.box((x, 3, z), (x + 4, 25, z + 4), fill("char", .4))
    b.box((2, 24, 2), (30, 28, 30), fill("char", .6) + bolts(y=1, pitch=5), up=fill("steel", -.5) + ribs(7, 2, .5, start=5) + box(0, 0, 28, 3, "char", .6) + box(0, -1, 28, 3, "char", .6) + box(0, 0, 3, 28, "char", .6) + box(-1, 0, 3, 28, "char", .6) + bars(3, 8, 11, 3, 7, 2, "ink", .3))
    return m


def pipe():
    m = Model("pipe", (1, 1), "pipe", res=32, contact=0)
    ns, ew = [5, 1, 4], [10, 2, 8]
    body = lambda a: ("alu", -.9)                                # noqa: E731
    foot = fill("concrete", -.6)

    def run_(p, axis, a0, a1):
        hcyl(p, axis, (12, 16), 6, a0, a1, lambda a: ("alu", -.4 if a % 16 else -1.8), n=8, under=False)
    p = m.part("ns", shapes=ns)
    run_(p, "z", 8, 24), p.box((8, 0, 13), (24, 7, 19), foot)
    p = m.part("ew", shapes=ew)
    run_(p, "x", 8, 24), p.box((13, 0, 8), (19, 7, 24), foot)
    p = m.part("hub", shapes=[c for c in range(16) if c not in ns + ew])
    vcyl(p, (16, 16), 7, 5, 19, fill("steel", -.8) + bolts(y=1, pitch=3) + bolts(y=11, pitch=3), fill("steel", -.4) + bolts(y=3, pitch=4), n=8)
    p.box((11, 0, 11), (21, 5, 21), foot)

    def arm(p, side):
        a0, a1 = (0, 8) if side in ("north", "west") else (24, 32)
        axis = "z" if side in ("north", "south") else "x"
        run_(p, axis, a0, a1)
        f0 = 0 if a0 == 0 else 30
        lo, hi = ((8, 4, f0), (24, 20, f0 + 2)) if axis == "z" else ((f0, 4, 8), (f0 + 2, 20, 24))
        inner = {"north": "south", "south": "north", "west": "east", "east": "west"}[side]
        fl = fill("steel", -1)
        p.box(lo, hi, fl, only=(*(("up", "east", "west") if axis == "z" else ("up", "north", "south")), inner), **{inner: fl + bolts(y=1, pitch=6, start=2) + bolts(y=-3, pitch=6, start=2)}).facet = "lrtb"
    m.connect(None, arm)
    return m


def tank():
    m = Model("storage-tank", (3, 3), "none", res=32, contact=0, pose={"progress": .6})
    b = m.part("body")
    slab(b, 1, 1, 95, 95, 4, 1)
    # shell unrolled: 16 sheets of 18, south at 144
    sh = (fill("alu", -.6) + hseam(3, 17, 31, 45) + vseam(36, 108, 180, 252, y0=4, y1=17) + vseam(0, 72, 144, 216, y0=18, y1=31) + vseam(36, 108, 180, 252, y0=32, y1=45)
          + box(0, 46, 300, 14, "char", 0) + box(0, 0, 300, 2, "char", .5) + bolts(y=57, pitch=7) + text("T1", 176, 21) + sum_([run(x, y, n, w=1 + x % 2) for x, y, n in ((155, 4, 24), (170, 18, 20), (199, 4, 30), (212, 32, 13), (186, 32, 13), (130, 4, 22), (20, 4, 24), (70, 18, 25), (261, 4, 20))]))
    vcyl(b, (48, 48), 44, 4, 64, sh, fill("alu", -.4) + smudge(48, 48, 40, 40, .3))
    vcyl(b, (48, 48), 35, 64, 67, fill("alu", -.7), fill("alu", -.2) + sum_([vseam(17, 35, 53)]) + hseam(22, 46))
    vcyl(b, (48, 48), 15, 67, 70, fill("char", .3) + bolts(y=1, pitch=4), fill("char", .6) + bolts(y=5, pitch=5, start=8))
    vcyl(b, (48, 48), 4, 70, 76, fill("char", .4), fill("char", .6), n=8)
    b.box((70, 67, 50), (80, 71, 60), fill("char", .4), up=fill("char", .6) + box(4, 2, 2, 6, "steel", 0))
    handrail(b, (30, 64, 88), (66, 81, 89))
    ladder_at(b, (36, 4, 93), (45, 80, 94))
    for y in (24, 50):
        b.box((37, y, 91), (38, y + 1, 93), fill("char")), b.box((43, y, 91), (44, y + 1, 93), fill("char"))
    gauge = fill("stencil", 0) + Paint(lambda f: [f.rect(1, y, 5 if y % 10 == 2 else 3, 1, T("ink")) for y in range(2, f.h, 5)] and None)
    b.box((54, 10, 92), (60, 58, 94), fill("char", 0), south=gauge)
    for c, ax, lo, hi, a in (((12, 16), "z", (8, 4, 0), (24, 20, 2), (2, 18)), ((12, 80), "z", (72, 4, 94), (88, 20, 96), (78, 94)),
                             ((12, 16), "x", (0, 4, 8), (2, 20, 24), (2, 18)), ((12, 80), "x", (94, 4, 72), (96, 20, 88), (78, 94))):
        hcyl(b, ax, c, 6, *a, lambda q: ("steel", -.8), n=8)
        b.box(lo, hi, fill("steel", -.8) + bolts(y=1, pitch=6, d=1.5) + bolts(y=-3, pitch=6, d=1.5))
    g = m.part("gauge", anim=anim("slide", (0, 0, 0), (0, 1, 0), "progress", scale=40))
    g.box((52, 11, 94), (62, 14, 95), fill("orange", 1))
    return m


def sum_(ps):
    out = ps[0]
    for p in ps[1:]:
        out = out + p
    return out


def beacon():
    m = Model("beacon", (3, 3), "none", res=32, contact=0, pose={"work": .4})
    b = m.part("body")
    gr = fill("graphite", 1)
    b.box((2, 0, 2), (94, 5, 94), gr + shade(0, -1, 92, 2, -1.2), up=gr + vseam(30, 61) + hseam(30, 61))
    C = (48, 48)
    r = fill("radome", 0)
    # eight-sided shelter: unrolled 272, south at 136
    vcyl(b, C, 41, 5, 10, fill("graphite", 0), n=8)
    vcyl(b, C, 39, 10, 20, r + slots((0,) * 15 + (-1.4, .5), "v"), n=8)
    vcyl(b, C, 39, 22, 34, r + slots((0,) * 15 + (-1.4, .5), "v"), n=8)
    vcyl(b, C, 39, 20, 22, Paint(lambda f: [f.set(x, y, ("cold", 5, 1) if x % 16 not in (0, 15) else ("graphite", 1)) for y in range(f.h) for x in range(f.w)] and None), n=8)
    vcyl(b, C, 41, 34, 38, brushed(-.4, "h"), r + shade(0, 0, 90, 90, 0) + slots((0,) * 19 + (-1.3,), "v"), n=8, down=("graphite", 0))
    vcyl(b, C, 27, 38, 43, gr + slots((.6, .6, -1)), gr, n=8)
    vcyl(b, C, 12, 43, 76, brushed(-.2) + hseam(8, 24), n=8)
    vcyl(b, C, 15, 74, 78, gr, gr, down=("graphite", -1)), vcyl(b, C, 13, 78, 79, Paint(lambda f: f.rect(0, 0, f.w, f.h, ("cold", 5, 1))), n=16)
    for x, z in ((18, 40), (66, 40)):
        b.box((x, 38, z), (x + 12, 50, z + 16), gr + louvre(1, 2, 10, 8), up=gr + slots((.5, -1.4)))
    b.box((40, 5, 86), (56, 33, 90), brushed(-.7), south=brushed(-.7) + door(1, 1, 14, 26) + light(6, 0, 4, 1, "go", 0))
    s = m.part("scanner", anim=anim("spin", (48, 0, 48), (0, 1, 0), "work", scale=30))

    def face(f):
        """An array of cells in a frame, with obstruction bands at both ends."""
        for y in range(f.h):
            for x in range(f.w):
                e = min(x, f.w - 1 - x)
                f.set(x, y, T("orange", .3) if 3 <= e < 9 else T("radome", 1) if e < 3 or 9 <= e < 15 else T("graphite", (-1 if x % 6 == 0 or y % 6 == 0 else 1)))
        for y in range(3, f.h, 6):
            for x in range(21, f.w - 18, 12):
                f.set(x, y, ("cold", 5, 1))
    rim = fill("radome", 1)
    s.box((8, 83, 44), (88, 109, 47), rim, south=Paint(face), north=fill("radome", -1) + ribs(8, 2, .8))
    s.box((8, 83, 49), (88, 109, 52), rim, north=Paint(face), south=Paint(face))
    s.box((40, 79, 40), (56, 87, 56), gr), s.box((44, 87, 42), (52, 106, 54), brushed(-.6))
    s.box((47, 109, 47), (49, 113, 49), gr)
    m.part("lamp", parent="scanner").box((46, 113, 46), (50, 116, 50), Paint(lambda f: f.rect(0, 0, f.w, f.h, ("red", 0))), glow=True)
    return m


def models():
    return [pole(), substation(), chest(), pipe(), tank(), beacon()]

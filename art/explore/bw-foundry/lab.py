"""Lab: the containment gallery. A sealed steel cell seen through a raised gallery
of works glazing, carried on welded portal legs over a shielded base; canister
filters and one tall exhaust stack above. The newest building the works has made."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, bead, bolts, box, brushed, door, fan, fill, grate, hazard, hseam, ladder, light, louvre, maker, recess, ribs, sash,
                      shade, slots, vseam)
from shapes import hcyl, hoop, ladder_at, lamp, lathe, pipe, ring, slab, strut, vcyl

W = fill("white", .1)


def cell(n):
    """The cell's wall: thick plate, heavy round ports with bolted rings, glove ports under them."""
    def fn(f):
        (brushed(.1) + hseam(2, -4))(f)
        p = f.w / n
        for k in range(n):
            cx, cy = p * (k + .5), 13
            for y in range(f.h):
                for x in range(f.w):
                    dx, dy = x + .5 - cx, y + .5 - cy
                    r = math.hypot(dx, dy)
                    if r < 5.6:
                        f.set(x, y, ("cold", 6 if dy < -1.5 and dx < 2 else 5 if r < 4 else 4, 1))
                    elif r < 8.4:
                        a = (math.atan2(dy, dx) / math.tau * 10) % 1
                        f.set(x, y, T("steel", 2.2 if a < .3 and 6.4 < r < 7.8 else -.6 if r < 6.6 else .4))
                    elif r < 9.4:
                        add(f, x, y, -1.2)
            for gx in (int(cx) - 7, int(cx) + 3):
                f.rect(gx, 24, 4, 4, T("graphite", 0)), f.rect(gx, 24, 4, 1, T("graphite", 2))
            if k:
                for y in range(f.h):
                    add(f, int(p * k), y, -1.5), add(f, int(p * k) + 1, y, .6)
    return Paint(fn)


def desk(f):
    fill("graphite", 1)(f)
    f.rect(1, 1, f.w - 2, f.h - 2, ("cold", 1, 1))
    for y in range(2, f.h - 1, 2):
        for x in range(2, f.w - 2):
            if (x * 7 + y * 13) % 5 < 3:
                f.set(x, y, ("cold", 4 + (x + y) % 2, 1))


def lab():
    m = Model("lab", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    slab(b, 1, 1, 95, 95, 4, 1)
    # shielded base: one pour, set back; a steel door, a hatch and an air inlet
    c = fill("white", -.6) + vseam(24, 48)
    b.box((13, 4, 13), (83, 42, 83), c, south=c + door(46, 7, 17, 31) + light(50, 3, 9, 2, "go", 0) + recess(6, 10, 26, 26, "white", 0) + hseam(22) + hazard(6, 34, 26, 3), east=c + louvre(8, 10, 24, 12) + door(44, 14, 14, 20) + maker("LAB", 12, 25),
          west=c + louvre(8, 10, 24, 12) + louvre(40, 10, 24, 12), north=c + door(12, 7, 17, 31))
    # portal legs: heavy, plated, with knees under the gallery
    leg = W + vseam(3, 7) + hseam(4)
    for x in (4, 82):
        for z in (4, 82):
            b.box((x, 4, z), (x + 10, 42, z + 10), leg), b.box((x - 1, 4, z - 1), (x + 11, 7, z + 11), fill("graphite", 1) + bolts(y=1, pitch=8, start=2))
    for x in (4, 87):
        strut(b, "x", (x, x + 5), (25, 84), (44, 65), W, 5), strut(b, "x", (x, x + 5), (25, 12), (44, 31), W, 5)
    for z in (4, 87):
        strut(b, "z", (z, z + 5), (25, 84), (44, 65), W, 5), strut(b, "z", (z, z + 5), (25, 12), (44, 31), W, 5)
    # gallery floor: a deep plate girder with stiffeners, grated within
    g = W + hseam(2) + ribs(23, 1, .7, start=11)
    b.box((2, 42, 2), (94, 50, 94), g, up=fill("white", -.9) + slots((0, 0, 0, -.8)), down=fill("white", -1) + light(None, 80, 40, 3, "cold", 6))
    w = W + vseam(23, 46, 69) + hseam(18)
    back = Paint(lambda f: [f.set(x, y, ("cold", 4 if y < 6 else 3, 1) if x % 23 else T("white", -.5)) for y in range(f.h) for x in range(f.w)] and None)
    b.box((2, 50, 2), (94, 84, 11), w, north=w + louvre(28, 8, 14, 9) + louvre(51, 8, 14, 9), south=back)
    b.box((2, 50, 11), (11, 84, 94), w, west=w + louvre(28, 8, 14, 9) + louvre(51, 8, 14, 9), east=back)
    b.box((11, 50, 11), (73, 84, 73), brushed(.1), south=cell(3), east=cell(3))
    b.box((11, 50, 73), (75, 53, 75), fill("graphite", 1)), b.box((73, 50, 11), (75, 53, 73), fill("graphite", 1))
    b.box((89, 50, 89), (94, 84, 94), W)
    for lo, hi, d in (((11, 50, 92), (89, 84, 93), "south"), ((92, 50, 11), (93, 84, 89), "east")):
        b.box(lo, hi, None, only=(d,), solid=False, **{d: sash(13, 16)}).raw = True
    for x in (18, 54):                                          # gallery desks
        b.box((x, 50, 81), (x + 16, 60, 89), W, up=fill("graphite", 1)), b.box((x + 1, 60, 85), (x + 15, 68, 87), fill("graphite", 1), south=Paint(desk), north=Paint(desk))
    for z in (20, 54):
        b.box((82, 50, z), (89, 72, z + 15), fill("graphite", 1), east=fill("graphite", 1) + hseam(6, 13) + light(3, 2, 9, 2, "cold", 5) + light(3, 9, 5, 1, "go", 0) + light(3, 16, 7, 1, "cold", 4))
    # roof: an edge girder with the light line under it
    e = W + hseam(-2) + bolts(y=3, pitch=8, d=.7)
    b.box((1, 84, 1), (95, 92, 95), e, up=W + vseam(47) + hseam(47), down=Paint(lambda f: f.rect(0, 0, f.w, f.h, ("cold", 5, 1))))
    # filters: four big canisters on a header, the stack beside them
    b.box((8, 92, 14), (62, 98, 66), brushed(-.6), up=brushed(-.4) + slots((0,) * 12 + (-1.2,)))
    for x in (22, 48):
        for z in (27, 53):
            lathe(b, (x, z), [(11, 98), (11, 111), (7, 115)], 12, [W + hseam(3) + bolts(y=8, pitch=4), W], cap=brushed(0) + bolts(y=6, pitch=4), core=False)
    b.box((62, 92, 20), (88, 108, 44), W + hseam(3) + bolts(y=5, pitch=6), up=W + bolts(y=2, pitch=6))
    S = (76, 32)
    lathe(b, S, [(11, 108), (8, 114), (8, 146)], 12, [W, brushed(-.2, "v") + hseam(16) + bolts(y=17, pitch=4)])
    hoop(b, S, 7, 10, 146, 151, fill("orange", .2), fill("graphite", 1), fill("graphite", 0), n=12)
    ring(b, S, 7, 0, 150, fill("oil", -1), n=12)
    hoop(b, S, 7.5, 9.5, 128, 131, brushed(-.8, "h"), brushed(-.6), brushed(-1.8), n=12)
    for p, q in (((128, 32), (92, 68)),):
        strut(b, "x", (75, 77), (92, 62), (128, 40), brushed(-.8), 2)
    ladder_at(b, (72, 108, 41), (80, 146, 42), "stainless", 0)
    lamp(b, (75, 151, 24), (77, 154, 26), "red", 0)
    # chiller, two slow fans
    ch = W + louvre(3, 3, 14, 7) + louvre(23, 3, 14, 7)
    b.box((44, 92, 70), (84, 104, 90), ch, up=W + box(1, 1, 18, 18, "graphite", 0) + box(21, 1, 18, 18, "graphite", 0))
    for i, x in enumerate((54, 74)):
        r = m.part("fan%d" % i, anim=anim("spin", (x, 0, 80), (0, 1, 0), "work", scale=300))
        r.box((x - 9, 104, 71), (x + 9, 105, 89), None, up=fan("stainless", -1.4, 5), solid=False)
    return m


def models():
    return [lab()]

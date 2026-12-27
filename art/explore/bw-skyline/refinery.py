"""Oil refinery: a crude distillation unit. One tapering column with three ring
platforms rules it; the fired heater that feeds it stands in the corner with a
stack of its own, and a pipe rack ties the two together."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, bolts, box, chequer, door, fill, grate, h01, hazard, hseam, light, louvre, noise, plate, ribs, run, shade, slots, smudge,
                      text, vseam)
from shapes import Mirror, beam, handrail, hcyl, ladder_at, lamp, pipe, ring, round_cap, slab, slope, turned, vcyl

G = lambda d=.1: fill("green", d)                                # noqa: E731
K = lambda d=.2: fill("char", d)                                 # noqa: E731


def ring_rail(f):
    W = f.w // 16
    for y in range(f.h):
        for x in range(f.w):
            on = y == 0 or y == f.h // 2 or x % W == 0 or y >= f.h - 2
            f.set(x, y, T("safety", .3 if y == 0 else -.9 if y >= f.h - 2 else -.3) if on else None)


ring_rail = Paint(ring_rail)


def platform(b, c, r, R, y):
    """A ring of grating round a vessel, railed, on brackets."""
    turned(b, (c[0], y, c[1]), [(r - 2, -8), (R, 0), (R, 2)], K(.4) + ribs(9, 1, .5), 16, core=False)
    ring(b, c, R, r - 1, y + 3, K(.9) + grate(), 16)
    turned(b, (c[0], y + 2, c[1]), [(R - .5, 0), (R - .5, 17)], ring_rail, 16, core=False)


def refinery():
    m = Model("oil-refinery", (5, 5), "none", res=32, contact=0, pose={"work": .3})
    b = Mirror(m.part("body"), 160)
    slab(b, 1, 1, 159, 159, 5)
    b.box((8, 5, 8), (152, 6, 152), None, up=fill("concrete", -.7) + vseam(48, 96) + hseam(48, 96) + smudge(40, 50, 44, 44, -1.4) + smudge(110, 112, 40, 36, -1.4), solid=False)
    # the column: green skirt, lagged shell in two drafts, green head
    C = (52, 58)
    skirt = G() + bolts(y=20, pitch=5) + hseam(4) + Paint(lambda f: [f.rect(x, 8, 7, 11, T("oil", -1)) for x in range(2, f.w, f.w // 4)] and None)
    turned(b, (52, 5, 58), [(27, 0), (22, 22)], skirt, 16)
    lag = lambda n: (fill("alu", .1) + sum_([hseam(y) for y in range(8, n, 14)]) + slots((0,) * 9 + (-.7,), "v"))      # noqa: E731
    turned(b, (52, 27, 58), [(21, 0), (21, 62)], lag(62) + run(40, 8, 24) + run(96, 22, 28) + run(110, 36, 20) + bars(2, 87, 30, 2, 9), 16)
    turned(b, (52, 87, 58), [(21, 0), (16, 12)], G(.2) + bolts(y=2, pitch=4) + bolts(y=9, pitch=4), 16)
    turned(b, (52, 99, 58), [(16, 0), (16, 94)], lag(94) + run(30, 8, 34) + run(66, 36, 28) + run(92, 50, 20), 16)
    turned(b, (52, 192, 58), [(17, 0), (17, 20), (12, 27), (4, 30)], G(.2) + bolts(y=-3, pitch=4) + hseam(16) + bars(2, 65, 15, 2, 8), 16)
    vcyl(b, C, 5, 221, 226, K(.5), K(.7), n=8), lamp(b, (50, 227, 56), (54, 230, 60), "red", 0)
    for y, r in ((82, 21), (134, 16), (186, 16)):
        platform(b, C, r, r + 14, y)
    for z, y0, y1 in ((82, 5, 101), (79, 101, 153), (79, 153, 205)):
        ladder_at(b, (47, y0, z), (56, y1, z + 1), "safety", -.4)
    # overhead vapour line: out of the head, over, and all the way down to the drum
    al = "alu"
    hcyl(b, "x", (214, 58), 5, 62, 88, lambda a: (al, -.2 if a % 9 else -1.5), (None, fill(al, -.4)), n=8)
    vcyl(b, (88, 58), 5, 62, 214, fill(al, -.2) + hseam(*range(14, 150, 22)) + run(20, 40, 40), fill(al, 0), n=8)
    for y in (128,):
        b.box((66, y, 56), (84, y + 3, 60), K(.3))
    # fired heater: a cabin of steel on legs over its burners, hipped to a stack
    x0, z0, x1, z1 = 98, 92, 154, 142
    for x in (x0 + 1, x1 - 6):
        for z in (z0 + 1, z1 - 6):
            b.box((x, 5, z), (x + 5, 18, z + 5), K(0))
    s = G() + ribs(14, 2, .7, start=6) + hseam(4, 27) + bolts(y=26, pitch=7)
    peep = Paint(lambda f: [f.rect(x - 1, 33, 6, 5, T("iron", 0)) or f.rect(x, 34, 4, 3, ("fire", 3, 1)) for x in range(10, f.w - 6, 14)] and None)
    hz = s + peep
    b.box((x0, 18, z0), (x1, 62, z1), G(), south=hz + run(21, 6, 20) + run(47, 28, 14), east=hz + bars(2, 20, 9, 3, 10) + run(37, 6, 22), north=hz, west=hz, down=light(0, 0, 99, 99, "fire", 1))
    b.box((x0 - 1, 60, z0 - 1), (x1 + 1, 64, z1 + 1), K(.4) + bolts(y=1, pitch=6))
    slope(b, (x0, z0), (x1, z1), 64, 20, (18, 15), G(.2) + bolts(y=2, pitch=6) + bolts(y=-3, pitch=6))
    Mirror(m.part("burners"), 160).box((x0 + 8, 11, z0 + 8), (x1 - 8, 16, z1 - 8), Paint(lambda f: [f.set(x, y, ("fire", 3 if x % 6 < 3 else 1, 1)) for y in range(f.h) for x in range(f.w)] and None), only=("north", "south", "east", "west"), solid=False)
    H = (126, 117)
    turned(b, (126, 83, 117), [(12, 0), (9, 8), (9, 78)], K(.6) + hseam(18, 38, 58) + run(30, 20, 30) + smudge(50, 0, 80, 18, -1.6) + box(0, 5, 99, 5, "safety", .2), 16)
    turned(b, (126, 160, 117), [(9, 0), (11, 2), (11, 6), (7, 6), (7, 1)], K(.8), 8)
    b.box((118, 162, 109), (134, 163, 125), None, up=round_cap(fill("oil", -1), 8, 8), solid=False)
    platform(b, H, 9, 17, 118)
    ladder_at(b, (122, 84, 127), (130, 136, 128), "safety", -.4)
    # transfer line: heater to column, the fattest pipe on the unit
    hcyl(b, "x", (50, 82), 7, 72, 126, lambda a: (al, -.1 if a % 14 else -1.5), (None, fill(al, -.3)), n=8), vcyl(b, (126, 82), 7, 43, 70, fill(al, -.2) + hseam(9), fill(al, .1), n=8)
    b.box((123, 60, 82), (129, 67, 92), fill(al, -.4))
    # pipe rack across the north, on green portals, feeding every connection
    for x in (10, 80, 146):
        for z in (12, 28):
            b.box((x, 5, z), (x + 4, 42, z + 4), G(.2))
        b.box((x, 38, 12), (x + 4, 42, 32), G(.3))
    b.box((6, 42, 12), (154, 45, 15), G(.2), up=G(.4)), b.box((6, 42, 29), (154, 45, 32), G(.2), up=G(.4))
    for i, (z, w, mm, d) in enumerate(((16, 4, "steel", -.6), (21, 4, "alu", 0), (26, 3, "copper", -.6))):
        b.box((4, 45, z), (156, 45 + w, z + w), fill(mm, d) + vseam(*range(20, 152, 34)), up=fill(mm, d + .4) + vseam(*range(20, 152, 34)))
    # reflux drum lying on the rack's east end; exchangers stacked in the south-west
    hcyl(b, "x", (60, 40), 10, 98, 144, lambda a: ("char", .5) if a in (9, 10, 35, 36) else ("green", .1), (G(), G() + bolts(y=9, pitch=3, start=3)), n=8)
    for x in (105, 131):
        b.box((x, 5, 32), (x + 5, 54, 48), None, north=K(0), south=K(.2) + Paint(lambda f: [f.rect(1, y, 0, 1, T("char", -2)) for y in (9,)] and None), east=K(.1) + holes(), west=K(.1) + holes(), only=("south", "east", "west", "north"))
    pipe(b, [(88, 60, 58), (88, 60, 40), (100, 60, 40)], 7, al, -.2)
    for y in (22, 46):
        hcyl(b, "z", (y, 20), 10, 92, 142, lambda a: ("char", .6) if a in (5, 6, 7, 42, 43, 44) else ("green", .1), (G(), G(.2) + bolts(y=3, pitch=4) + bolts(y=16, pitch=4) + box(7, 7, 6, 6, "steel", -.6)), n=8)
    for z in (100, 128):
        b.box((10, 5, z), (30, 36, z + 5), K(.1))
    pipe(b, [(20, 56, 100), (20, 66, 100), (20, 66, 70), (34, 66, 70)], 5, al, -.3)
    pipe(b, [(20, 14, 134), (42, 14, 134), (42, 14, 80)], 5, "steel", -.6)
    # pumps in a row on their plinth, south
    b.box((50, 6, 104), (90, 10, 128), fill("concrete", -.2))
    for z in (110, 122):
        hcyl(b, "x", (16, z), 5, 54, 72, lambda a: ("green", (.5, -1.0)[a % 2] if 2 < a < 14 else 0), (G(), None), n=8), b.box((72, 10, z - 4), (82, 22, z + 4), fill("iron", .4) + bolts(y=2, pitch=3))
        pipe(b, [(77, 22, z), (77, 32, z)], 3, "steel", -.6)
    cab = K(.5)
    b.box((64, 5, 142), (92, 34, 152), cab, south=cab + vseam(13) + door(2, 3, 10, 24) + door(16, 3, 10, 24) + light(4, 6, 3, 1, "go", 0) + light(19, 6, 3, 1, "amber", 0), up=K(.7))
    # connections: three north, two south, where the plot plan has them
    for x, z, d in ((16, 1, 1), (80, 1, 1), (144, 1, 1), (48, 159, -1), (112, 159, -1)):
        lo, hi = sorted((z, z + d * 14))
        hcyl(b, "z", (12, x), 6, lo, hi, lambda a: ("steel", -.5), n=8, under=False)
        q = 0 if d > 0 else 158
        b.box((x - 8, 4, q), (x + 8, 20, q + 2), fill("steel", -.7) + bolts(y=1, pitch=6, d=1.5) + bolts(y=-3, pitch=6, d=1.5))
        if d > 0:
            pipe(b, [(x, 12, 17), (x, 47, 17)], 5, "steel", -.5)
    pipe(b, [(48, 12, 145), (48, 12, 84)], 5, "steel", -.6), pipe(b, [(112, 12, 145), (112, 12, 126)], 5, "steel", -.6)
    for x, z in ((44, 84), (86, 58)):
        lamp(b, (x, 100, z), (x + 2, 103, z + 2))
    return m


def holes():
    return Paint(lambda f: [f.rect(3, y, f.w - 6, 12, None) for y in range(4, f.h - 12, 16)] and None)


def sum_(ps):
    o = ps[0]
    for p in ps[1:]:
        o = o + p
    return o


def models():
    return [refinery()]

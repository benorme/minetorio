"""Beacon: a cascade test transformer. A ribbed welded tank, a brown porcelain
bushing with bright grading rings, a spun shield ring on top with a cold discharge
inside it. The same from every side, so a long row of them has no direction."""
from kit import Model, anim
from kit.paint import Paint
from furnaces import around
from painters import T, add, bars, bead, bolts, box, brushed, door, fill, hseam, light, louvre, maker, recess, ribs, shade, slots, vseam
from shapes import hoop, lathe, ring, strut, torus, vcyl

C = (48, 48)


def glazed(f):
    """Porcelain sheds: a lit lip, a brown skirt, black under it."""
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("porcelain", (1.9, .7, -.6, -2.2)[y % 4]))


def ringlight(f):
    c = f.w / 2
    import math
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x + .5 - c, y + .5 - c
            r, a = math.hypot(dx, dy), (math.atan2(dy, dx) / math.tau * 8) % 1
            on = a < .7 and c - 4.5 < r < c - 1
            f.set(x, y, ("cold", 6 if c - 3.6 < r < c - 1.8 else 4, 1) if on else T("graphite", .6))


def beacon():
    m = Model("beacon", (3, 3), "none", res=32, contact=0, pose={"work": .4})
    b = m.part("body")
    r = fill("radome", .05)
    b.box((1, 0, 1), (95, 4, 95), fill("concrete", -.2), up=fill("concrete", .1))
    # tank: cooling fins on the corners, a module bay in the middle of each side
    b.box((12, 4, 12), (84, 40, 84), r, up=r)
    b.box((10, 38, 10), (86, 42, 86), brushed(-.7, "h") + bolts(y=1, pitch=6, d=1.5), up=r + bolts(y=2, pitch=6) + bolts(y=-3, pitch=6) + bolts(x=2, pitch=6) + bolts(x=-3, pitch=6))
    fins = r + slots((.9, .1, -2.2), "v")
    for s, _ in around(96, (0, 0, 0), (1, 1, 1)).items():
        for x0, x1 in ((14, 32), (64, 82)):
            lo, hi = around(96, (x0, 8, 84), (x1, 36, 91))[s]
            b.box(lo, hi, r, only=(s, "up", *(("east", "west") if s in ("north", "south") else ("north", "south"))), **{s: fins + shade(0, 0, 40, 2, 1), "up": r})
        lo, hi = around(96, (34, 4, 84), (62, 36, 93))[s]
        bay = fill("graphite", 1.2) + bead(.7, 1) + maker("B3", None, 3) + recess(4, 14, 20, 13, "graphite", -.5) + light(6, 17, 7, 3, "cold", 5) + light(15, 17, 7, 3, "cold", 5) + light(6, 22, 7, 3, "cold", 5) + light(15, 22, 7, 3, "cold", 5)
        b.box(lo, hi, fill("graphite", 1), up=brushed(-.4), **{s: bay})
    # turret, bushing and its rings
    lathe(b, C, [(34, 42), (22, 50)], 8, r + bolts(y=3, pitch=6)), lathe(b, C, [(22, 50), (22, 54)], 8, brushed(-.5, "h") + bolts(y=1, pitch=5), cap=r)
    lathe(b, C, [(15, 54), (12, 98)], 8, Paint(glazed))
    for y, q in ((67, 18), (82, 17)):
        hoop(b, C, 11, q, y, y + 3, brushed(.4, "h"), brushed(.2), brushed(-1.4), n=8)
    # shield ring: the lantern of the thing, bright and plain
    for x, z, w, d in ((20, 45, 56, 6), (45, 20, 6, 56)):
        b.box((x, 100, z), (x + w, 104, z + d), brushed(-.8), up=brushed(-.2), down=brushed(-1.6))
    torus(b, C, 102, 32, 9, [brushed(-.9, "h"), brushed(.2, "h"), brushed(.8, "h")], brushed(-.3, "h"), n=16)
    vcyl(b, C, 12, 97, 100, brushed(-.4, "h"), n=8, down=("graphite", 0))
    a = m.part("discharge", anim=anim("spin", (48, 0, 48), (0, 1, 0), "work", scale=30))
    lathe(a, C, [(21, 105), (21, 109)], 16, brushed(0, "h"), core=False)
    ring(a, C, 21, 0, 109, Paint(ringlight)), ring(a, C, 21, 0, 105, Paint(ringlight), end=0)
    vcyl(a, C, 7, 109, 116, brushed(-.2, "h"), brushed(.3), n=8)
    return m


def models():
    return [beacon()]

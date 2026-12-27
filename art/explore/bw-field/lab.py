"""Lab: the containment gallery, as it comes off the truck. A sealed steel cell
inside a glazed gallery module, pinned up on four jacking columns over a
shielded service module. Canister filters lift out by their bails; one stack."""
from kit import Model, anim
from kit.paint import Paint, at, emit, solid
from painters import (T, add, bars, bolts, box, brushed, castings, door, fan, fill, frame, hazard, hseam, light, louvre, pane, pocket, rack, readout,
                      recess, shade, slots, text, vseam)
from shapes import annulus, bar, jack, ladder_at, lamp, lug, pipe, skid, vcyl


def windows(n, w):
    """The cell wall: stainless, a row of lit windows, glove ports under them."""
    def fn(f):
        brushed(.4)(f)
        p = f.w // n
        for i in range(n):
            x = i * p + (p - w) // 2
            f.rect(x - 1, 7, w + 2, 13, T("stainless", -1.9)), f.rect(x, 8, w, 11, ("cold", 5, 1)), f.rect(x, 8, w, 2, ("cold", 6, 1))
            f.rect(x + 2, 14, 4, 5, ("cold", 3, 1)), f.rect(x + w - 5, 12, 3, 7, ("cold", 3, 1))
            for c in ((x, 8), (x + w - 1, 8), (x, 18), (x + w - 1, 18)):
                f.set(*c, T("stainless", -2))
            for g in (x + 1, x + w - 6):
                f.rect(g, 22, 5, 5, T("graphite", -.5)), f.rect(g + 1, 23, 3, 3, T("graphite", 2))
            if i:
                f.rect(i * p, 0, 1, f.h, T("stainless", -1.4))
    return Paint(fn)


def lab():
    m = Model("lab", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    w = lambda d=.2: fill("white", d + .55)                            # noqa: E731
    skid(b, (2, 2), (94, 94), 0, 6, "graphite", up=fill("graphite", 1.3) + frame("graphite", 1.9, 6) + vseam(30, 62), ns=pocket(18, -30, y=1, h=4, c="white"), ew=pocket(18, -30, y=1, h=4, c="white"), d=1)
    # service module: folded white sheet, set back under the gallery
    s = w(-.5) + vseam(24, 48) + hseam(3) + box(0, -4, 90, 4, "graphite", 1.4)
    b.box((12, 6, 10), (82, 42, 80), s, south=s + door(46, 4, 15, 30) + light(51, 1, 5, 2, "go", 0) + box(49, 9, 4, 9, "glass", 0) + text("BL-2", 5, 6, "ink") + text("14.2 T", 5, 13, "ink") + door(3, 20, 17, 12, vent=6, handle=False),
          east=s + louvre(5, 7, 16, 14) + door(28, 5, 15, 24) + bars(2, 53, 7, 3, 9, 2, "ink", 0))
    # four jacking columns, pinned, carrying the gallery at its corners
    for x, z in ((8, 87), (87, 87), (87, 8), (8, 8)):
        vcyl(b, (x, z), 4, 6, 42, w(.4) + hseam(12) + slots((0,) * 11 + (-1.7,)) + shade(0, 24, 40, 12, -.7), n=8)
        b.box((x - 6, 6, z - 6), (x + 6, 9, z + 6), fill("stainless", -1), up=fill("stainless", -.5) + bolts(y=1, pitch=8, start=1) + bolts(y=-2, pitch=8, start=1))
    # gallery module
    sill = w(.3) + shade(0, 4, 92, 1, -1.2) + castings("stainless", -.6, 5)
    b.box((2, 42, 2), (94, 47, 94), sill, up=emit(solid("room", 2)) + Paint(lambda f: [f.set(x, y, ("room", 1, 1)) for y in range(f.h) for x in range(f.w) if x % 4 == 0 or y % 4 == 0] and None),
          down=w(-.6) + Paint(lambda f: [add(f, x, y, -1) for y in range(f.h) for x in range(f.w) if x % 23 == 0 or y % 23 == 0] and None) + emit(box(48, 6, 18, 3, "cold", 3)))
    wall = w(.2) + vseam(23, 46, 69) + hseam(3)
    b.box((2, 47, 2), (94, 80, 12), wall, south=emit(solid("room", 3)), north=wall + louvre(4, 8, 15, 16) + door(50, 4, 15, 27) + text("BL-2", 28, 8, "ink"))
    b.box((2, 47, 12), (12, 80, 94), wall, east=emit(solid("room", 3)), west=wall + bars(2, 28, 8, 3, 10, 2, "ink", 0) + louvre(50, 8, 15, 16))
    b.box((12, 47, 12), (74, 80, 74), brushed(.4), south=windows(3, 14), east=windows(3, 14))
    b.box((12, 47, 74), (75, 49, 76), fill("graphite", 0)), b.box((74, 47, 12), (76, 49, 74), fill("graphite", 0))
    b.box((90, 47, 90), (94, 80, 94), w(.5))
    for lo, hi, f in (((12, 47, 92), (90, 80, 93), "south"), ((92, 47, 12), (93, 80, 90), "east")):
        q = b.box(lo, hi, pane(20, 16), only=(f,), solid=False)
        q.raw = True
    for x, k in ((18, 1), (56, 2)):                              # desks behind the glass
        b.box((x, 47, 82), (x + 14, 56, 90), w(.6), up=fill("graphite", 1))
        b.box((x + 2, 56, 87), (x + 12, 63, 88), fill("graphite", 1), south=fill("graphite", 0) + at(1, 1, 8, 5, readout(k)), north=fill("graphite", 0) + at(1, 1, 8, 5, readout(k)), only=("south", "north", "up"))
    for z, k in ((20, 3), (56, 4)):
        b.box((83, 47, z), (90, 70, z + 14), fill("graphite", 1), east=rack(k))
    # roof
    b.box((1, 80, 1), (95, 86, 95), w(.5) + light(None, 5, 84, 1, "cold", 6) + castings("stainless", -.6, 6), up=w(.6) + vseam(31, 62) + hseam(31, 62) + bars(2, 30, 84, 3, 7, 2, "ink", 0), down=emit(solid("room", 4)))
    for x, z in ((6, 5), (90, 5), (6, 90), (90, 90)):
        lug(b, x, 86, z, "x", "stainless", .3)
    # lift-out filter canisters on two headers, one stack
    for z in (28, 58):
        b.box((8, 86, z - 7), (74, 92, z + 7), fill("alu", .2) + vseam(16, 32, 48))
        for x in (17, 33, 49, 65):
            vcyl(b, (x, z), 7, 92, 102, w(.3) + shade(0, 7, 60, 2, -1.3), w(.4) + frame("white", -1.2, 1) + box(6, 2, 2, 10, "stainless", -1.4) + box(2, 6, 10, 2, "stainless", -1.4), n=8, rim=False)
    b.box((74, 86, 20), (86, 97, 66), fill("alu", .2) + vseam(23), up=fill("alu", .3) + hseam(23))
    vcyl(b, (80, 28), 7, 97, 134, brushed(.5) + hseam(12, 24) + box(0, 2, 60, 4, "orange", .4), fill("graphite", -2) + frame("stainless", .8, 3), n=8)
    ladder_at(b, (77, 97, 36), (83, 132, 37), "stainless", 0)
    for p in ((60, 86, 41), (93, 86, 14)):
        bar(b, (80, 122, 28), p, fill("stainless", .4), 1, 1)
    m.part("lamp").box((79, 135, 27), (81, 138, 29), solid("red", 0), glow=True)
    b.box((14, 86, 72), (50, 97, 88), w(.2) + louvre(3, 3, 12, 6) + louvre(21, 3, 12, 6), up=w(.3) + at(1, 1, 16, 14, fill("graphite", -1)) + at(19, 1, 16, 14, fill("graphite", -1)))
    for i, x in enumerate((15, 33)):
        r = m.part("fan%d" % i, anim=anim("spin", (x + 8, 0, 80), (0, 1, 0), "work", scale=300))
        r.box((x, 97, 72), (x + 16, 98, 88), fan("stainless", -1.2), only=("up",), solid=False)
    # the umbilical: quick couplings low on the west and north edges
    for z in (40, 48):
        pipe(b, [(5, 9, z), (5, 30, z), (11, 30, z)], 3, "stainless", -.6)
    return m


def models():
    return [lab()]

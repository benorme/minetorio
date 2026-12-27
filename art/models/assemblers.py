"""Assemblers: an enclosed press. A gear train on the roof drives the ram, and
a second set turns behind the front window. One, two or three gears by tier."""
from tp_art import paint as P
from tp_art.kit import STEEL, SLATE, BRASS, DECK, band, slot, flange, lamp
from tp_art.model import Model, anim

TRAINS = {      # roof gears: (x, z, radius, turn direction)
    1: [(24, 24, 13, 1)],
    2: [(18, 27, 12, 1), (36, 17, 9, -1)],
    3: [(17, 31, 11, 1), (34, 34, 7, -1), (31, 15, 11, -1)],
}


def assembler(tier):
    m = Model("assembling-machine-%d" % tier, (3, 3), "fluid_ports")
    b = m.part("body")
    b.box((1, 0, 1), (47, 5, 47), SLATE + P.rivets(), up=DECK)
    b.box((3, 5, 3), (45, 8, 45), STEEL)
    slot(b, 3, 3, 45, 45)
    wall = STEEL + P.rivets()
    b.box((3, 16, 3), (45, 30, 45), wall, up=DECK,
          south=wall + P.panel(None, 5, 30, 8, "rubber", 0),
          east=wall + P.vent(6, 7, 10, 5) + P.vent(-7, 7, 10, 5),
          west=wall + P.vent(6, 7, 10, 5) + P.vent(-7, 7, 10, 5),
          north=wall + P.vent(None, 7, 14, 5))
    band(b, 3, 3, 45, 45, 17, tier)
    b.box((3, 30, 3), (45, 32, 5), STEEL)               # roof coaming
    b.box((3, 30, 43), (45, 32, 45), STEEL)
    b.box((3, 30, 5), (5, 32, 43), STEEL)
    b.box((43, 30, 5), (45, 32, 43), STEEL)
    for x, z in ((3, 3), (39, 3), (3, 39), (39, 39)):   # corner caps, tier enamel on top
        b.box((x, 32, z), (x + 6, 34, z + 6), P.plate("steel", seam=0), up=P.plate("t%d" % tier, seam=0))

    ports = m.part("ports", shapes=[1])
    flange(ports, "north", 24, 0)
    flange(ports, "south", 24, 48)

    for i, (x, z, r, way) in enumerate(TRAINS[tier]):   # roof gears
        g = m.gear("gear%d" % i, x, 31, z, r, 3, "brass" if i != 1 else "copper", way=-way, speed=1170 // r)
        g.box((x - 2, 34, z - 2), (x + 2, 36, z + 2), P.plate("slate", seam=0))
    for i, x in enumerate((15, 33) if tier == 1 else (13, 24, 35)):     # window gears
        way = -1 if i % 2 else 1
        m.gear("window%d" % i, x, 24, 45, 6, 1, "brass" if i % 2 else "copper", axis="z", way=way, speed=150)

    x, z = {1: (24, 24), 2: (36, 34), 3: (12, 13)}[tier]    # the ram
    f = m.part("press")
    if tier == 1:
        for px in (7, 37):
            f.box((px, 30, 21), (px + 4, 46, 27), STEEL)
        f.box((5, 46, 20), (43, 50, 28), STEEL + P.rivets(), up=P.plate("steel") + P.ring(None, None, 6, "brass", ("coal", 0)))
        lo, hi = (21, 36, 21), (27, 46, 27)
    else:
        f.box((x - 6, 30, z - 6), (x + 6, 33, z + 6), SLATE)
        for px in (x - 6, x + 4):
            f.box((px, 33, z - 2), (px + 2, 45, z + 2), STEEL)
        f.box((x - 7, 45, z - 4), (x + 7, 49, z + 4), P.plate("steel", seam=0) + P.rivets(), up=P.plate("steel", seam=0) + P.ring(None, None, 6, "brass", ("coal", 0)))
        lo, hi = (x - 3, 37, z - 3), (x + 3, 45, z + 3)
    r = m.part("ram", anim=anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=3 if tier > 1 else 2, rate=1.5, wave="tri"))
    r.box(lo, hi, P.barrel("steel", 3), down=BRASS)
    if tier == 3:
        f.box((38, 30, 38), (42, 38, 42), P.coil(), up=BRASS)
        lamp(f, 39, 38, 39)
    return m


def models():
    return [assembler(t) for t in (1, 2, 3)]

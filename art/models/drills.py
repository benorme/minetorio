"""Mining drills: an auger hanging in an open gantry, spoil chute to the north."""
from tp_art import paint as P
from tp_art.kit import STEEL, SLATE, FIT, DECK, stack, lamp, flange
from tp_art.model import Model, anim


def auger(m, cx, cz, r, top, speed, name="auger"):
    """Square shaft with a brass-lipped flight. Each 2 px step covers half a
    turn and is turned a quarter from the last, so it reads as one ribbon."""
    p = m.part(name, anim=anim("spin", (cx, 0, cz), (0, -1, 0), "work", scale=speed))
    s = 2 if r < 9 else 3
    p.box((cx - s, 4, cz - s), (cx + s, top, cz + s), P.barrel("iron", 1))
    p.box((cx - 1, 0, cz - 1), (cx + 1, 4, cz + 1), P.solid("iron", 3))
    y, k = 4, 0
    while y + 2 <= top - 1:
        q = r if y > 9 else r - 2
        x0, z0, x1, z1 = [(-q, -q, s, -s), (s, -q, q, s), (-s, s, q, q), (-q, -s, -s, q)][k % 4]
        p.box((cx + x0, y, cz + z0), (cx + x1, y + 2, cz + z1), P.solid("worn", 2 if k % 2 else 1), up=P.plate("iron", 2, seam=0), down=P.solid("iron", 0))
        y, k = y + 2, k + 1


def pit(b, x0, z0, x1, z1):
    """Spoil heaped around the bore."""
    b.box((x0, 0, z0), (x1, 1, z1), P.spoil())
    b.box((x0 + 2, 1, z0 + 2), (x1 - 2, 2, z0 + 5), P.spoil())
    b.box((x0 + 1, 1, z1 - 4), (x1 - 4, 3, z1 - 1), P.spoil())


def burner():
    m = Model("burner-mining-drill", (2, 2), "none")
    b = m.part("frame")
    pit(b, 5, 3, 27, 24)
    for x, z in ((1, 1), (27, 1), (1, 27), (27, 27)):
        b.box((x, 0, z), (x + 4, 20, z + 4), P.plate("iron", seam=0))
        b.box((x - 1, 0, z - 1), (x + 5, 3, z + 5), P.ashlar())
    deck = P.plate("iron", seam=0)                                   # open on the north half
    b.box((1, 20, 1), (31, 24, 5), deck)
    b.box((1, 20, 5), (5, 24, 19), deck, up=P.plate("iron", seam=0))
    b.box((27, 20, 5), (31, 24, 19), deck, up=P.plate("iron", seam=0))
    b.box((1, 20, 19), (31, 24, 31), deck)
    for lo, hi in (((0, 21, 0), (32, 23, 1)), ((0, 21, 31), (32, 23, 32)), ((0, 21, 1), (1, 23, 31)), ((31, 21, 1), (32, 23, 31))):
        b.box(lo, hi, P.enamel(1), up=P.solid("t1", 3))
    b.box((5, 14, 2), (27, 17, 4), P.plate("iron", seam=0))
    b.box((2, 14, 5), (4, 17, 27), P.plate("iron", seam=0))
    b.box((28, 14, 5), (30, 17, 27), P.plate("iron", seam=0))
    b.box((13, 21, 5), (19, 24, 19), P.plate("gun", seam=0))      # girder and gearbox
    b.box((12, 24, 8), (20, 28, 19), P.plate("iron", seam=0) + P.rivets(), up=P.plate("iron", seam=0) + P.ring(None, 1, 6, "worn", ("gun", 0)))
    b.box((6, 24, 19), (26, 36, 30), P.brick("brick", ("coal", 1)), up=P.ashlar(),
          south=P.brick("brick", ("coal", 1)) + P.arch(None, 1, 12, 11))
    stack(b, 18, 21, 5, 36, 46, "gun", "conc")
    b.box((5, 4, 0), (15, 6, 9), P.plate("gun", seam=0), up=P.solid("iron", 1) + P.stripe(0, 1, "iron", 2) + P.stripe(-1, 1, "iron", 2))
    b.box((5, 6, 0), (6, 10, 9), P.plate("gun", seam=0))
    b.box((14, 6, 0), (15, 10, 9), P.plate("gun", seam=0))
    auger(m, 16, 12, 7, 21, 240)
    return m


def electric():
    m = Model("electric-mining-drill", (3, 3), "none")
    b = m.part("frame")
    pit(b, 8, 9, 40, 40)
    for x, z in ((1, 1), (42, 1), (1, 42), (42, 42)):
        b.box((x, 0, z), (x + 5, 30, z + 5), P.plate("iron", seam=0) + P.rivets())
        b.box((x - 1, 0, z - 1), (x + 6, 3, z + 6), SLATE)
    for z in (2, 43):                                   # stepped cross braces
        for x0, x1, y in ((6, 13, 21), (13, 20, 24), (28, 35, 24), (35, 42, 21)):
            b.box((x0, y, z), (x1, y + 3, z + 3), P.plate("gun", seam=0))
        for x in (6, 39):
            b.box((x, 17, z), (x + 3, 21, z + 3), P.plate("gun", seam=0))
    for x in (2, 43):
        for z0, z1, y in ((6, 13, 21), (13, 20, 24), (28, 35, 24), (35, 42, 21)):
            b.box((x, y, z0), (x + 3, y + 3, z1), P.plate("gun", seam=0))
        for z in (6, 39):
            b.box((x, 17, z), (x + 3, 21, z + 3), P.plate("gun", seam=0))
    # deck: a ring of beams, open over the bore, with one girder for the motor
    b.box((1, 30, 1), (47, 35, 10), STEEL + P.rivets(), up=DECK)
    b.box((1, 30, 38), (47, 35, 47), STEEL + P.rivets(), up=DECK)
    b.box((1, 30, 10), (10, 35, 38), STEEL + P.rivets(), up=DECK)
    b.box((38, 30, 10), (47, 35, 38), STEEL + P.rivets(), up=DECK)
    for lo, hi in (((0, 31, 0), (48, 34, 1)), ((0, 31, 47), (48, 34, 48)), ((0, 31, 1), (1, 34, 47)), ((47, 31, 1), (48, 34, 47))):
        b.box(lo, hi, P.enamel(2), up=P.solid("t2", 3))
    b.box((10, 31, 19), (38, 35, 29), P.plate("gun", seam=0) + P.rivets())
    b.box((17, 35, 17), (31, 45, 31), P.fins("iron", True), up=P.plate("iron", seam=0) + P.rivets())
    b.box((36, 35, 3), (45, 42, 13), P.plate("gun", seam=0) + P.vent(None, 2, 6, 4))
    b.box((3, 35, 36), (12, 39, 45), P.plate("rust", seam=0) + P.rivets("worn", 0))
    b.box((7, 35, 23), (17, 38, 26), P.barrel("rust", vertical=False))
    b.box((6, 35, 22), (10, 39, 36), P.plate("rust", seam=0))
    lamp(b, 40, 42, 7)
    b.box((17, 3, 0), (31, 6, 12), P.plate("gun", seam=0), up=P.solid("iron", 1) + P.glyph(("...##...", "..####..", ".##..##."), "worn", 2, shade=False))
    b.box((17, 6, 0), (18, 11, 12), P.plate("iron", seam=0))
    b.box((30, 6, 0), (31, 11, 12), P.plate("iron", seam=0))
    ports = m.part("ports", shapes=[1])
    m.rotor("flywheel", 24, 46, 24, 7, 3, way=-1, speed=420)
    flange(ports, "west", 24, 0, 10)
    flange(ports, "east", 24, 48, 10)
    flange(ports, "south", 24, 48, 10)
    m.shape_key = "fluid_ports"
    auger(m, 24, 24, 12, 31, 240)
    return m


def big():
    """Three augers side by side under one raised machinery deck."""
    m = Model("big-mining-drill", (5, 5), "none")
    b = m.part("frame")
    pit(b, 10, 10, 70, 70)
    leg = P.plate("iron", seam=0) + P.rivets()
    for x, z in ((1, 1), (71, 1), (1, 71), (71, 71)):
        b.box((x, 0, z), (x + 8, 38, z + 8), leg), b.box((max(0, x - 1), 0, max(0, z - 1)), (min(80, x + 9), 5, min(80, z + 9)), SLATE)
    for z in (3, 73):
        for x0, x1, y in ((9, 20, 28), (60, 71, 28), (9, 14, 22), (66, 71, 22)):
            b.box((x0, y, z), (x1, y + 5, z + 4), P.plate("gun", seam=0)), b.box((z, y, x0), (z + 4, y + 5, x1), P.plate("gun", seam=0))
    b.box((1, 38, 1), (79, 44, 14), STEEL + P.rivets(), up=DECK), b.box((1, 38, 66), (79, 44, 79), STEEL + P.rivets(), up=DECK)
    b.box((1, 38, 14), (14, 44, 66), STEEL + P.rivets(), up=DECK), b.box((66, 38, 14), (79, 44, 66), STEEL + P.rivets(), up=DECK)
    for lo, hi in (((0, 39, 0), (80, 43, 1)), ((0, 39, 79), (80, 43, 80)), ((0, 39, 1), (1, 43, 79)), ((79, 39, 1), (80, 43, 79))):
        b.box(lo, hi, P.enamel(4), up=P.solid("t4", 3))
    b.box((14, 39, 33), (66, 44, 47), P.plate("gun") + P.rivets())
    for i, x in enumerate((24, 40, 56)):
        b.box((x - 6, 44, 34), (x + 6, 54, 46), P.fins("iron"), up=P.plate("iron", seam=0))
        m.rotor("cog%d" % i, x, 54, 40, 6, 3, "worn", way=1 if i == 1 else -1, speed=240)
    b.box((52, 44, 4), (74, 58, 18), P.plate("gun", seam=0) + P.vent(None, 3, 16, 7), up=DECK)
    stack(b, 6, 66, 8, 44, 66)
    b.box((20, 44, 64), (50, 50, 76), P.plate("rust", seam=0) + P.rivets("worn", 0))
    b.box((31, 3, 0), (49, 7, 22), P.plate("gun", seam=0), up=P.solid("iron", 1) + P.glyph(("...##...", "..####..", ".##..##."), "worn", 2, shade=False))
    b.box((31, 7, 0), (32, 13, 22), P.plate("iron", seam=0)), b.box((48, 7, 0), (49, 13, 22), P.plate("iron", seam=0))
    from tp_art.kit import ports
    ports(b, 5, 5, "W-1 E-1 S1 S-1", 10)
    for i, x in enumerate((22, 40, 58)):
        auger(m, x, 40, 8, 40, 240, "auger%d" % i)
    return m


def pumpjack():
    """A nodding beam over a wellhead."""
    m = Model("pumpjack", (3, 3), "none")
    b = m.part("frame")
    b.box((3, 0, 3), (45, 3, 45), P.plate("stone") + P.rivets("iron"), up=P.plate("stone"))
    b.box((20, 3, 4), (28, 12, 12), P.plate("rust", seam=0) + P.rivets("worn", 0))
    b.box((22, 12, 6), (26, 20, 10), P.barrel("worn"))
    for x in (17, 28):
        b.box((x, 3, 22), (x + 3, 32, 25), P.plate("iron", seam=0)), b.box((x, 3, 17), (x + 3, 16, 20), P.plate("gun", seam=0)), b.box((x, 3, 27), (x + 3, 16, 30), P.plate("gun", seam=0))
    b.box((16, 14, 16), (32, 17, 31), P.enamel(2))
    b.box((15, 3, 34), (33, 14, 45), P.plate("gun", seam=0) + P.vent(None, 3, 10, 5), up=DECK)
    b.box((28, 4, 6), (40, 8, 10), P.barrel("rust", vertical=False))
    flange(b, "north", 40, 0, 10)
    n = m.part("beam", anim=anim("swing", (24, 33, 24), (1, 0, 0), "work", scale=22, offset=-11, rate=.4, wave="tri"))
    n.box((22, 31, 4), (26, 36, 42), P.plate("t2", seam=0) + P.rivets("worn"))
    n.box((21, 26, 2), (27, 40, 7), P.plate("worn", seam=0)), n.box((19, 26, 36), (29, 38, 45), P.plate("gun", seam=0))
    r = m.part("rod", anim=anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=-7, offset=3, rate=.4, wave="tri"))
    r.box((23, 13, 7), (25, 30, 9), P.solid("iron", 3))
    m.rotor("crank", 34, 14, 39, 8, 3, axis="x", speed=144)
    return m


def models():
    return [burner(), electric(), big(), pumpjack()]

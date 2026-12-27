"""Mining drills: an auger hanging in an open gantry, spoil chute to the north."""
from tp_art import paint as P
from tp_art.kit import STEEL, SLATE, BRASS, DECK, stack, lamp, flange
from tp_art.model import Model, anim


def auger(m, cx, cz, r, top, speed):
    """Square shaft with a brass-lipped flight. Each 2 px step covers half a
    turn and is turned a quarter from the last, so it reads as one ribbon."""
    p = m.part("auger", anim=anim("spin", (cx, 0, cz), (0, -1, 0), "work", scale=speed))
    s = 2 if r < 9 else 3
    p.box((cx - s, 4, cz - s), (cx + s, top, cz + s), P.barrel("steel", 1))
    p.box((cx - 1, 0, cz - 1), (cx + 1, 4, cz + 1), P.solid("steel", 3))
    y, k = 4, 0
    while y + 2 <= top - 1:
        q = r if y > 9 else r - 2
        x0, z0, x1, z1 = [(-q, -q, s, -s), (s, -q, q, s), (-s, s, q, q), (-q, -s, -s, q)][k % 4]
        p.box((cx + x0, y, cz + z0), (cx + x1, y + 2, cz + z1), P.solid("brass", 2 if k % 2 else 1), up=P.plate("steel", 2, seam=0), down=P.solid("steel", 0))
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
        b.box((x, 0, z), (x + 4, 20, z + 4), P.planks(vertical=True))
        b.box((x - 1, 0, z - 1), (x + 5, 3, z + 5), P.ashlar())
    deck = P.planks()                                   # open on the north half
    b.box((1, 20, 1), (31, 24, 5), deck)
    b.box((1, 20, 5), (5, 24, 19), deck, up=P.planks(vertical=True))
    b.box((27, 20, 5), (31, 24, 19), deck, up=P.planks(vertical=True))
    b.box((1, 20, 19), (31, 24, 31), deck)
    for lo, hi in (((0, 21, 0), (32, 23, 1)), ((0, 21, 31), (32, 23, 32)), ((0, 21, 1), (1, 23, 31)), ((31, 21, 1), (32, 23, 31))):
        b.box(lo, hi, P.enamel(1), up=P.solid("t1", 3))
    b.box((5, 14, 2), (27, 17, 4), P.planks())
    b.box((2, 14, 5), (4, 17, 27), P.planks())
    b.box((28, 14, 5), (30, 17, 27), P.planks())
    b.box((13, 21, 5), (19, 24, 19), P.plate("slate", seam=0))      # girder and gearbox
    b.box((12, 24, 8), (20, 28, 19), P.plate("steel", seam=0) + P.rivets(), up=P.plate("steel", seam=0) + P.ring(None, 1, 6, "brass", ("slate", 0)))
    b.box((6, 24, 19), (26, 36, 30), P.brick("terra", ("lime", 0)), up=P.ashlar(),
          south=P.brick("terra", ("lime", 0)) + P.arch(None, 1, 12, 11))
    stack(b, 18, 21, 5, 36, 46, "slate", "lime")
    b.box((5, 4, 0), (15, 6, 9), P.plate("slate", seam=0), up=P.solid("steel", 1) + P.stripe(0, 1, "steel", 2) + P.stripe(-1, 1, "steel", 2))
    b.box((5, 6, 0), (6, 10, 9), P.plate("slate", seam=0))
    b.box((14, 6, 0), (15, 10, 9), P.plate("slate", seam=0))
    auger(m, 16, 12, 7, 21, 240)
    return m


def electric():
    m = Model("electric-mining-drill", (3, 3), "none")
    b = m.part("frame")
    pit(b, 8, 9, 40, 40)
    for x, z in ((1, 1), (42, 1), (1, 42), (42, 42)):
        b.box((x, 0, z), (x + 5, 30, z + 5), P.plate("steel", seam=0) + P.rivets())
        b.box((x - 1, 0, z - 1), (x + 6, 3, z + 6), SLATE)
    for z in (2, 43):                                   # stepped cross braces
        for x0, x1, y in ((6, 13, 21), (13, 20, 24), (28, 35, 24), (35, 42, 21)):
            b.box((x0, y, z), (x1, y + 3, z + 3), P.plate("slate", seam=0))
        for x in (6, 39):
            b.box((x, 17, z), (x + 3, 21, z + 3), P.plate("slate", seam=0))
    for x in (2, 43):
        for z0, z1, y in ((6, 13, 21), (13, 20, 24), (28, 35, 24), (35, 42, 21)):
            b.box((x, y, z0), (x + 3, y + 3, z1), P.plate("slate", seam=0))
        for z in (6, 39):
            b.box((x, 17, z), (x + 3, 21, z + 3), P.plate("slate", seam=0))
    # deck: a ring of beams, open over the bore, with one girder for the motor
    b.box((1, 30, 1), (47, 35, 10), STEEL + P.rivets(), up=DECK)
    b.box((1, 30, 38), (47, 35, 47), STEEL + P.rivets(), up=DECK)
    b.box((1, 30, 10), (10, 35, 38), STEEL + P.rivets(), up=DECK)
    b.box((38, 30, 10), (47, 35, 38), STEEL + P.rivets(), up=DECK)
    for lo, hi in (((0, 31, 0), (48, 34, 1)), ((0, 31, 47), (48, 34, 48)), ((0, 31, 1), (1, 34, 47)), ((47, 31, 1), (48, 34, 47))):
        b.box(lo, hi, P.enamel(2), up=P.solid("t2", 3))
    b.box((10, 31, 19), (38, 35, 29), P.plate("slate", seam=0) + P.rivets())
    b.box((17, 35, 17), (31, 45, 31), P.fins("steel", True), up=P.plate("steel", seam=0) + P.rivets())
    b.box((36, 35, 3), (45, 42, 13), P.plate("slate", seam=0) + P.vent(None, 2, 6, 4))
    b.box((3, 35, 36), (12, 39, 45), P.plate("copper", seam=0) + P.rivets("brass", 0))
    b.box((7, 35, 23), (17, 38, 26), P.barrel("copper", vertical=False))
    b.box((6, 35, 22), (10, 39, 36), P.plate("copper", seam=0))
    lamp(b, 40, 42, 7)
    b.box((17, 3, 0), (31, 6, 12), P.plate("slate", seam=0), up=P.solid("steel", 1) + P.glyph(("...##...", "..####..", ".##..##."), "brass", 2, shade=False))
    b.box((17, 6, 0), (18, 11, 12), P.plate("steel", seam=0))
    b.box((30, 6, 0), (31, 11, 12), P.plate("steel", seam=0))
    ports = m.part("ports", shapes=[1])
    m.gear("flywheel", 24, 45, 24, 9, 3, way=-1, speed=240)
    flange(ports, "west", 24, 0, 10)
    flange(ports, "east", 24, 48, 10)
    flange(ports, "south", 24, 48, 10)
    m.shape_key = "fluid_ports"
    auger(m, 24, 24, 12, 31, 240)
    return m


def models():
    return [burner(), electric()]

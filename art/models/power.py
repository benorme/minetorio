"""Power: masts with ceramic insulators, louvred solar table, jar battery."""
from tp_art import paint as P
from tp_art.kit import STEEL, SLATE, BRASS, DECK, OCT, band, lamp
from tp_art.model import Model, anim


def insulator(p, x, y, z, m="lime", hang=False):
    """Two ceramic sheds on a brass pin, 4 px across, 6 px tall."""
    p.box((x - 1, y, z - 1), (x + 1, y + 6, z + 1), P.solid("brass", 2))
    p.box((x - 2, y + 1, z - 2), (x + 2, y + 2, z + 2), P.solid(m, 2), up=P.solid(m, 3))
    p.box((x - 2, y + 3, z - 2), (x + 2, y + 5, z + 2), P.solid(m, 2), up=P.solid(m, 3))


def small():
    m = Model("small-electric-pole", (1, 1), "none")
    m.attach = {"wire": [2, 45, 8]}
    b = m.part("mast")
    b.box((5, 0, 5), (11, 3, 11), P.ashlar())
    b.box((6, 3, 6), (10, 46, 10), P.planks(vertical=True))
    b.box((6, 46, 6), (10, 47, 10), P.solid("slate", 2))
    b.box((0, 36, 7), (16, 39, 9), P.planks(n=3))
    b.box((5, 35, 5), (11, 40, 11), P.enamel(1))
    for x in (2, 14):
        insulator(b, x, 39, 8)
    return m


def medium():
    m = Model("medium-electric-pole", (1, 1), "none")
    m.attach = {"wire": [2, 67, 8]}
    b = m.part("mast")
    b.box((3, 0, 3), (13, 3, 13), SLATE)
    b.box((5, 3, 5), (11, 24, 11), P.plate("steel", seam=0) + P.vent(None, 4, 2, 15))
    b.box((6, 26, 6), (10, 66, 10), P.plate("steel", seam=0))
    b.box((5, 24, 5), (11, 27, 11), BRASS)
    b.box((0, 58, 7), (16, 61, 9), P.plate("slate", seam=0))
    b.box((7, 50, 0), (9, 53, 16), P.plate("slate", seam=0))
    b.box((5, 54, 5), (11, 57, 11), P.enamel(2))
    for x in (2, 14):
        insulator(b, x, 61, 8)
    for z in (2, 14):
        insulator(b, 8, 53, z)
    lamp(b, 7, 66, 7)
    return m


def big():
    m = Model("big-electric-pole", (2, 2), "none")
    m.attach = {"wire": [3, 100, 16]}
    b = m.part("pylon")
    leg = P.plate("steel", seam=0)
    strut = P.plate("slate", seam=0)
    for x, z in ((1, 1), (25, 1), (1, 25), (25, 25)):
        b.box((x, 0, z), (x + 6, 4, z + 6), P.ashlar())
    for i, (y0, y1, a) in enumerate(((4, 28, 3), (28, 54, 6), (54, 82, 9))):    # three tapering bays
        c = 32 - a
        for x in (a, c - 3):
            for z in (a, c - 3):
                b.box((x, y0, z), (x + 3, y1, z + 3), leg)
        for z in (a, c - 2):                            # ring at the top of each bay
            b.box((a + 3, y1 - 3, z), (c - 3, y1, z + 2), strut)
        for x in (a, c - 2):
            b.box((x, y1 - 3, a + 3), (x + 2, y1, c - 3), strut)
        ym = (y0 + y1) // 2 - 1                         # lighter girt half way up
        for z in (a + 1, c - 2):
            b.box((a + 3, ym, z), (c - 3, ym + 1, z + 1), strut)
        for x in (a + 1, c - 2):
            b.box((x, ym, a + 3), (x + 1, ym + 1, c - 3), strut)
    b.box((14, 0, 14), (18, 82, 18), P.plate("slate", seam=0) + P.vent(None, 4, 2, 70))    # riser
    b.box((12, 0, 12), (20, 5, 20), P.ashlar())
    b.box((9, 82, 9), (23, 86, 23), P.enamel(3), up=DECK)
    b.box((13, 86, 13), (19, 108, 19), leg)
    b.box((0, 90, 14), (32, 94, 18), P.plate("steel", seam=0) + P.rivets())
    b.box((5, 101, 14), (27, 104, 18), P.plate("steel", seam=0))
    for x in (3, 29):
        insulator(b, x, 94, 16)
    for x in (8, 24):
        insulator(b, x, 104, 16)
    lamp(b, 15, 108, 15)
    return m


def substation():
    m = Model("substation", (2, 2), "none")
    m.attach = {"wire": [16, 45, 16]}
    b = m.part("body")
    b.box((1, 0, 1), (31, 3, 31), P.plate("stone", seam=0))
    b.box((6, 3, 4), (26, 28, 28), P.plate("steel", seam=0) + P.rivets(),
          south=P.plate("steel", seam=0) + P.rivets() + P.raised(None, 11, 10, 10, "slate") + P.glyph(("..##", ".##.", "####", ".##.", "##.."), "glow", 2, None, 13))
    for x in (2, 26):                                   # radiator banks
        for z in range(6, 26, 4):
            b.box((x, 5, z), (x + 4, 21, z + 2), P.plate("slate", seam=0))
    band(b, 6, 4, 26, 28, 22, 3)
    b.box((8, 28, 6), (24, 30, 26), P.plate("slate", seam=0))
    for x, z in ((16, 16), (12, 10), (20, 10), (12, 22), (20, 22)):
        h = 14 if (x, z) == (16, 16) else 8
        b.box((x - 1, 30, z - 1), (x + 1, 32 + h, z + 1), P.solid("brass", 2), up=P.solid("brass", 3))
        for y in range(31, 30 + h, 3):
            b.box((x - 2, y, z - 2), (x + 2, y + 2, z + 2), P.solid("lime", 2), up=P.solid("lime", 3))
    return m


def solar():
    """Three louvres, each a step lower to the south, on trestle legs."""
    m = Model("solar-panel", (3, 3), "none")
    b = m.part("table")

    def cells(f):
        P.plate("cell", 1, seam=0)(f)
        for y in range(1, f.h - 1):
            for x in range(1, f.w - 1):
                if x % 7 == 0 or y % 6 == 0:
                    f.set(x, y, ("steel", 1))
                elif x % 7 + y % 6 in (3, 4) and (x // 7 + y // 6) % 3 == 0:
                    f.set(x, y, ("cell", 3 if x % 7 + y % 6 == 3 else 2))
                elif y % 6 == 1:
                    f.set(x, y, ("cell", 2))
    for z0, z1, y in ((2, 16, 18), (17, 31, 14), (32, 46, 10)):
        b.box((2, y, z0), (46, y + 3, z1), P.plate("steel", seam=0), up=P.Paint(cells))
        for x in (5, 40):
            b.box((x, 0, z0 + 5), (x + 3, y, z0 + 8), P.plate("slate", seam=0))
        b.box((8, y - 3, z0 + 5), (40, y - 1, z0 + 8), P.plate("slate", seam=0))
    b.box((20, 0, 18), (28, 9, 26), P.plate("slate", seam=0) + P.spot(2, 2))
    b.box((1, 9, 46), (47, 13, 47), P.enamel(2))
    return m


def accumulator():
    m = Model("accumulator", (2, 2), "none")
    b = m.part("rack")
    b.box((1, 0, 1), (31, 4, 31), SLATE + P.rivets(), up=DECK)
    for x in (3, 17):
        for z in (3, 17):
            b.round((x, 4, z), (x + 12, 22, z + 12), [(2, 0), (0, 2)], P.glazed("water", 1) + P.hoop(-1, "slate", 1, 3))
            b.round((x + 1, 22, z + 1), (x + 11, 25, z + 11), [(2, 0), (0, 2)], BRASS)
            b.box((x + 4, 25, z + 4), (x + 8, 29, z + 8), P.coil(), up=P.solid("copper", 3))
    b.box((8, 27, 15), (24, 29, 17), BRASS)             # bus bars
    b.box((15, 25, 7), (17, 27, 25), BRASS)
    b.box((14, 4, 14), (18, 31, 18), STEEL)
    b.box((0, 12, 0), (32, 15, 3), P.enamel(2))
    b.box((0, 12, 29), (32, 15, 32), P.enamel(2))
    b.box((0, 12, 3), (3, 15, 29), P.enamel(2))
    b.box((29, 12, 3), (32, 15, 29), P.enamel(2))
    g = m.part("charge", anim=anim("slide", (0, 0, 0), (0, 1, 0), "progress", scale=6))
    g.box((14, 30, 14), (18, 33, 18), P.solid("glow", 2), up=P.solid("glow", 3), glow=True)
    return m


def models():
    return [small(), medium(), big(), substation(), solar(), accumulator()]

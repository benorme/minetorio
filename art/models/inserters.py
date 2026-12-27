"""Inserters: a hydraulic telescoping boom on a slewing ring, with a drop grab.

The turret turns with arm_rot. The boom slides through it with arm_ext, so
one model reaches every distance. Geometry is authored at `rest_ext` tiles.
"""
from tp_art import paint as P
from tp_art.kit import STEEL, SLATE, FIT, OCT, stack
from tp_art.model import Model, anim
from models.belts import tag

BOOM = (12, 15)


def inserter(name, tier, reach=1, jaw="pinch", fuel=False, twin=False):
    m = Model(name, (1, 1), "none")
    m.attach = {"rest_ext": reach, "hand": {"part": "grab", "pos": [8, 8, 8 - 16 * reach]}}
    base = m.part("base")
    base.box((2, 0, 2), (14, 2, 14), P.ashlar() if fuel else SLATE)
    base.round((3, 2, 3), (13, 5, 13), [(2, 0), (0, 2)], P.plate("iron", 1, seam=0), cap=P.plate("gun", seam=0))
    if fuel:                                            # its own little firebox
        base.box((10, 2, 10), (15, 9, 15), P.brick("brick", bw=4, bh=3), south=P.brick("brick", bw=4, bh=3) + P.panel(None, 3, 3, 3, "glow", 2))
        base.box((11, 9, 11), (14, 11, 14), P.plate("gun", seam=0), up=P.solid("coal", 0))

    t = m.part("turret", anim=anim("swing", (8, 0, 8), (0, -1, 0), "arm_rot", scale=360))
    t.round((4, 5, 4), (12, 7, 12), [(2, 0), (0, 2)], FIT)
    w = 4 if twin else 3
    t.box((8 - w, 7, 5), (8 + w, 11, 11), P.plate("iron", seam=0))
    for x in (7 - w, 7 + w):                            # cheeks holding the boom
        t.box((x, 9, 4), (x + 2, 17, 12), P.plate("iron", seam=0) + P.rivets("worn", 1, 1))
    t.box((8 - w + 1, 15, 4), (8 + w - 1, 17, 12), P.plate("iron", 1, seam=0), up=P.plate("gun", seam=0) + tag(tier, None, 2, 4, 4))
    t.box((7 - w, 11, 12), (9 - w, 13, 15), P.solid("rubber", 1)), t.box((7 + w, 11, 12), (9 + w, 13, 15), P.solid("rubber", 1))      # hoses
    if fuel:
        t.box((6, 7, 11), (10, 11, 14), P.barrel("rust", vertical=False))

    a, b = BOOM
    hand = 8 - 16 * reach
    parent = "turret"
    if reach > 1:                                       # middle stage at half speed
        mid = m.part("sleeve", parent=parent, anim=anim("slide", (8, 0, 8), (0, 0, -1), "arm_ext", scale=8, offset=-8 * reach))
        mid.box((6, a - 1, -11), (10, b, 14), P.plate("worn", seam=0) + P.rivets("gun", tone=1))
        mid.box((5, a - 2, -12), (11, b + 1, -10), P.plate("gun", seam=0))
    boom = m.part("boom", parent=parent, anim=anim("slide", (8, 0, 8), (0, 0, -1), "arm_ext", scale=16, offset=-16 * reach))
    end = 14 if reach == 1 else -4
    for x in ((5, 9) if twin else (6,) if reach == 1 else (7,)):
        boom.box((x, a, hand + 2), (x + (4 if not twin and reach == 1 else 2), b - 1, end), P.plate("iron", 2, seam=0))
    if reach == 1:
        boom.box((5, a - 1, 14), (11, b, 17), P.plate("gun", seam=0) + P.rivets("worn"))
    g = m.part("grab", parent="boom")
    k = {"pinch": 2, "clam": 4, "platen": 5}[jaw]
    g.box((8 - k, a - 1, hand - 2), (8 + k, b, hand + 2), P.plate("iron", 1, seam=0), up=P.plate("iron", seam=0) + tag(tier, None, 1, 4, 2))
    if jaw == "pinch":
        for x in (5, 10):
            g.box((x, 7, hand - 1), (x + 1, 13, hand + 1), P.plate("worn", seam=0))
        for x in (6, 9):
            g.box((x, 7, hand - 1), (x + 1, 8, hand + 1), P.solid("rubber", 2))
    elif jaw == "clam":
        for x in (3, 12):
            g.box((x, 7, hand - 3), (x + 1, 14, hand + 3), P.plate("worn", seam=0))
        for x in (4, 11):
            g.box((x, 7, hand - 3), (x + 1, 8, hand + 3), P.solid("rubber", 2))
    else:
        g.box((2, 9, hand - 5), (14, 11, hand + 5), P.plate("gun", seam=0), up=P.deck("gun"))
        for x in (2, 13):
            for z in (hand - 5, hand + 4):
                g.box((x, 6, z), (x + 1, 9, z + 1), P.solid("worn", 2))
    return m


def models():
    return [
        inserter("burner-inserter", 1, fuel=True),
        inserter("inserter", 1),
        inserter("long-handed-inserter", 1, reach=2),
        inserter("fast-inserter", 2),
        inserter("bulk-inserter", 3, jaw="clam", twin=True),
        inserter("stack-inserter", 4, jaw="platen", twin=True),
    ]

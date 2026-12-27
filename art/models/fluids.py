"""Pipes and the storage tank. Pipe shape codes are a mask: N1 E2 S4 W8."""
from tp_art import paint as P
from tp_art.kit import STEEL, SLATE, BRASS, DECK, OCT12, band, flange, PIPE, lamp
from tp_art.model import Model

LO, HI = PIPE
ALONG = P.barrel("copper", vertical=False)      # pipe seen from the side
TOPX = P.barrel("copper", vertical=False)
TOPZ = P.barrel("copper", vertical=True)
BITS = {"n": 1, "e": 2, "s": 4, "w": 8}


def _arm(p, d):
    """Half a pipe from the joint to the tile edge, with a coupling collar."""
    if d in "ns":
        a, b, c = (1, 4, (0, 1)) if d == "n" else (12, 15, (15, 16))
        p.box((5, LO, a), (11, HI, b), ALONG, up=TOPZ)
        p.box((4, LO - 1, c[0]), (12, HI + 1, c[1]), P.plate("brass", seam=0))
    else:
        a, b, c = (1, 4, (0, 1)) if d == "w" else (12, 15, (15, 16))
        p.box((a, LO, 5), (b, HI, 11), ALONG, up=TOPX)
        p.box((c[0], LO - 1, 4), (c[1], HI + 1, 12), P.plate("brass", seam=0))


def pipe():
    m = Model("pipe", (1, 1), "pipe")
    for d, bit in BITS.items():
        _arm(m.part("arm_" + d, shapes=[s for s in range(16) if s & bit]), d)
    sight = P.glazed("water", 1)
    p = m.part("run_ns", shapes=[5])                    # straight: a sight glass
    p.box((5, LO, 4), (11, HI, 12), ALONG, up=TOPZ + P.raised(None, None, 4, 6, "water", 1),
          east=ALONG + P.raised(None, None, 6, 4, "water", 1), west=ALONG + P.raised(None, None, 6, 4, "water", 1))
    p = m.part("run_ew", shapes=[10])
    p.box((4, LO, 5), (12, HI, 11), ALONG, up=TOPX + P.raised(None, None, 6, 4, "water", 1),
          north=ALONG + P.raised(None, None, 6, 4, "water", 1), south=ALONG + P.raised(None, None, 6, 4, "water", 1))
    p = m.part("joint", shapes=[s for s in range(16) if s not in (5, 10)])
    p.box((4, LO - 1, 4), (12, HI + 1, 12), P.plate("copper", seam=0) + P.rivets("brass", 0),
          up=P.plate("copper", seam=0) + P.ring(None, None, 6, "brass", ("slate", 1)))
    p = m.part("foot")
    p.box((6, 0, 6), (10, 2, 10), P.plate("slate", seam=0))
    p.box((5, 0, 5), (11, 1, 11), P.plate("slate", seam=0))
    return m


def pipe_to_ground():
    """Joins a pipe to the north, dives, and points south to its partner."""
    m = Model("pipe-to-ground", (1, 1), "none")
    b = m.part("body")
    _arm(b, "n")
    b.box((3, 0, 4), (13, 5, 15), P.ashlar(), up=P.ashlar())
    b.box((4, 5, 4), (12, 11, 13), P.plate("copper", seam=0) + P.rivets("brass", 0),
          up=P.plate("copper", seam=0) + P.glyph(("##..##", ".####.", "..##.."), "slate", 0, shade=False))
    b.box((2, 0, 13), (14, 3, 16), P.plate("slate", seam=0))
    return m


def tank():
    m = Model("storage-tank", (3, 3), "none")
    b = m.part("tank")
    b.round((3, 0, 3), (45, 4, 45), OCT12, P.plate("stone", seam=0))
    b.round((5, 4, 5), (43, 40, 43), OCT12, P.plate("steel", seam=0) + P.rivets())
    b.round((4, 28, 4), (44, 31, 44), OCT12, P.enamel(1), cap=P.solid("t1", 3))
    b.round((4, 12, 4), (44, 14, 44), OCT12, P.plate("slate", seam=0))
    b.round((9, 40, 9), (39, 43, 39), OCT12[1:] and [(9, 0), (5, 2), (2, 5), (0, 9)], P.plate("steel", seam=0), cap=DECK)
    b.box((19, 43, 19), (29, 46, 29), P.plate("brass", seam=0), up=P.plate("brass", seam=0) + P.ring(None, None, 8, "slate", ("brass", 2)))
    b.box((21, 14, 43), (27, 28, 45), P.plate("brass", seam=0) + P.raised(None, 2, 2, 10, "water", 2))     # sight glass
    for x in (30, 34):                                  # ladder
        b.box((x, 4, 43), (x + 1, 43, 45), P.solid("brass", 2))
    for y in range(6, 42, 4):
        if not 27 <= y < 31 and not 11 <= y < 14:
            b.box((31, y, 43), (34, y + 1, 45), P.solid("brass", 2))
    for f, c, e in (("north", 8, 0), ("west", 8, 0), ("south", 40, 48), ("east", 40, 48)):
        flange(b, f, c, e, 4)
    for x, z in ((3, 3), (35, 35)):                     # valve box behind each port pair
        b.box((x, 1, z), (x + 10, 12, z + 10), P.plate("copper", seam=0) + P.rivets("brass", 0))
    return m


def models():
    return [pipe(), pipe_to_ground(), tank()]
